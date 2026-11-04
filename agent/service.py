"""
Module: agent/service.py
Mục đích: Hợp nhất toàn bộ kiến trúc OGK-Agent trên Windows (Mục 2.1, 2.2, 2.3, F1-F5, NT1-NT6):
  1. OGKAgentOrchestrator    : Điều phối viên trung tâm kết nối DNSProxyServer + BlockServer + ScreenTimeManager
                               (vòng tick nền) + LocalAgentCache (+ bộ ghi sự kiện nền) + AgentSyncClient
                               (heartbeat + WebSocket) + LocalIPCServer + TrayUIManager.
  2. SessionProcessLauncher  : Giám sát chạy agent TRONG PHIÊN ĐĂNG NHẬP CỦA TRẺ với token SYSTEM nhân bản (AG-22).
  3. OGKWindowsService       : Dịch vụ Windows (pywin32) chạy dưới LocalSystem + Service Recovery Options (Mục 2.2).
  4. Chống lạm dụng (F5)     : Tuyệt đối không có chế độ ẩn. Nếu Tray UI không thể hiển thị biểu tượng, Agent tự dừng.

KIẾN TRÚC SESSION 0 (AG-22): các lời gọi Win32 gắn với phiên đăng nhập (GetForegroundWindow, GetLastInputInfo,
LockWorkStation) không hoạt động đúng trong phiên 0 của Windows Service. Vì vậy dịch vụ (SYSTEM) chỉ làm "người giám
sát": nó chạy tiến trình agent (`service.py --run --user-session ...`) trong phiên đăng nhập đang hoạt động bằng
token SYSTEM nhân bản sang phiên đó (như các phần mềm quản lý phụ huynh thương mại). Nhờ vậy agent thấy cửa sổ/khóa
máy được, mà tài khoản trẻ (không phải Administrator) không kết thúc được tiến trình và không ghi được CSDL (F5).
Có thể chạy thủ công cho demo/dev: `python service.py --run` (thêm `--enforce` để khóa máy thật).
"""

import argparse
import logging
import logging.handlers
import os
import subprocess
import sys
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _AGENT_DIR not in sys.path:  # cần khi chạy dưới pythonservice.exe (không tự thêm thư mục script vào sys.path)
    sys.path.insert(0, _AGENT_DIR)

from dns_proxy.dns_server import DNSProxyServer
from dns_proxy.doh_firewall import DohFirewall, is_admin as _is_admin
from features import FocusSession, ReminderManager
from dns_proxy.rules import PolicyRuleEngine, extract_registered_domain
from process_monitor.classifier import AppClassifier
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import ScreenTimePolicy
from process_monitor.tracker import WindowTracker
from local_cache import AsyncEventWriter, LocalAgentCache, enforce_directory_acl_windows
from sync_client import AgentSyncClient
from tray_ui import AntiAbuseVisibilityError, LocalIPCClient, LocalIPCServer, TrayUIManager

logger = logging.getLogger("ogk.agent")

DEFAULT_IPC_PORT = 18153
DEFAULT_SERVER_URL = os.getenv("OGK_SERVER_URL", "http://127.0.0.1:8000")


def default_data_dir() -> str:
    """Thư mục dữ liệu của agent (cùng quy tắc với LocalAgentCache)."""
    return os.getenv("OGK_AGENT_DATA_DIR", os.path.join(_AGENT_DIR, "data"))


def configure_scm_recovery_options(service_name: str = "OGKAgentService") -> bool:
    """
    Cấu hình Service Recovery Options của Windows Service Control Manager (SCM) theo Mục 2.2:
    Tự động khởi động lại dịch vụ sau 5 giây nếu gặp sự cố ngoài ý muốn.
    """
    if sys.platform != "win32":
        return False
    try:
        cmd = [
            "sc.exe",
            "failure",
            service_name,
            "reset=",
            "86400",
            "actions=",
            "restart/5000/restart/5000/restart/5000",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=5)
        return res.returncode == 0
    except Exception:
        return False


def _configure_logging(verbose: bool = False, log_file: Optional[str] = None) -> None:
    handlers: List[logging.Handler] = [logging.StreamHandler()]
    if log_file:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(log_file)), exist_ok=True)
            handlers.append(
                logging.handlers.RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            )
        except OSError:
            pass
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


class OGKAgentOrchestrator:
    """
    Bộ điều phối trung tâm của OGK-Agent kết nối toàn bộ các phân hệ:
    - Kho đệm SQLite ngoại tuyến (`LocalAgentCache`) + bộ ghi sự kiện nền theo lô (`AsyncEventWriter`)
    - Bộ lọc DNS cục bộ (`DNSProxyServer`, UDP+TCP) + trang giải thích chặn (`block_server`)
    - Bộ đếm thời gian & Kiểm soát tiến trình SHA-256 (`ScreenTimeManager`) chạy trong luồng `tick` nền
    - Trình đồng bộ máy chủ: heartbeat 60 giây + WebSocket lệnh khẩn < 5 giây (`AgentSyncClient`)
    - Kênh IPC cục bộ cho Tray UI (`LocalIPCServer`) và dữ liệu minh bạch cho trẻ

    Tham số an toàn (mặc định TẮT để test/dev không khóa máy, không kết thúc tiến trình, không đổi DNS/ACL thật):
      enforce              : True -> khóa máy (LockWorkStation), thu nhỏ/kết thúc ứng dụng thật.
      manage_dns_adapters  : True -> trỏ DNS các card mạng về 127.0.0.1 (cần Administrator, dns_port=53).
      start_block_server   : True -> phục vụ trang giải thích chặn tại 127.0.0.1:block_server_port.
      publish_ipc_endpoint : True -> ghi cổng + token IPC vào <data_dir>/public/ipc.json cho tiến trình tray đọc.
      strict_acl           : True -> gỡ kế thừa quyền và chỉ SYSTEM/Administrators được ghi vào <data_dir> (F5).
    """

    def __init__(
        self,
        server_url: str = "http://127.0.0.1:8000",
        db_path: Optional[str] = None,
        dns_port: int = 10053,
        ipc_port: int = 0,
        hidden_mode: bool = False,
        can_display_tray_icon: bool = True,
        pinned_cert_sha256: Optional[str] = None,
        custom_transport: Optional[Any] = None,
        offline_expiry_days: float = 7,
        expiry_mode: str = "SAFE_EDUCATIONAL",
        enforce: bool = False,
        enable_websocket: bool = True,
        tick_interval: float = 2.0,
        tracker: Optional[WindowTracker] = None,
        lock_fn: Optional[Any] = None,
        static_dir: Optional[str] = None,
        start_block_server: bool = False,
        block_server_port: int = 80,
        manage_dns_adapters: bool = False,
        publish_ipc_endpoint: bool = False,
        require_tray_report_seconds: Optional[float] = None,
        strict_acl: bool = False,
        usage_save_interval: float = 30.0,
        offline_check_interval: float = 60.0,
        block_doh: bool = False,
        doh_firewall: Optional[DohFirewall] = None,
    ):
        self.enforce = enforce
        self.tick_interval = tick_interval
        self.block_doh = block_doh
        self._doh_injected = doh_firewall is not None
        self.doh_firewall = doh_firewall or DohFirewall()
        self._doh_active = False
        self.start_block_server = start_block_server
        self.block_server_port = block_server_port
        self.manage_dns_adapters = manage_dns_adapters
        self.publish_ipc_endpoint = publish_ipc_endpoint
        self.require_tray_report_seconds = require_tray_report_seconds
        self.usage_save_interval = usage_save_interval
        self.offline_check_interval = offline_check_interval
        self.static_dir = static_dir or os.path.join(_AGENT_DIR, "tray_ui", "web")

        # 1. Kho dữ liệu cục bộ SQLite (WAL) & ACL thư mục cấu hình (Mục 2.2 & F5)
        self.cache = LocalAgentCache(
            db_path=db_path,
            offline_expiry_days=offline_expiry_days,
            expiry_mode=expiry_mode,
        )
        self.data_dir = os.path.dirname(os.path.abspath(self.cache.db_path))
        # Thư mục "public" (trẻ đọc được) chỉ chứa ipc.json; CSDL và khóa mã hóa nằm ngoài tầm với của trẻ
        self.public_dir = os.path.join(self.data_dir, "public")
        enforce_directory_acl_windows(self.data_dir, strict=strict_acl, public_subdir=self.public_dir)

        # Bộ ghi sự kiện nền: đường DNS nóng chỉ thêm vào hàng đợi RAM, việc ghi SQLite làm theo lô ở luồng riêng (AG-09)
        self.event_writer = AsyncEventWriter(self.cache, identity_provider=self._identity)

        # 2. Bộ phân loại SHA-256, theo dõi cửa sổ (Idle 5 phút) và quản lý thời gian (F1, F2)
        self.classifier = AppClassifier()
        self.tracker = tracker or WindowTracker(classifier=self.classifier, idle_threshold_seconds=300.0)
        self.policy_model = ScreenTimePolicy()

        # Dữ liệu minh bạch cho trẻ (chỉ ở RAM, chỉ tên miền cấp hai / tên .exe - NT2)
        self.recent_blocks: Deque[Dict[str, Any]] = deque(maxlen=100)
        self._last_block_notice: Dict[str, float] = {}
        self.tray_reported_visible: Optional[bool] = None
        self._tray_reported_ts: Optional[float] = None
        self._started_ts: float = time.time()
        self._offline_expiry_applied = False

        # 3. Khay hệ thống & kênh IPC cục bộ (Mục 2.2, NT1, F5)
        self.ipc_server = LocalIPCServer(
            host="127.0.0.1",
            port=ipc_port,
            get_status_cb=self.get_live_agent_status,
            get_my_day_cb=self.get_child_transparency_report,
            submit_request_cb=self._handle_ipc_child_request,
            pair_cb=self.pair_via_ipc,
            get_notifications_cb=lambda since: self.tray_ui.get_notifications_since(since),
            get_audit_cb=self.get_audit_items,
            get_blocked_cb=self.get_recent_blocks,
            get_requests_cb=self.get_child_requests,
            get_reminders_cb=self.ipc_get_reminders,
            add_reminder_cb=self.ipc_add_reminder,
            done_reminder_cb=self.ipc_done_reminder,
            get_tasks_cb=self.ipc_get_tasks,
            claim_task_cb=self.ipc_claim_task,
            focus_start_cb=self.ipc_start_focus,
            focus_stop_cb=self.ipc_stop_focus,
            tray_status_cb=self.on_tray_status,
            static_dir=self.static_dir,
        )
        self.tray_ui = TrayUIManager(
            hidden_mode=hidden_mode,
            can_display_icon=can_display_tray_icon,
            on_self_stop_callback=lambda reason: self.stop(),
        )

        # 4. ScreenTimeManager: mọi sự kiện F3 của bộ đếm giờ chảy vào hàng đợi SQLite (AG-07)
        self.screen_time_manager = ScreenTimeManager(
            policy=self.policy_model,
            tracker=self.tracker,
            on_warning=self._on_screen_time_warning,
            on_action=self._on_screen_time_action,
            on_event=self._on_manager_event,
            enable_real_actions=enforce,
            lock_fn=lock_fn,
        )
        # 5. DNS Proxy Server gắn callback ghi nhận sự kiện chuẩn 7 trường F3
        self.dns_server = DNSProxyServer(
            listen_host="127.0.0.1",
            listen_port=dns_port,
            on_dns_event=self._on_dns_packet_event,
        )

        # 6. AgentSyncClient kết nối OGK-Server (heartbeat + WebSocket lệnh khẩn)
        self.sync_client = AgentSyncClient(
            server_url=server_url,
            cache=self.cache,
            rule_engine=self.dns_server.rule_engine,
            screen_time_manager=self.screen_time_manager,
            pinned_cert_sha256=pinned_cert_sha256,
            custom_transport=custom_transport,
            on_urgent_command=self._on_urgent_remote_command,
            on_paired=self._on_paired,
            enable_websocket=enable_websocket,
            pre_flush_hook=self.event_writer.flush,
            on_heartbeat_ok=self._on_heartbeat_ok,
        )

        # 7. NC-4 nhắc nhở, NC-6 chế độ tập trung (nối vào bộ đếm giờ, bộ lọc DNS và bộ đồng bộ)
        self.focus = FocusSession(self.cache)
        self.screen_time_manager.focus = self.focus
        self.dns_server.rule_engine.focus = self.focus
        self.sync_client.focus_session = self.focus
        self.reminders = ReminderManager(self.cache, notify=self.tray_ui.notify)

        self.is_running = False
        self._tick_stop = threading.Event()
        self._tick_thread: Optional[threading.Thread] = None
        self.tick_errors = 0
        self._block_httpd = None
        self._block_thread: Optional[threading.Thread] = None
        self._adapters_changed: List[str] = []

        # Nếu máy đã ghép đôi từ trước thì dùng ngay device_id/child_id thật
        self._apply_identity_from_cache()

        # Khôi phục bộ đếm trong ngày + chống lùi giờ qua lần khởi động lại (AG-11).
        # Đặt sau cùng vì có thể phát sự kiện CLOCK_TAMPERED, cần đủ các thành phần đã được tạo.
        try:
            self.screen_time_manager.restore_state(self.cache.load_usage_state())
        except Exception:
            logger.exception("Không khôi phục được bộ đếm giờ đã lưu")

    # --------------------------------------------------------------------------
    # ĐỊNH DANH THẬT SAU KHI GHÉP ĐÔI (AG-07)
    # --------------------------------------------------------------------------
    def _identity(self) -> Tuple[Optional[str], Optional[int]]:
        """(device_id, child_id) thật cho bộ ghi sự kiện; (None, None) nếu chưa ghép đôi."""
        dev = self.screen_time_manager.device_id
        if not dev or dev == "dev_local":
            return None, None
        try:
            return dev, int(self.screen_time_manager.child_id)
        except (TypeError, ValueError):
            return dev, None

    def _apply_identity_from_cache(self) -> None:
        try:
            creds = self.cache.load_device_credentials()
        except Exception:
            logger.exception("Không đọc được thông tin thiết bị đã lưu")
            return
        if creds:
            self._on_paired(creds["device_id"], creds["child_id"])

    def _on_paired(self, device_id: str, child_id: int) -> None:
        self.screen_time_manager.set_identity(device_id, child_id)
        self.dns_server.device_id = str(device_id)
        self.dns_server.child_id = child_id

    # --------------------------------------------------------------------------
    # CALLBACKS NỘI BỘ KẾT NỐI CÁC PHÂN HỆ (NT1, NT2, NT4, F3)
    # --------------------------------------------------------------------------
    def _on_manager_event(self, evt) -> None:
        """Mọi sự kiện F3 do ScreenTimeManager phát sinh (app_start/app_stop/quota_warning/locked...) -> hàng đợi ghi nền."""
        self.event_writer.put(str(evt.type), evt.subject, evt.duration_sec, evt.policy_id, evt.ts)

    def _on_screen_time_warning(self, remaining_minutes: int, warning_type: str) -> None:
        # Sự kiện quota_warning đã do ScreenTimeManager ghi (qua _on_manager_event); ở đây chỉ báo cho trẻ.
        if warning_type == "BREAK_REMINDER":
            self.tray_ui.notify(
                title="🌿 Đến giờ nghỉ mắt một chút nhé!",
                message=f"Con đã dùng máy liên tục {remaining_minutes} phút. Nhìn xa 20 giây, đứng dậy vươn vai rồi quay lại nhé.",
                category="BREAK_NT",
            )
            return
        self.tray_ui.notify_quota_warning(remaining_minutes, warning_type)

    def _on_screen_time_action(self, action: str, process_name: str, reason: str) -> None:
        owner = f"Phụ huynh ({self.dns_server.rule_engine.policy_id})"
        if action == "BLOCKED_APP" and reason == "FOCUS_MODE":
            reason, owner = self.focus.describe_reason(), self.focus.owner_label()
        if action == "BLOCKED_APP":
            self._remember_block("app", process_name, reason, owner)
            self.tray_ui.notify_explainable_block(target_subject=process_name, reason=reason, rule_owner=owner)
        elif action == "ENFORCE":
            self.tray_ui.notify_explainable_block(
                target_subject=process_name,
                reason=f"Hết hạn mức hoặc đến giờ nghỉ ngơi ({reason}). Máy sẽ khóa sau khoảng ân hạn để con kịp lưu bài.",
                rule_owner="Phụ huynh",
            )
        elif action == "LOCKED":
            self.tray_ui.notify(
                title="🔒 Máy đã được khóa",
                message=f"Lý do: {reason}. Con có thể bấm 'Xin thêm giờ' sau khi mở khóa.",
                category="LOCKED_NT4",
            )
        elif action == "CLOCK_TAMPERED":
            self.tray_ui.notify(
                title="🕒 Đã phát hiện thay đổi đồng hồ hệ thống",
                message="Thời gian dùng máy vẫn được tính theo đồng hồ chuẩn của phần cứng, không bị ảnh hưởng.",
                category="CLOCK_TAMPER_NT4",
            )

    def _remember_block(self, kind: str, subject: str, reason: str, owner: str) -> None:
        """Lưu vào danh sách 'vừa bị chặn' (chỉ RAM) để giao diện trẻ hiển thị lý do + ai đặt luật (NT4)."""
        now = time.time()
        if self.recent_blocks:
            last = self.recent_blocks[0]
            if last["subject"] == subject and now - last["ts"] < 30:
                return  # trình duyệt thử lại liên tục -> không lặp mục
        self.recent_blocks.appendleft(
            {"ts": int(now), "kind": kind, "subject": subject, "reason": reason, "rule_owner": owner}
        )

    def _on_dns_packet_event(self, qname: str, action: str, reason: str) -> None:
        sld = extract_registered_domain(qname)
        evt_type = "blocked_domain" if action == "BLOCKED" else "domain_query"
        # Chỉ thêm vào hàng đợi RAM (vài micro-giây); việc ghi SQLite do luồng nền làm theo lô (AG-09)
        self.event_writer.put(evt_type, sld, 0, self.dns_server.rule_engine.policy_id)
        if action == "BLOCKED":
            owner = f"Phụ huynh ({self.dns_server.rule_engine.policy_id})"
            self._remember_block("domain", sld, reason, owner)
            # Trình duyệt thử lại nhiều lần: chỉ thông báo tối đa 1 lần/phút cho mỗi tên miền
            now = time.time()
            if now - self._last_block_notice.get(sld, 0.0) >= 60.0:
                self._last_block_notice[sld] = now
                self.tray_ui.notify_explainable_block(target_subject=sld, reason=reason, rule_owner=owner)

    def _on_urgent_remote_command(self, cmd_type: str, payload: Dict[str, Any]) -> None:
        if cmd_type == "LOCK_NOW":
            reason = str(payload.get("reason", "Phụ huynh yêu cầu tạm khóa máy."))
            self.tray_ui.notify(
                title="🔒 Thông báo tạm khóa máy từ Bố/Mẹ",
                message=f"Lý do: {reason}",
                category="URGENT_LOCK_NT4",
            )
            # Khóa NGAY (không chờ vòng tick) để lệnh khẩn có hiệu lực trong vài giây (F4)
            self.screen_time_manager.lock_workstation(reason="PARENT_LOCK", subject="parent_lock", record_event=False)
        elif cmd_type == "ADD_TIME":
            minutes = int(payload.get("minutes", 15))
            self.tray_ui.notify(
                title=f"🎉 Bố/Mẹ vừa cộng thêm +{minutes} phút!",
                message=(
                    "Nhiệm vụ của con đã được duyệt, con được thưởng thêm giờ. Giỏi lắm!"
                    if payload.get("task_id") is not None
                    else "Yêu cầu của con đã được duyệt. Chúc con học tập và giải trí vui vẻ!"
                ),
                category="OVERRIDE_GRANTED_NT3",
            )
        elif cmd_type == "FOCUS_START":
            snap = self.focus.snapshot()
            if snap["active"]:
                self._record_focus_event("focus_start", snap["remaining_seconds"])
                self.tray_ui.notify(
                    title="🎯 Bố/Mẹ bắt đầu giờ tập trung",
                    message=f"Đến {time.strftime('%H:%M', time.localtime(snap['ends_ts']))}. Game và mạng xã hội tạm nghỉ, việc học vẫn dùng bình thường.",
                    category="FOCUS_NT",
                )
        elif cmd_type == "FOCUS_STOP":
            self.tray_ui.notify(title="🎯 Bố/Mẹ đã kết thúc giờ tập trung", message="Con có thể dùng máy như bình thường.", category="FOCUS_NT")
        elif cmd_type == "SYNC_REMINDERS":
            self.tray_ui.notify(title="⏰ Bố/Mẹ vừa cập nhật nhắc nhở", message="Con xem mục 'Nhắc nhở của con' nhé.", category="REMINDER_NT")
        elif cmd_type == "SYNC_TASKS":
            self.tray_ui.notify(title="⭐ Có nhiệm vụ mới / cập nhật", message="Con xem mục 'Nhiệm vụ của con' nhé.", category="TASK_NT")
        elif cmd_type == "UNLOCK":
            self.tray_ui.notify(
                title="🔓 Bố/Mẹ đã mở khóa máy",
                message="Con có thể tiếp tục sử dụng máy tính.",
                category="UNLOCK_NT4",
            )
        elif cmd_type == "REQUEST_REJECTED":
            note = str(payload.get("parent_note") or "")
            self.tray_ui.notify(
                title="💬 Bố/Mẹ đã trả lời yêu cầu của con",
                message=("Bố/Mẹ chưa đồng ý lần này" + (f": {note}" if note else ".")),
                category="REQUEST_REJECTED_NT3",
            )
        elif cmd_type == "SYNC_POLICY":
            self.tray_ui.notify(
                title="📋 Bố/Mẹ vừa cập nhật quy tắc",
                message="Con có thể xem nhật ký thay đổi quy tắc trong mục 'Nhật ký của Bố/Mẹ'.",
                category="POLICY_UPDATED_NT5",
            )
        elif cmd_type == "WIPE_LOCAL_CACHE":
            # F3: xóa cả sự kiện đang chờ ghi và dữ liệu hiển thị cục bộ trong RAM
            self.event_writer.discard_pending()
            self.cache.wipe_all_activity_data()
            self.recent_blocks.clear()
            self.tray_ui.notifications_history.clear()

    def _handle_ipc_child_request(self, request_type: str, subject: str, reason: str) -> Dict[str, Any]:
        # background=True: nút bấm trả về ngay, việc gửi lên server chạy nền (đã ghi hàng đợi cục bộ trước)
        return self.sync_client.submit_child_unlock_request(
            request_type=request_type,
            subject=subject,
            reason=reason,
            background=True,
        )

    def get_child_requests(self) -> List[Dict[str, Any]]:
        """Lịch sử yêu cầu của trẻ + phản hồi của phụ huynh (NT3), cho GET /ipc/requests."""
        return self.cache.list_requests(limit=50)

    def _on_block_page_unblock(self, domain: str, note: str) -> None:
        """Trẻ bấm 'Con nghĩ trang này bị chặn nhầm' trên trang giải thích chặn (NT3)."""
        self.sync_client.submit_child_unlock_request(
            request_type="UNBLOCK_DOMAIN",
            subject=domain,
            reason=note or "Con nghĩ trang này bị chặn nhầm.",
            background=True,
        )

    # --------------------------------------------------------------------------
    # CHÍNH SÁCH HẾT HẠN KHI MẤT KẾT NỐI (AG-12, Mục 2.3)
    # --------------------------------------------------------------------------
    def _check_offline_expiry(self) -> bool:
        """
        Kiểm tra ĐỊNH KỲ (không chỉ lúc khởi động): nếu quá `offline_expiry_days` ngày không liên lạc được với server,
        áp dụng chế độ hết hạn (SAFE_EDUCATIONAL / FAIL_OPEN / FAIL_CLOSED) lên bộ đếm giờ và bộ lọc DNS đang chạy.
        Trả về True nếu đang ở trạng thái hết hạn.
        """
        policy = self.cache.load_cached_policy()
        if not policy:
            return False
        expired = bool(policy.get("is_offline_expired"))
        if expired and not self._offline_expiry_applied:
            self.sync_client._apply_verified_policy_to_engines(policy)
            self._offline_expiry_applied = True
            mode = policy.get("expiry_mode_applied", "SAFE_EDUCATIONAL")
            self.event_writer.put("quota_warning", "offline_expired", 0, self.dns_server.rule_engine.policy_id)
            self.tray_ui.notify(
                title="📡 Máy đã lâu chưa kết nối với Bố/Mẹ",
                message=f"Máy tạm áp dụng chế độ an toàn khi mất kết nối ({mode}) cho đến khi kết nối lại.",
                category="OFFLINE_EXPIRED_NT4",
            )
        return expired

    def _on_heartbeat_ok(self) -> None:
        """Heartbeat thành công: nếu đang ở chế độ hết hạn offline thì tải lại chính sách thật của phụ huynh."""
        if self._offline_expiry_applied:
            if self.sync_client.fetch_and_apply_latest_policy():
                self._offline_expiry_applied = False
                self.tray_ui.notify(
                    title="✅ Đã kết nối lại với Bố/Mẹ",
                    message="Máy đã nhận lại quy tắc mới nhất.",
                    category="ONLINE_AGAIN_NT4",
                )

    # --------------------------------------------------------------------------
    # IPC: GHÉP ĐÔI, TRAY TRẠNG THÁI, DỮ LIỆU MINH BẠCH (NT1, NT3, NT4, NT5, F5)
    # --------------------------------------------------------------------------
    def pair_via_ipc(self, code: str, device_name: str = "") -> Dict[str, Any]:
        """Nhập mã 8 ký tự lúc cài đặt. Chỉ khi máy chưa được ghép đôi. Không trả bí mật về cho giao diện."""
        if self.cache.load_device_credentials():
            raise ValueError("Máy này đã được ghép đôi với phụ huynh.")
        data = self.sync_client.pair_device(code, device_name.strip() or None)
        # Đồng bộ ngay (không chờ 60 giây): nhịp tim đầu tiên + nhật ký thay đổi luật
        threading.Thread(target=self._post_pair_sync, name="ogk-post-pair", daemon=True).start()
        return {"ok": True, "device_id": data.get("device_id"), "child_id": data.get("child_id")}

    def _post_pair_sync(self) -> None:
        try:
            self.sync_client.send_heartbeat()
            self.sync_client.fetch_and_cache_audit_logs()
        except Exception:
            logger.exception("Đồng bộ sau ghép đôi thất bại")

    def on_tray_status(self, visible: bool) -> Dict[str, Any]:
        """Tray báo biểu tượng đã hiển thị chưa. Không hiển thị được -> agent tự dừng (F5 chống chạy ẩn)."""
        self.tray_reported_visible = bool(visible)
        self._tray_reported_ts = time.time()
        if not visible:
            logger.error("Tray báo không hiển thị được biểu tượng -> agent tự dừng (F5).")
            threading.Thread(target=self._self_stop, name="ogk-self-stop", daemon=True).start()
            return {"ok": True, "agent_stopping": True}
        return {"ok": True, "agent_stopping": False}

    def _self_stop(self) -> None:
        """
        NC-5: agent tự dừng (watchdog F5 / tray không hiển thị được). Trước khi dừng, ghi sự kiện `agent_stopping` và cố
        gửi lên server ngay để phụ huynh nhận thông báo (sau đó heartbeat sẽ ngừng, server cũng phát hiện mất liên lạc).
        """
        try:
            self.event_writer.put("quota_warning", "agent_stopping", 0, self.dns_server.rule_engine.policy_id)
            self.event_writer.flush()
            self.sync_client.flush_offline_events()
        except Exception:
            logger.exception("Không gửi được tín hiệu agent_stopping")
        self.stop()

    def _check_tray_watchdog(self) -> None:
        limit = self.require_tray_report_seconds
        if not limit:
            return
        last = self._tray_reported_ts or self._started_ts
        if time.time() - last > limit:
            logger.error("Không nhận được báo cáo hiển thị từ tray trong %.0f giây -> agent tự dừng (F5).", limit)
            threading.Thread(target=self._self_stop, name="ogk-self-stop", daemon=True).start()

    # --------------------------------------------------------------------------
    # IPC: NHẮC NHỞ (NC-4), NHIỆM VỤ (NC-7), TẬP TRUNG (NC-6)
    # --------------------------------------------------------------------------
    def ipc_get_reminders(self) -> List[Dict[str, Any]]:
        return self.reminders.snapshot()

    def ipc_add_reminder(self, title: str, minutes: Any) -> Dict[str, Any]:
        return self.reminders.add_child_reminder(title, minutes)

    def ipc_done_reminder(self, reminder_id: Any) -> Dict[str, Any]:
        return {"ok": self.reminders.finish(reminder_id)}

    def ipc_get_tasks(self) -> List[Dict[str, Any]]:
        return self.cache.list_tasks()

    def ipc_claim_task(self, task_id: Any, note: str = "") -> Dict[str, Any]:
        """Trẻ bấm 'Con đã xong': ghi cục bộ trước (không mất khi mất mạng), gửi lên server ở luồng nền (NC-7)."""
        try:
            tid = int(task_id)
        except (TypeError, ValueError):
            raise ValueError("Mã nhiệm vụ không hợp lệ")
        task = self.cache.get_task(tid)
        if task is None:
            raise ValueError("Không tìm thấy nhiệm vụ này.")
        if task["status"] != "ASSIGNED" or not self.cache.mark_task_claimed(tid, note):
            raise ValueError("Nhiệm vụ này đã được báo xong rồi, con chờ Bố/Mẹ xem nhé.")
        self.sync_client.claim_task_in_background()
        return {"ok": True, "task": self.cache.get_task(tid)}

    def _record_focus_event(self, subject: str, duration_sec: int = 0) -> None:
        self.event_writer.put("quota_warning", subject, int(duration_sec), self.dns_server.rule_engine.policy_id)

    def ipc_start_focus(self, minutes: Any) -> Dict[str, Any]:
        snap = self.focus.start(minutes, "CHILD")
        self._record_focus_event("focus_start", int(minutes) * 60)
        self.tray_ui.notify(
            title="🎯 Con bắt đầu giờ tập trung",
            message=f"Đến {time.strftime('%H:%M', time.localtime(snap['ends_ts']))}. Chúc con học thật tốt!",
            category="FOCUS_NT",
        )
        return snap

    def ipc_stop_focus(self) -> Dict[str, Any]:
        stopped = self.focus.stop("CHILD")  # PermissionError nếu phiên do Bố/Mẹ đặt
        if stopped:
            self.tray_ui.notify(title="🎯 Con đã dừng giờ tập trung", message="Con có thể dùng máy như bình thường.", category="FOCUS_NT")
        return {"ok": stopped}

    def _poll_focus_end(self) -> None:
        ended = self.focus.poll_end()
        if ended:
            self._record_focus_event("focus_end", ended["duration_sec"])
            if not ended["early"]:
                self.tray_ui.notify(
                    title="🎉 Hết giờ tập trung",
                    message="Con làm tốt lắm! Con có thể nghỉ ngơi hoặc dùng máy như bình thường.",
                    category="FOCUS_NT",
                )

    def get_recent_blocks(self) -> List[Dict[str, Any]]:
        return list(self.recent_blocks)

    def get_audit_items(self) -> List[Dict[str, Any]]:
        """Nhật ký thay đổi luật của phụ huynh đã lưu cục bộ (NT5)."""
        import json as _json

        items = []
        for row in self.cache.get_local_child_summary().get("audit_logs", []):
            item = dict(row)
            for key in ("old_value_json", "new_value_json"):
                raw = item.pop(key, None)
                try:
                    item[key[: -len("_json")]] = _json.loads(raw) if raw is not None else None
                except (TypeError, ValueError):
                    item[key[: -len("_json")]] = raw
            items.append(item)
        return items

    # --------------------------------------------------------------------------
    # API DỮ LIỆU MINH BẠCH CHO TRAY UI (NT1, NT3, NT5)
    # --------------------------------------------------------------------------
    def get_live_agent_status(self) -> Dict[str, Any]:
        rem_sec = int(self.screen_time_manager.get_remaining_entertainment_seconds())
        return {
            "is_running": self.is_running,
            "is_tray_visible": self.tray_ui.is_icon_visible,
            "is_locked_by_parent": self.sync_client.is_locked_by_parent,
            "lock_reason": self.sync_client.lock_reason,
            "remaining_entertainment_seconds": rem_sec,
            "remaining_entertainment_minutes": rem_sec // 60,
            "study_used_seconds": int(self.screen_time_manager.study_seconds_used),
            "entertainment_used_seconds": int(self.screen_time_manager.entertainment_seconds_used),
            "total_active_seconds": int(self.screen_time_manager.total_active_seconds),
            "policy_id": self.dns_server.rule_engine.policy_id,
            "policy_version": self.dns_server.rule_engine.policy_version,
            "grace_period_seconds": int(self.screen_time_manager.grace_period_remaining_seconds),
            "is_paired": bool(self.cache.load_device_credentials()),
            "websocket_connected": self.sync_client.websocket_connected,
            "enforcing": self.enforce,
            "offline_expired": self._offline_expiry_applied,
            "offline_limit_minutes": self._offline_limit_minutes_today(),
            "focus": self.focus.snapshot(),
            "next_reminder": self.reminders.next_reminder(),
            "block_doh_active": self._doh_active,
        }

    def _offline_limit_minutes_today(self) -> int:
        """NC-1: số phút giải trí Bố/Mẹ cho phép KHI MẤT KẾT NỐI quá hạn (hôm nay là ngày thường hay cuối tuần)."""
        try:
            wk, we = self.cache.offline_limits_from_policy(self.cache.load_cached_policy())
        except Exception:
            wk, we = self.cache.DEFAULT_OFFLINE_WEEKDAY_MINUTES, self.cache.DEFAULT_OFFLINE_WEEKEND_MINUTES
        return we if time.localtime().tm_wday >= 5 else wk

    def get_child_transparency_report(self) -> Dict[str, Any]:
        """
        Trả về dữ liệu cho màn hình 'Hôm nay em đã dùng gì' và 'Nhật ký thay đổi luật của phụ huynh' (NT5 & F3).
        """
        self.event_writer.flush()
        summary = self.cache.get_local_child_summary()
        summary["status"] = self.get_live_agent_status()
        return summary

    # --------------------------------------------------------------------------
    # VÒNG TICK NỀN: ĐẾM GIỜ, CẢNH BÁO, CHẶN APP, KHÓA MÁY (AG-02, AG-03)
    # --------------------------------------------------------------------------
    def _save_usage_state(self) -> None:
        try:
            self.cache.save_usage_state(self.screen_time_manager.export_state())
        except Exception:
            logger.exception("Không lưu được bộ đếm giờ")

    def _tick_loop(self) -> None:
        last = time.monotonic()
        last_save = last
        last_offline_check = last
        while not self._tick_stop.wait(self.tick_interval):
            now = time.monotonic()
            # Chặn "nhảy vọt" khi máy ngủ/treo: không cộng quá 5 chu kỳ cho một lần tick
            elapsed = min(now - last, self.tick_interval * 5.0)
            last = now
            try:
                self.screen_time_manager.tick(elapsed)
                # Phụ huynh đang khóa máy từ xa: khóa lại nếu trẻ mở khóa (có giãn cách)
                if self.sync_client.is_locked_by_parent:
                    self.screen_time_manager.lock_workstation(
                        reason="PARENT_LOCK", subject="parent_lock", record_event=False
                    )
                self._check_tray_watchdog()
                self.reminders.check()
                self._poll_focus_end()
                if now - last_save >= self.usage_save_interval:
                    last_save = now
                    self._save_usage_state()
                if now - last_offline_check >= self.offline_check_interval:
                    last_offline_check = now
                    self._check_offline_expiry()
            except Exception:
                self.tick_errors += 1
                logger.exception("Vòng tick gặp lỗi (sẽ tiếp tục ở chu kỳ sau)")

    # --------------------------------------------------------------------------
    # VÒNG ĐỜI KHỞI ĐỘNG & DỪNG AGENT (CHỐNG LẠM DỤNG F5)
    # --------------------------------------------------------------------------
    def start(
        self,
        start_dns_socket: bool = True,
        start_background_heartbeat: bool = True,
        start_tick_loop: bool = True,
    ) -> None:
        """
        Khởi động toàn bộ OGK-Agent:
        1. Kiểm tra điều kiện Chống lạm dụng (Mục F5): Nếu không hiển thị được biểu tượng khay hệ thống,
           Agent bắt buộc phải tự dừng ngay lập tức!
        2. Khởi chạy máy chủ IPC cục bộ (có xác thực `X-Local-IPC-Token`) và bộ ghi sự kiện nền.
        3. Khởi chạy DNS Proxy Server (+ trang giải thích chặn, + đặt DNS card mạng nếu được bật).
        4. Khởi chạy vòng tick nền và luồng đồng bộ (heartbeat 60 giây + WebSocket lệnh khẩn).
        """
        # Bước 1: Kiểm tra bắt buộc hiển thị Tray Icon (F5 Anti-Stealth)
        self.tray_ui.enforce_anti_stealth_and_start()

        # Bước 2: Mở kênh IPC cục bộ giữa Service và Tray UI (Mục 2.2) + bộ ghi sự kiện nền
        ipc_port = self.ipc_server.start()
        self.tray_ui.ipc_client = LocalIPCClient(port=ipc_port, ipc_token=self.ipc_server.ipc_token)
        if self.publish_ipc_endpoint:
            self._write_ipc_discovery()
        self.event_writer.start()

        # Bước 3: Bật DNS Proxy (nếu được yêu cầu) + block server + DNS card mạng
        if start_dns_socket:
            self.dns_server.start()
            self._start_block_server()
            self._configure_dns_adapters()
            self._configure_doh_firewall()

        # Bước 4: Vòng tick nền và luồng đồng bộ
        try:
            self._check_offline_expiry()  # áp dụng ngay nếu đã hết hạn offline từ trước khi khởi động
        except Exception:
            logger.exception("Không kiểm tra được hạn offline lúc khởi động")
        if start_tick_loop:
            self._tick_stop.clear()
            self._tick_thread = threading.Thread(target=self._tick_loop, name="ogk-tick-loop", daemon=True)
            self._tick_thread.start()
        if start_background_heartbeat:
            self.sync_client.start_background_sync()

        self.is_running = True

    def _write_ipc_discovery(self) -> None:
        """Ghi cổng + token IPC vào <data_dir>/public/ipc.json để tray (chạy trong phiên của trẻ) biết cách kết nối."""
        import json as _json

        path = os.path.join(self.public_dir, "ipc.json")
        try:
            os.makedirs(self.public_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                _json.dump({"host": "127.0.0.1", "port": self.ipc_server.port, "token": self.ipc_server.ipc_token}, fh)
        except OSError:
            logger.exception("Không ghi được %s", path)

    def _start_block_server(self) -> None:
        if not self.start_block_server:
            return
        try:
            from dns_proxy.block_server import create_block_server

            self._block_httpd = create_block_server(
                port=self.block_server_port,
                on_unblock_callback=self._on_block_page_unblock,
                rule_engine=self.dns_server.rule_engine,
            )
        except OSError as exc:
            logger.warning(
                "Không mở được trang giải thích chặn ở cổng %s (cần quyền Administrator hoặc cổng đang bận): %s",
                self.block_server_port,
                exc,
            )
            return
        self._block_thread = threading.Thread(
            target=self._block_httpd.serve_forever, name="ogk-block-server", daemon=True
        )
        self._block_thread.start()

    def _configure_dns_adapters(self) -> None:
        if not self.manage_dns_adapters:
            return
        if self.dns_server.listen_port != 53:
            logger.warning("Bỏ qua đặt DNS card mạng: DNS proxy đang nghe cổng %s (cần 53).", self.dns_server.listen_port)
            return
        self._adapters_changed = set_dns_to_localhost_all()

    def _configure_doh_firewall(self) -> None:
        """NC-10: chặn DoH/DoT ở tầng mạng (chỉ khi bật --block-doh và có quyền Administrator)."""
        if not self.block_doh:
            return
        if not self._doh_injected and not _is_admin():
            logger.warning("Bỏ qua --block-doh: cần quyền Administrator để tạo luật tường lửa.")
            return
        try:
            self.doh_firewall.apply()
            self._doh_active = True
        except Exception:
            logger.exception("Không chặn được DoH ở tầng mạng")

    def _restore_doh_firewall(self) -> None:
        if not (self._doh_active or self.block_doh):
            return
        try:
            self.doh_firewall.remove()
        finally:
            self._doh_active = False

    def _restore_dns_adapters(self) -> None:
        if not self._adapters_changed:
            return
        restore_dns_all(self._adapters_changed)
        self._adapters_changed = []

    def stop(self) -> None:
        """Dừng toàn bộ các dịch vụ của OGK-Agent một cách an toàn."""
        self.is_running = False
        self._tick_stop.set()
        if self._tick_thread and self._tick_thread is not threading.current_thread():
            self._tick_thread.join(timeout=3.0)
        try:
            self.screen_time_manager.close_session()
        except Exception:
            logger.exception("Không ghi được app_stop cuối phiên")
        self._save_usage_state()
        try:
            self.sync_client.stop_background_sync()
        except Exception:
            logger.exception("Không dừng được luồng đồng bộ")
        try:
            self._restore_doh_firewall()  # gỡ luật chặn DoH để không để lại luật mồ côi
        except Exception:
            logger.exception("Không gỡ được luật tường lửa chặn DoH")
        try:
            self._restore_dns_adapters()  # phải khôi phục DNS trước khi tắt proxy để trẻ không mất mạng
        except Exception:
            logger.exception("Không khôi phục được DNS card mạng")
        try:
            if self._block_httpd is not None:
                self._block_httpd.shutdown()
                self._block_httpd.server_close()
                self._block_httpd = None
        except Exception:
            logger.exception("Không dừng được block server")
        try:
            if self.dns_server.is_running:
                self.dns_server.stop()
        except Exception:
            logger.exception("Không dừng được DNS proxy")
        try:
            if self.ipc_server.is_running:
                self.ipc_server.stop()
        except Exception:
            logger.exception("Không dừng được IPC server")
        try:
            self.event_writer.stop(flush=True)  # ghi nốt các sự kiện còn trong hàng đợi
        except Exception:
            logger.exception("Không xả được hàng đợi sự kiện")
        if self.publish_ipc_endpoint:
            try:
                os.remove(os.path.join(self.public_dir, "ipc.json"))
            except OSError:
                pass


# ==============================================================================
# ĐỔI DNS CARD MẠNG (dùng chung cho orchestrator và dịch vụ)
# ==============================================================================
def set_dns_to_localhost_all() -> List[str]:
    from dns_proxy import adapter_config

    changed = []
    for adapter in adapter_config.get_active_adapters():
        if adapter_config.set_dns_to_localhost(adapter):
            changed.append(adapter)
    return changed


def restore_dns_all(adapters: List[str]) -> None:
    from dns_proxy import adapter_config

    for adapter in adapters:
        adapter_config.restore_dns_to_dhcp(adapter)


# ==============================================================================
# CHẠY AGENT TRONG PHIÊN ĐĂNG NHẬP CỦA TRẺ (AG-22)
# ==============================================================================
NO_ACTIVE_SESSION = 0xFFFFFFFF


class Win32SessionApi:
    """Các lời gọi Win32 để chạy một tiến trình trong phiên đăng nhập đang hoạt động bằng token SYSTEM nhân bản."""

    def active_session_id(self) -> int:
        import win32ts

        return win32ts.WTSGetActiveConsoleSessionId()

    @staticmethod
    def _enable_privileges() -> None:
        import win32api
        import win32con
        import win32security

        token = win32security.OpenProcessToken(
            win32api.GetCurrentProcess(), win32security.TOKEN_ADJUST_PRIVILEGES | win32security.TOKEN_QUERY
        )
        names = (
            win32security.SE_TCB_NAME,
            win32security.SE_ASSIGNPRIMARYTOKEN_NAME,
            win32security.SE_INCREASE_QUOTA_NAME,
        )
        privileges = [
            (win32security.LookupPrivilegeValue(None, name), win32security.SE_PRIVILEGE_ENABLED) for name in names
        ]
        win32security.AdjustTokenPrivileges(token, False, privileges)

    def launch_in_session(self, session_id: int, command_line: str, cwd: str) -> Tuple[Any, int]:
        import win32api
        import win32con
        import win32process
        import win32profile
        import win32security

        self._enable_privileges()
        token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.MAXIMUM_ALLOWED)
        primary = win32security.DuplicateTokenEx(
            token, win32security.SecurityImpersonation, win32con.MAXIMUM_ALLOWED, win32security.TokenPrimary, None
        )
        win32security.SetTokenInformation(primary, win32security.TokenSessionId, session_id)
        startup = win32process.STARTUPINFO()
        startup.lpDesktop = "winsta0\\default"
        env = win32profile.CreateEnvironmentBlock(primary, False)
        flags = win32con.CREATE_UNICODE_ENVIRONMENT | win32con.NORMAL_PRIORITY_CLASS
        h_process, h_thread, pid, _tid = win32process.CreateProcessAsUser(
            primary, None, command_line, None, None, False, flags, env, cwd, startup
        )
        win32api.CloseHandle(h_thread)
        return h_process, pid

    def is_alive(self, handle: Any) -> bool:
        import win32con
        import win32process

        return win32process.GetExitCodeProcess(handle) == win32con.STILL_ACTIVE

    def terminate(self, handle: Any) -> None:
        import win32api
        import win32process

        try:
            win32process.TerminateProcess(handle, 0)
        finally:
            win32api.CloseHandle(handle)


class SessionProcessLauncher:
    """
    Giữ cho tiến trình agent LUÔN chạy trong phiên đăng nhập đang hoạt động: khởi chạy lại nếu nó thoát,
    đổi sang phiên mới khi người dùng đăng nhập/chuyển đổi, và dừng khi không còn ai đăng nhập.
    `on_up` / `on_down` được gọi khi chuyển trạng thái (dịch vụ dùng để đặt / trả lại DNS card mạng,
    nhằm không làm mất mạng khi agent không chạy).
    """

    def __init__(
        self,
        command_line: str,
        working_dir: str,
        api: Optional[Any] = None,
        poll_interval: float = 5.0,
        on_up: Optional[Callable[[], None]] = None,
        on_down: Optional[Callable[[], None]] = None,
    ):
        self.command_line = command_line
        self.working_dir = working_dir
        self.api = api or Win32SessionApi()
        self.poll_interval = poll_interval
        self.on_up = on_up
        self.on_down = on_down
        self.launch_count = 0
        self._handle: Any = None
        self._session_id: Optional[int] = None
        self._is_up = False
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _set_up(self, up: bool) -> None:
        if up == self._is_up:
            return
        self._is_up = up
        cb = self.on_up if up else self.on_down
        if cb:
            try:
                cb()
            except Exception:
                logger.exception("Callback trạng thái agent thất bại")

    def _terminate_child(self) -> None:
        if self._handle is not None:
            try:
                self.api.terminate(self._handle)
            except Exception:
                logger.exception("Không dừng được tiến trình agent cũ")
            self._handle = None
            self._session_id = None

    def ensure_running(self) -> str:
        """Một bước kiểm tra. Trả về: 'running' | 'started' | 'no_session' | 'error'."""
        try:
            session_id = self.api.active_session_id()
        except Exception:
            logger.exception("Không đọc được phiên đăng nhập đang hoạt động")
            return "error"
        if session_id in (None, NO_ACTIVE_SESSION):
            self._terminate_child()
            self._set_up(False)
            return "no_session"
        if self._handle is not None and self._session_id == session_id and self.api.is_alive(self._handle):
            return "running"
        self._terminate_child()  # tiến trình đã thoát, hoặc đang ở phiên cũ
        try:
            handle, pid = self.api.launch_in_session(session_id, self.command_line, self.working_dir)
        except Exception:
            logger.exception("Không chạy được agent trong phiên %s", session_id)
            self._set_up(False)
            return "error"
        self._handle, self._session_id = handle, session_id
        self.launch_count += 1
        logger.info("Đã chạy agent trong phiên %s (pid %s)", session_id, pid)
        self._set_up(True)
        return "started"

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.ensure_running()
            except Exception:
                logger.exception("Vòng giám sát agent gặp lỗi")
            self._stop.wait(self.poll_interval)

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="ogk-session-launcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5.0)
        self._terminate_child()
        self._set_up(False)


def find_pythonw() -> str:
    """pythonw.exe (không có cửa sổ console) của môi trường đang chạy; dịch vụ chạy bằng pythonservice.exe nên không dùng sys.executable."""
    prefixes = {sys.exec_prefix, sys.prefix, getattr(sys, "base_prefix", sys.prefix)}
    for prefix in prefixes:
        for sub in ("Scripts", ""):
            candidate = os.path.join(prefix, sub, "pythonw.exe")
            if os.path.isfile(candidate):
                return candidate
    return os.path.join(sys.exec_prefix, "pythonw.exe")


def build_session_agent_command(extra_args: Optional[List[str]] = None) -> str:
    args = [
        find_pythonw(),
        os.path.join(_AGENT_DIR, "service.py"),
        "--run", "--enforce", "--user-session", "--strict-acl",
        "--dns-port", "53", "--block-port", "80", "--ipc-port", str(DEFAULT_IPC_PORT),
        "--server", DEFAULT_SERVER_URL,
    ] + list(extra_args or [])
    return subprocess.list2cmdline(args)


# ==============================================================================
# TÍCH HỢP WINDOWS SERVICE (PYWIN32 - MỤC 2.2)
# ==============================================================================
try:
    import win32event
    import win32service
    import win32serviceutil
    import servicemanager

    class OGKWindowsService(win32serviceutil.ServiceFramework):
        _svc_name_ = "OGKAgentService"
        _svc_display_name_ = "OpenGuard Kids Companion Agent Service"
        _svc_description_ = (
            "Dịch vụ đồng hành quản lý thời gian sử dụng máy tính và lọc DNS an toàn cho trẻ em "
            "(Tuân thủ nguyên tắc minh bạch NT1-NT6)."
        )

        def __init__(self, args):
            super().__init__(args)
            self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)
            self.launcher: Optional[SessionProcessLauncher] = None
            self._adapters: List[str] = []

        # ---- DNS card mạng: dịch vụ (SYSTEM) lo, agent trong phiên người dùng chỉ lắng nghe cổng 53 ----
        def _dns_up(self) -> None:
            if os.getenv("OGK_MANAGE_DNS", "1") != "0":
                self._adapters = set_dns_to_localhost_all()

        def _dns_down(self) -> None:
            if self._adapters:
                restore_dns_all(self._adapters)
                self._adapters = []

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            try:
                if self.launcher:
                    self.launcher.stop()  # gọi cả on_down -> trả DNS về DHCP
                self._dns_down()
            finally:
                win32event.SetEvent(self.hWaitStop)

        def SvcDoRun(self):
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, ""),
            )
            configure_scm_recovery_options(self._svc_name_)
            try:
                data_dir = default_data_dir()
                _configure_logging(log_file=os.path.join(data_dir, "agent-service.log"))
                enforce_directory_acl_windows(data_dir, strict=True, public_subdir=os.path.join(data_dir, "public"))
                self.launcher = SessionProcessLauncher(
                    build_session_agent_command(),
                    _AGENT_DIR,
                    on_up=self._dns_up,
                    on_down=self._dns_down,
                )
                self.launcher.start()
            except Exception as exc:
                servicemanager.LogErrorMsg(f"OGK-Agent không khởi động được: {exc!r}")
                self.ReportServiceStatus(win32service.SERVICE_STOPPED)
                return
            win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)

except ImportError:
    OGKWindowsService = None


def _run_forever(args) -> None:
    """Chạy agent trong phiên đăng nhập hiện tại cho tới khi nhấn Ctrl+C (hoặc bị dịch vụ dừng)."""
    agent = OGKAgentOrchestrator(
        server_url=args.server,
        dns_port=args.dns_port,
        ipc_port=args.ipc_port,
        enforce=args.enforce,
        start_block_server=args.block_port is not None,
        block_server_port=args.block_port or 80,
        # Khi do dịch vụ khởi chạy (--user-session) thì DNS card mạng do dịch vụ SYSTEM quản lý
        manage_dns_adapters=args.manage_dns and not args.user_session,
        publish_ipc_endpoint=True,
        strict_acl=args.strict_acl,
        block_doh=args.block_doh,
        # Nhóm CHỐT chế độ khi mất kết nối quá hạn: SAFE_EDUCATIONAL (giữ lọc an toàn + học tập, giải trí tối đa 30/45 phút)
        offline_expiry_days=args.offline_days,
        expiry_mode="SAFE_EDUCATIONAL",
        # F5 chống chạy ẩn: biểu tượng khay phải báo "đang hiển thị" đều đặn, nếu không agent tự dừng.
        # Đặt 0 (--no-tray-watchdog) chỉ để phát triển khi KHÔNG mở giao diện trẻ.
        require_tray_report_seconds=(args.tray_watchdog_seconds if args.tray_watchdog_seconds > 0 else None),
    )
    agent.start(start_dns_socket=True, start_background_heartbeat=True)
    print(f"✔ OGK-Agent đang chạy. IPC: 127.0.0.1:{agent.ipc_server.port} · DNS: 127.0.0.1:{args.dns_port} · "
          f"enforce={args.enforce} · đã ghép đôi={bool(agent.cache.load_device_credentials())}")
    print(f"   Thông tin kết nối cho tray: {os.path.join(agent.public_dir, 'ipc.json')}")
    wd = agent.require_tray_report_seconds
    print(f"   Watchdog F5: {'BẬT, cần mở giao diện trẻ trong ' + str(int(wd)) + ' giây, nếu không agent tự dừng' if wd else 'TẮT (chỉ dùng khi phát triển)'}.")
    print("   Nhấn Ctrl+C để dừng.")
    try:
        while agent.is_running:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        agent.stop()
        print("✅ Đã dừng OGK-Agent.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    # Quản lý dịch vụ Windows: python service.py service install|start|stop|restart|remove  (cần Administrator)
    if len(sys.argv) > 1 and sys.argv[1] == "service":
        if OGKWindowsService is None:
            sys.exit("Thiếu pywin32: pip install pywin32")
        win32serviceutil.HandleCommandLine(OGKWindowsService, argv=[sys.argv[0]] + sys.argv[2:])
        sys.exit(0)

    parser = argparse.ArgumentParser(description="OpenGuard Kids Agent")
    parser.add_argument("--run", action="store_true", help="Chạy liên tục (thay vì kiểm tra nhanh)")
    parser.add_argument("--enforce", action="store_true", help="Cho phép khóa máy / thu nhỏ / kết thúc ứng dụng thật")
    parser.add_argument("--server", default=DEFAULT_SERVER_URL)
    parser.add_argument("--dns-port", type=int, default=10053)
    parser.add_argument("--ipc-port", type=int, default=DEFAULT_IPC_PORT)
    parser.add_argument("--block-port", type=int, default=None, help="Bật trang giải thích chặn ở cổng này")
    parser.add_argument("--manage-dns", action="store_true", help="Trỏ DNS card mạng về 127.0.0.1 (cần Administrator, --dns-port 53)")
    parser.add_argument("--user-session", action="store_true", help="Do dịch vụ khởi chạy trong phiên người dùng (ghi log ra tệp, dịch vụ lo DNS card mạng)")
    parser.add_argument("--strict-acl", action="store_true", help="Gỡ kế thừa quyền thư mục dữ liệu; chỉ SYSTEM/Administrators được ghi")
    parser.add_argument("--block-doh", action="store_true",
                        help="NC-10: chặn DoH/DoT ở tầng mạng bằng Windows Firewall (cần Administrator; chỉ dùng trên máy ảo/máy thật có chủ đích)")
    parser.add_argument("--offline-days", type=float, default=7.0,
                        help="Số ngày mất kết nối tới server thì áp dụng chế độ hết hạn SAFE_EDUCATIONAL (mặc định 7)")
    parser.add_argument("--tray-watchdog-seconds", type=float, default=180.0,
                        help="F5: agent tự dừng nếu biểu tượng khay không báo hiển thị trong số giây này (mặc định 180)")
    parser.add_argument("--no-tray-watchdog", dest="tray_watchdog_seconds", action="store_const", const=0.0,
                        help="Tắt watchdog F5 (CHỈ để phát triển khi không mở giao diện trẻ)")
    parser.add_argument("--verbose", action="store_true")
    cli = parser.parse_args()
    _configure_logging(
        cli.verbose,
        log_file=os.path.join(default_data_dir(), "agent-session.log") if cli.user_session else None,
    )

    if cli.run:
        _run_forever(cli)
    else:
        print("=" * 72)
        print("🛡️ KHỞI CHẠY HỢP NHẤT OPENGUARD KIDS AGENT (ORCHESTRATOR MODE)")
        print("=" * 72)
        agent = OGKAgentOrchestrator(dns_port=cli.dns_port)
        agent.start(start_dns_socket=True, start_background_heartbeat=False)
        print(f"✔ Biểu tượng Tray UI hiển thị minh bạch (NT1): {agent.tray_ui.is_icon_visible}")
        print(f"✔ Kênh IPC cục bộ (có Token bảo vệ): 127.0.0.1:{agent.ipc_server.port}")
        print(f"✔ Trạng thái hiện hành: {agent.get_live_agent_status()}")
        agent.stop()
        print("✅ Đã kiểm tra khởi động và dừng Agent an toàn.")
