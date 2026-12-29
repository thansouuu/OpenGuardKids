"""
Module: agent_core/orchestrator.py
Mục đích: OGKAgentOrchestrator, bộ điều phối trung tâm của OGK-Agent: khởi tạo và nối các phân hệ
(DNS, tiến trình, kho đệm, đồng bộ, IPC, khay), vòng tick nền, khởi động / dừng.
Các nhóm phương thức khác nằm ở events.py, ipc_handlers.py, status.py (mixin).
"""

import logging
import os
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional

from dns_proxy.dns_server import DNSProxyServer
from dns_proxy.doh_firewall import DohFirewall, is_admin as _is_admin
from features import BypassDetector, FocusSession, ReminderManager, dns_changed_away
from process_monitor import localclock
from process_monitor.classifier import AppClassifier
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import ScreenTimePolicy
from process_monitor.tracker import WindowTracker
from local_cache import AsyncEventWriter, LocalAgentCache, enforce_directory_acl_windows
from sync_client import AgentSyncClient
from tray_ui import LocalIPCClient, LocalIPCServer, TrayUIManager
from agent_core.settings import AGENT_DIR
from agent_core.dns_adapters import set_dns_to_localhost_all, restore_dns_all
from agent_core.events import AgentEventsMixin
from agent_core.ipc_handlers import AgentIpcMixin
from agent_core.status import AgentStatusMixin

logger = logging.getLogger("ogk.agent")

LEARNED_HASHES_KV_KEY = "learned_block_hashes"
PINNED_TZ_KV_KEY = "pinned_utc_offset_minutes"
TZ_CHECK_INTERVAL_SECONDS = 30.0


class OGKAgentOrchestrator(AgentEventsMixin, AgentIpcMixin, AgentStatusMixin):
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
        start_block_https: bool = False,
        block_https_port: int = 443,
        show_block_popups: bool = False,
        manage_dns_adapters: bool = False,
        publish_ipc_endpoint: bool = False,
        require_tray_report_seconds: Optional[float] = None,
        strict_acl: bool = False,
        usage_save_interval: float = 30.0,
        offline_check_interval: float = 60.0,
        block_doh: bool = False,
        block_plain_dns: bool = False,
        doh_firewall: Optional[DohFirewall] = None,
        detect_bypass: bool = False,
        bypass_detector: Optional[BypassDetector] = None,
    ):
        self.enforce = enforce
        self.tick_interval = tick_interval
        self.block_doh = block_doh
        # G1 #4: kèm chặn DNS ngoài qua cổng 53 (chỉ khi DNS của máy đã trỏ về agent, xem service.py)
        self.block_plain_dns = block_plain_dns
        self._doh_injected = doh_firewall is not None
        self.doh_firewall = doh_firewall or DohFirewall()
        self._doh_active = False
        self.bypass_detector = bypass_detector or (BypassDetector(check_dns=self._dns_was_changed) if detect_bypass else None)
        self.start_block_server = start_block_server
        self.block_server_port = block_server_port
        self.start_block_https = start_block_https
        self.block_https_port = block_https_port
        self.manage_dns_adapters = manage_dns_adapters
        self.publish_ipc_endpoint = publish_ipc_endpoint
        self.require_tray_report_seconds = require_tray_report_seconds
        self.usage_save_interval = usage_save_interval
        self.offline_check_interval = offline_check_interval
        self.static_dir = static_dir or os.path.join(AGENT_DIR, "tray_ui", "web")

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
        # G1 #6: giờ địa phương tính theo múi giờ ĐÃ GHIM, trẻ đổi múi giờ Windows không thoát được giới nghiêm / hạn mức
        self._load_or_pin_timezone()

        # Bộ ghi sự kiện nền: đường DNS nóng chỉ thêm vào hàng đợi RAM, việc ghi SQLite làm theo lô ở luồng riêng (AG-09)
        self.event_writer = AsyncEventWriter(self.cache, identity_provider=self._identity)

        # 2. Bộ phân loại SHA-256, theo dõi cửa sổ (Idle 5 phút) và quản lý thời gian (F1, F2)
        self.classifier = AppClassifier()
        # D1: mã băm tự ghi nhớ khi luật chỉ có tên khớp; lưu lại để khởi động lại vẫn chặn được tệp đã đổi tên
        try:
            self.classifier.load_learned_hashes(self.cache.kv_get(LEARNED_HASHES_KV_KEY))
        except Exception:  # noqa: BLE001
            logger.exception("Không nạp được mã băm ứng dụng đã ghi nhớ")
        self.classifier.on_hash_learned = lambda mapping: self.cache.kv_set(LEARNED_HASHES_KV_KEY, mapping)
        self.tracker = tracker or WindowTracker(classifier=self.classifier, idle_threshold_seconds=300.0)
        self.policy_model = ScreenTimePolicy()

        # Dữ liệu minh bạch cho trẻ (chỉ ở RAM, chỉ tên miền cấp hai / tên .exe - NT2)
        self.recent_blocks: Deque[Dict[str, Any]] = deque(maxlen=100)
        self._last_block_notice: Dict[str, float] = {}
        self.exit_reason: Optional[str] = None  # "tray_unavailable" khi agent tự dừng theo F5
        self.tray_reported_visible: Optional[bool] = None
        self._tray_reported_ts: Optional[float] = None
        self._watchdog_checked_ts: Optional[float] = None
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
            get_messages_cb=self.ipc_get_messages,
            ack_message_cb=self.ipc_ack_message,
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
            enable_ui_popup=show_block_popups,  # hộp thoại giải thích khi chặn ứng dụng (NT4), chỉ bật khi chạy thật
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
            on_paired=self._on_new_pairing,
            enable_websocket=enable_websocket,
            pre_flush_hook=self.event_writer.flush,
            on_heartbeat_ok=self._on_heartbeat_ok,
        )

        self.sync_client.enforcing = enforce  # báo cho phụ huynh biết agent có khóa/chặn thật hay chỉ chế độ thử
        self.sync_client.on_revoked = self._on_device_revoked
        self.sync_client.on_new_messages = self._on_parent_messages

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
        self._block_https_httpd = None
        self._block_https_thread: Optional[threading.Thread] = None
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
    # MÚI GIỜ ĐÃ GHIM (G1 #6)
    # --------------------------------------------------------------------------
    def _load_or_pin_timezone(self) -> None:
        """Dùng múi giờ đã ghim; máy chưa ghim (bản cài cũ / lần chạy đầu) thì ghim múi giờ hiện tại của Windows."""
        try:
            saved = localclock.valid_offset(self.cache.kv_get(PINNED_TZ_KV_KEY))
        except Exception:  # noqa: BLE001
            logger.exception("Không đọc được múi giờ đã ghim")
            saved = None
        if saved is None:
            self._pin_current_timezone()
        else:
            localclock.set_pinned_offset_minutes(saved)

    def _pin_current_timezone(self) -> None:
        offset = localclock.system_offset_minutes()
        localclock.set_pinned_offset_minutes(offset)
        try:
            self.cache.kv_set(PINNED_TZ_KV_KEY, offset)
        except Exception:  # noqa: BLE001
            logger.exception("Không lưu được múi giờ đã ghim")
        logger.info("Ghim múi giờ %s", localclock.format_offset(offset))

    def _on_new_pairing(self, device_id: str, child_id: int) -> None:
        """Ghép đôi (có phụ huynh) là lúc ghim lại múi giờ: gia đình chuyển múi giờ thì ghép đôi lại."""
        self._pin_current_timezone()
        manager = getattr(self, "screen_time_manager", None)
        if manager is not None:
            manager._reported_tz_offset = None
        self._on_paired(device_id, child_id)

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
        last_tz_check: Optional[float] = None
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
                self._check_bypass()
                if last_tz_check is None or now - last_tz_check >= TZ_CHECK_INTERVAL_SECONDS:
                    last_tz_check = now
                    self.screen_time_manager.check_timezone_change()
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
        """
        Trang giải thích chặn web (NT4). DNS đưa tên miền bị chặn về 127.0.0.1 nên trình duyệt vào cổng 80 (http) hoặc 443
        (https); nếu không có gì lắng nghe, trẻ chỉ thấy "không thể kết nối" mà không có lời giải thích.
        """
        if not self.start_block_server:
            return
        from dns_proxy.block_server import create_block_server, ensure_block_certificate

        def _spawn(port: int, label: str, **tls: Any):
            try:
                httpd = create_block_server(
                    port=port,
                    on_unblock_callback=self._on_block_page_unblock,
                    rule_engine=self.dns_server.rule_engine,
                    **tls,
                )
            except OSError as exc:
                logger.warning(
                    "Không mở được trang giải thích chặn %s ở cổng %s (cổng đang bận hoặc cần quyền Administrator): %s",
                    label, port, exc,
                )
                return None, None
            thread = threading.Thread(target=httpd.serve_forever, name=f"ogk-block-{label.lower()}", daemon=True)
            thread.start()
            return httpd, thread

        self._block_httpd, self._block_thread = _spawn(self.block_server_port, "HTTP")
        if self.start_block_https:
            try:
                cert, key = ensure_block_certificate(os.path.join(self.data_dir, "block_page"))
            except Exception:
                logger.exception("Không tạo được chứng chỉ cho trang giải thích HTTPS")
                return
            self._block_https_httpd, self._block_https_thread = _spawn(
                self.block_https_port, "HTTPS", certfile=cert, keyfile=key
            )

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
        self.doh_firewall.block_plain_dns = self.block_plain_dns
        self.doh_firewall.upstream_ips = [self.dns_server.upstream_dns]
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
            for attr in ("_block_httpd", "_block_https_httpd"):
                server = getattr(self, attr)
                if server is not None:
                    server.shutdown()
                    server.server_close()
                    setattr(self, attr, None)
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
