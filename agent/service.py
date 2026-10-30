"""
Module: agent/service.py
Mục đích: Hợp nhất toàn bộ kiến trúc OGK-Agent trên Windows (Mục 2.1, 2.2, 2.3, F1-F5, NT1-NT6):
  1. OGKAgentOrchestrator : Điều phối viên trung tâm kết nối DNSProxyServer + BlockServer +
                            ScreenTimeManager + LocalAgentCache + AgentSyncClient + LocalIPCServer + TrayUIManager.
  2. OGKWindowsService    : Lớp dịch vụ Windows chuẩn (pywin32 / win32serviceutil) chạy dưới quyền LocalSystem
                            kèm cấu hình tự khởi động lại qua Service Recovery Options của SCM (Mục 2.2).
  3. Chống lạm dụng (F5)  : Tuyệt đối không có chế độ ẩn. Nếu Tray UI không thể hiển thị biểu tượng,
                            toàn bộ Agent lập tức tự dừng và khôi phục cài đặt mạng an toàn.
"""

import os
import subprocess
import sys
import threading
import time
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dns_proxy"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "process_monitor"))

from dns_proxy.dns_server import DNSProxyServer
from dns_proxy.rules import PolicyRuleEngine, extract_registered_domain
from process_monitor.classifier import AppClassifier
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import ScreenTimePolicy
from process_monitor.tracker import WindowTracker
from local_cache import LocalAgentCache, enforce_directory_acl_windows
from sync_client import AgentSyncClient
from tray_ui import AntiAbuseVisibilityError, LocalIPCClient, LocalIPCServer, TrayUIManager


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
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return res.returncode == 0
    except Exception:
        return False


class OGKAgentOrchestrator:
    """
    Bộ điều phối trung tâm của OGK-Agent kết nối toàn bộ 5 phân hệ:
    - Kho đệm SQLite ngoại tuyến (`LocalAgentCache`)
    - Bộ lọc DNS cục bộ (`DNSProxyServer` & `PolicyRuleEngine`)
    - Bộ đếm thời gian & Kiểm soát tiến trình SHA-256 (`ScreenTimeManager`, `WindowTracker`, `AppClassifier`)
    - Trình đồng bộ máy chủ & WebSocket lệnh khẩn (`AgentSyncClient`)
    - Giao diện Khay hệ thống & Kênh IPC cục bộ (`TrayUIManager`, `LocalIPCServer`)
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
        offline_expiry_days: int = 7,
        expiry_mode: str = "SAFE_EDUCATIONAL",
    ):
        # 1. Khởi tạo kho dữ liệu cục bộ SQLite (WAL mode) & đặt ACL thư mục cấu hình (Mục 2.2 & F5)
        self.cache = LocalAgentCache(
            db_path=db_path,
            offline_expiry_days=offline_expiry_days,
            expiry_mode=expiry_mode,
        )
        data_dir = os.path.dirname(os.path.abspath(self.cache.db_path))
        enforce_directory_acl_windows(data_dir)

        # 2. Khởi tạo bộ phân loại SHA-256, theo dõi cửa sổ (Idle 5 phút) và quản lý thời gian (F1, F2)
        self.classifier = AppClassifier()
        self.tracker = WindowTracker(classifier=self.classifier, idle_threshold_seconds=300.0)
        self.policy_model = ScreenTimePolicy()

        # 3. Khởi tạo khay hệ thống & kênh IPC cục bộ (Mục 2.2, NT1, F5)
        self.ipc_server = LocalIPCServer(
            host="127.0.0.1",
            port=ipc_port,
            get_status_cb=self.get_live_agent_status,
            get_my_day_cb=self.get_child_transparency_report,
            submit_request_cb=self._handle_ipc_child_request,
        )
        self.tray_ui = TrayUIManager(
            hidden_mode=hidden_mode,
            can_display_icon=can_display_tray_icon,
            on_self_stop_callback=lambda reason: self.stop(),
        )

        # 4. Khởi tạo ScreenTimeManager gắn callback cảnh báo NT1 & giải thích chặn NT4
        self.screen_time_manager = ScreenTimeManager(
            policy=self.policy_model,
            tracker=self.tracker,
            on_warning=self._on_screen_time_warning,
            on_action=self._on_screen_time_action,
        )

        # 5. Khởi tạo DNS Proxy Server gắn callback ghi nhận sự kiện chuẩn 7 trường F3
        self.dns_server = DNSProxyServer(
            listen_host="127.0.0.1",
            listen_port=dns_port,
            on_dns_event=self._on_dns_packet_event,
        )

        # 6. Khởi tạo AgentSyncClient kết nối OGK-Server
        self.sync_client = AgentSyncClient(
            server_url=server_url,
            cache=self.cache,
            rule_engine=self.dns_server.rule_engine,
            screen_time_manager=self.screen_time_manager,
            pinned_cert_sha256=pinned_cert_sha256,
            custom_transport=custom_transport,
            on_urgent_command=self._on_urgent_remote_command,
        )

        self.is_running = False

    # --------------------------------------------------------------------------
    # CALLBACKS NỘI BỘ KẾT NỐI CÁC PHÂN HỆ (NT1, NT2, NT4, F3)
    # --------------------------------------------------------------------------
    def _on_screen_time_warning(self, remaining_minutes: int, warning_type: str) -> None:
        self.tray_ui.notify_quota_warning(remaining_minutes, warning_type)
        self.cache.enqueue_f3_event(
            event_type="quota_warning",
            subject=f"{warning_type.lower()}_{remaining_minutes}m",
            duration_sec=remaining_minutes * 60,
            policy_id=self.dns_server.rule_engine.policy_id,
        )

    def _on_screen_time_action(self, action: str, process_name: str, reason: str) -> None:
        if action == "BLOCKED_APP":
            self.tray_ui.notify_explainable_block(
                target_subject=process_name,
                reason=reason,
                rule_owner=f"Phụ huynh ({self.dns_server.rule_engine.policy_id})",
            )
            self.cache.enqueue_f3_event(
                event_type="blocked_app",
                subject=process_name,
                duration_sec=0,
                policy_id=self.dns_server.rule_engine.policy_id,
            )
        elif action == "ENFORCE":
            self.tray_ui.notify_explainable_block(
                target_subject=process_name,
                reason=f"Hết hạn mức hoặc đến giờ nghỉ ngơi ({reason})",
                rule_owner="Phụ huynh",
            )

    def _on_dns_packet_event(self, qname: str, action: str, reason: str) -> None:
        sld = extract_registered_domain(qname)
        evt_type = "blocked_domain" if action == "BLOCKED" else "domain_query"
        self.cache.enqueue_f3_event(
            event_type=evt_type,
            subject=sld,
            duration_sec=0,
            policy_id=self.dns_server.rule_engine.policy_id,
        )
        if action == "BLOCKED":
            self.tray_ui.notify_explainable_block(
                target_subject=sld,
                reason=reason,
                rule_owner=f"Phụ huynh ({self.dns_server.rule_engine.policy_id})",
            )

    def _on_urgent_remote_command(self, cmd_type: str, payload: Dict[str, Any]) -> None:
        if cmd_type == "LOCK_NOW":
            reason = str(payload.get("reason", "Phụ huynh yêu cầu tạm khóa máy."))
            self.tray_ui.notify(
                title="🔒 Thông báo tạm khóa máy từ Bố/Mẹ",
                message=f"Lý do: {reason}",
                category="URGENT_LOCK_NT4",
            )
        elif cmd_type == "ADD_TIME":
            minutes = int(payload.get("minutes", 15))
            self.tray_ui.notify(
                title=f"🎉 Bố/Mẹ vừa cộng thêm +{minutes} phút!",
                message="Yêu cầu của con đã được duyệt. Chúc con học tập và giải trí vui vẻ!",
                category="OVERRIDE_GRANTED_NT3",
            )

    def _handle_ipc_child_request(self, request_type: str, subject: str, reason: str) -> Dict[str, Any]:
        return self.sync_client.submit_child_unlock_request(
            request_type=request_type,
            subject=subject,
            reason=reason,
        )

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
            "policy_id": self.dns_server.rule_engine.policy_id,
            "policy_version": self.dns_server.rule_engine.policy_version,
            "grace_period_seconds": int(self.screen_time_manager.grace_period_remaining_seconds),
        }

    def get_child_transparency_report(self) -> Dict[str, Any]:
        """
        Trả về dữ liệu cho màn hình 'Hôm nay em đã dùng gì' và 'Nhật ký thay đổi luật của phụ huynh' (NT5 & F3).
        """
        summary = self.cache.get_local_child_summary()
        summary["status"] = self.get_live_agent_status()
        return summary

    # --------------------------------------------------------------------------
    # VÒNG ĐỜI KHỞI ĐỘNG & DỪNG AGENT (CHỐNG LẠM DỤNG F5)
    # --------------------------------------------------------------------------
    def start(self, start_dns_socket: bool = True, start_background_heartbeat: bool = True) -> None:
        """
        Khởi động toàn bộ OGK-Agent:
        1. Kiểm tra điều kiện Chống lạm dụng (Mục F5): Nếu không hiển thị được biểu tượng khay hệ thống,
           Agent bắt buộc phải tự dừng ngay lập tức!
        2. Khởi chạy máy chủ IPC cục bộ (có xác thực `X-Local-IPC-Token`).
        3. Khởi chạy DNS Proxy Server & vòng lặp đồng bộ Heartbeat.
        """
        # Bước 1: Kiểm tra bắt buộc hiển thị Tray Icon (F5 Anti-Stealth)
        self.tray_ui.enforce_anti_stealth_and_start()

        # Bước 2: Mở kênh IPC cục bộ giữa Service và Tray UI (Mục 2.2)
        ipc_port = self.ipc_server.start()
        self.tray_ui.ipc_client = LocalIPCClient(port=ipc_port, ipc_token=self.ipc_server.ipc_token)

        # Bước 3: Bật DNS Proxy (nếu được yêu cầu)
        if start_dns_socket:
            self.dns_server.start()

        # Bước 4: Bật luồng đồng bộ định kỳ 60s
        if start_background_heartbeat:
            self.sync_client.start_background_sync()

        self.is_running = True

    def stop(self) -> None:
        """Dừng toàn bộ các dịch vụ của OGK-Agent một cách an toàn."""
        self.is_running = False
        try:
            self.sync_client.stop_background_sync()
        except Exception:
            pass
        try:
            if self.dns_server.is_running:
                self.dns_server.stop()
        except Exception:
            pass
        try:
            if self.ipc_server.is_running:
                self.ipc_server.stop()
        except Exception:
            pass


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
            self.orchestrator: Optional[OGKAgentOrchestrator] = None

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            if self.orchestrator:
                self.orchestrator.stop()
            win32event.SetEvent(self.hWaitStop)

        def SvcDoRun(self):
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, ""),
            )
            configure_scm_recovery_options(self._svc_name_)
            self.orchestrator = OGKAgentOrchestrator(dns_port=53)
            self.orchestrator.start(start_dns_socket=True, start_background_heartbeat=True)
            win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)

except ImportError:
    OGKWindowsService = None


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    print("=" * 72)
    print("🛡️ KHỞI CHẠY HỢP NHẤT OPENGUARD KIDS AGENT (ORCHESTRATOR MODE)")
    print("=" * 72)
    agent = OGKAgentOrchestrator(dns_port=10053)
    agent.start(start_dns_socket=True, start_background_heartbeat=False)
    print(f"✔ Biểu tượng Tray UI hiển thị minh bạch (NT1): {agent.tray_ui.is_icon_visible}")
    print(f"✔ Kênh IPC cục bộ (có Token bảo vệ): 127.0.0.1:{agent.ipc_server.port}")
    print(f"✔ Trạng thái hiện hành: {agent.get_live_agent_status()}")
    agent.stop()
    print("✅ Đã kiểm tra khởi động và dừng Agent an toàn.")
