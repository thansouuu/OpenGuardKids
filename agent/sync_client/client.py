"""
Module: sync_client/client.py
Mục đích: AgentSyncClient, giao thức kết nối và đồng bộ hai chiều giữa OGK-Agent và OGK-Server (Mục 2.3, F1-F5, NT3-NT5).
Lớp chính giữ trạng thái và khởi tạo; các nhóm chức năng nằm ở transport, pairing, policy_sync, heartbeat, extras, loop (mixin).
"""

import os
import threading
from collections import deque
from typing import Any, Callable, Deque, Dict, Optional, Set

from sync_client.ws_client import DeviceWebSocketClient
from local_cache import LocalAgentCache
from dns_proxy.rules import PolicyRuleEngine
from process_monitor.manager import ScreenTimeManager
from sync_client.transport import TransportMixin
from sync_client.pairing import PairingMixin
from sync_client.policy_sync import PolicyMixin
from sync_client.heartbeat import HeartbeatMixin
from sync_client.extras import ExtrasMixin
from sync_client.loop import LoopMixin
from sync_client.errors import CertificatePinningError, PolicyIntegrityError  # noqa: F401  (re-export)
from sync_client.tls import build_tls12_ssl_context, compute_cert_sha256, verify_certificate_pin  # noqa: F401  (re-export)
from sync_client.fingerprint import get_hardware_fingerprint  # noqa: F401  (re-export)


class AgentSyncClient(TransportMixin, PairingMixin, PolicyMixin, HeartbeatMixin, ExtrasMixin, LoopMixin):
    """
    Quản lý toàn bộ giao tiếp giữa OGK-Agent và OGK-Server:
    - Hỗ trợ cả kết nối mạng HTTP/HTTPS thực tế (với TLS 1.2+ & Certificate Pinning)
      lẫn `custom_transport` (như FastAPI TestClient) phục vụ kiểm thử tích hợp tự động.
    """

    SIGNABLE_POLICY_KEYS = [
        "policy_id",
        "child_id",
        "version",
        "weekday_limit_minutes",
        "weekend_limit_minutes",
        "curfew_enabled",
        "curfew_start",
        "curfew_end",
        "weekly_schedule",
        "app_budgets",
        "app_rules",
        "active_categories",
        "safesearch_enabled",
        "custom_blacklist",
        "custom_whitelist",
        "permanent_whitelist_nt6",
    ]
    # Trường chính sách MỚI (NC-1, NC-4). Backend luôn ký chúng khi có; agent đưa vào phần ký NẾU gói chứa chúng,
    # nên chính sách của backend cũ (thiếu trường) vẫn xác thực được và backend mới cũng không làm hỏng chữ ký.
    OPTIONAL_SIGNABLE_POLICY_KEYS = [
        "offline_weekday_limit_minutes",
        "offline_weekend_limit_minutes",
        "break_reminder_minutes",
        "break_length_minutes",
        "block_reasons",
    ]

    def __init__(
        self,
        server_url: str = "http://127.0.0.1:8000",
        cache: Optional[LocalAgentCache] = None,
        rule_engine: Optional[PolicyRuleEngine] = None,
        screen_time_manager: Optional[ScreenTimeManager] = None,
        pinned_cert_sha256: Optional[str] = None,
        heartbeat_interval_sec: int = 60,
        custom_transport: Optional[Any] = None,
        on_urgent_command: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        on_paired: Optional[Callable[[str, int], None]] = None,
        enable_websocket: bool = True,
        pre_flush_hook: Optional[Callable[[], Any]] = None,
        on_heartbeat_ok: Optional[Callable[[], None]] = None,
        ca_file: Optional[str] = None,
    ):
        self.server_url = server_url.rstrip("/")
        self.on_paired = on_paired
        self.pre_flush_hook = pre_flush_hook      # xả hàng đợi ghi nền trước khi đẩy lô lên server
        self.on_heartbeat_ok = on_heartbeat_ok    # được gọi mỗi khi heartbeat thành công
        self.enable_websocket = enable_websocket
        self.cache = cache or LocalAgentCache()
        self.rule_engine = rule_engine or PolicyRuleEngine()
        self.screen_time_manager = screen_time_manager
        self.pinned_cert_sha256 = (
            pinned_cert_sha256 or os.getenv("OGK_PINNED_CERT_SHA256", "").strip()
        )
        self.ca_file = ca_file or os.getenv("OGK_CA_FILE", "").strip() or None
        self.heartbeat_interval_sec = heartbeat_interval_sec
        self.custom_transport = custom_transport
        self.on_urgent_command = on_urgent_command

        self.is_locked_by_parent: bool = False
        self.lock_reason: str = ""
        self._running = False
        self._request_flush_lock = threading.Lock()  # tránh hai luồng cùng gửi một yêu cầu của trẻ
        self._extras_lock = threading.Lock()         # tránh hai luồng cùng đồng bộ nhắc nhở / nhiệm vụ
        self.focus_session: Optional[Any] = None     # NC-6: do orchestrator gán (features.FocusSession)
        # Thiết bị bị phụ huynh THU HỒI (server từ chối làm mới token): dừng đồng bộ, báo cho trẻ, chờ ghép đôi lại
        self.revoked: bool = False
        self.on_revoked: Optional[Callable[[], None]] = None
        self.on_new_messages: Optional[Callable[[list], None]] = None  # lời nhắn khẩn mới của phụ huynh
        self._hb_thread: Optional[threading.Thread] = None

        # Chống xử lý trùng một lệnh khẩn (có thể đến cả qua WebSocket lẫn heartbeat)
        self._seen_command_ids: Set[str] = set()
        self._seen_command_order: Deque[str] = deque(maxlen=200)

        # Kênh lệnh khẩn thời gian thực (< 5 giây). Không dùng với custom_transport (kiểm thử).
        self._ws_client: Optional[DeviceWebSocketClient] = None
        if self.enable_websocket and self.custom_transport is None:
            self._ws_client = DeviceWebSocketClient(
                server_url=self.server_url,
                get_credentials=self.cache.load_device_credentials,
                get_token=self._current_access_token,
                on_message=self.handle_remote_command,
                socket_factory=self._open_tls_socket if self.server_url.lower().startswith("https://") else None,
            )

        # Khôi phục chính sách từ bộ đệm SQLite khi khởi động (Offline-first - Mục 2.3)
        self._restore_cached_policy_on_startup()

    def _restore_cached_policy_on_startup(self) -> None:
        cached = self.cache.load_cached_policy()
        creds = self.cache.load_device_credentials()
        if cached and creds:
            try:
                self._apply_verified_policy_to_engines(cached)
            except Exception:
                pass
