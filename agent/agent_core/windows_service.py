"""
Module: agent_core/windows_service.py
Mục đích: Tích hợp Windows Service (pywin32, Mục 2.2): OGKWindowsServiceBase (lớp dịch vụ; service.py khai báo lớp con OGKWindowsService để pywin32 nạp đúng module) chạy dưới LocalSystem,
cấu hình Service Recovery Options (tự khởi động lại sau 5 giây) và giám sát agent trong phiên của trẻ.
"""

import os
import subprocess
import time
import sys
from typing import List, Optional

from local_cache import enforce_directory_acl_windows
from agent_core.settings import AGENT_DIR, default_data_dir, configure_logging
from agent_core.dns_adapters import set_dns_to_localhost_all, restore_dns_all, cover_new_adapters
from agent_core.session_launcher import (
    SessionProcessLauncher,
    Win32UserSessionApi,
    block_doh_enabled,
    build_child_ui_command,
    build_session_agent_command,
)


def remove_doh_rules_if_enabled(firewall_factory=None) -> bool:
    """Dịch vụ tắt agent bằng TerminateProcess nên agent không kịp gỡ luật NC-10; dịch vụ (SYSTEM) gỡ hộ.

    Chỉ gỡ các luật mang tiền tố OGK-DoH- của agent. Trả True nếu đã gỡ (hoặc không cần gỡ).
    """
    if not block_doh_enabled():
        return True
    try:
        if firewall_factory is None:
            from dns_proxy.doh_firewall import DohFirewall as firewall_factory
        return bool(firewall_factory().remove())
    except Exception:  # noqa: BLE001 - gỡ luật thất bại không được chặn việc dừng dịch vụ
        import logging

        logging.getLogger("ogk.service").exception("Không gỡ được luật tường lửa NC-10")
        return False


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
        res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return res.returncode == 0
    except Exception:
        return False


try:
    import win32event
    import win32service
    import win32serviceutil
    import servicemanager

    class OGKWindowsServiceBase(win32serviceutil.ServiceFramework):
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
            self.ui_launcher: Optional[SessionProcessLauncher] = None
            self._adapters: List[str] = []
            self._adapters_checked = 0.0

        # ---- DNS card mạng: dịch vụ (SYSTEM) lo, agent trong phiên người dùng chỉ lắng nghe cổng 53 ----
        def _dns_up(self) -> None:
            if os.getenv("OGK_MANAGE_DNS", "1") != "0":
                self._adapters = set_dns_to_localhost_all()

        def _dns_refresh(self) -> None:
            """Card mạng có thể hoạt động sau lúc đặt DNS (khởi động máy, bật lại Wi-Fi): kiểm tra lại mỗi 15 giây."""
            if os.getenv("OGK_MANAGE_DNS", "1") == "0" or time.monotonic() - self._adapters_checked < 15.0:
                return
            self._adapters_checked = time.monotonic()
            self._adapters = cover_new_adapters(self._adapters)

        def _dns_down(self) -> None:
            if self._adapters:
                restore_dns_all(self._adapters)
                self._adapters = []
            remove_doh_rules_if_enabled()  # NC-10: agent bị dừng thì mạng phải trở lại bình thường

        def _restart_child_ui(self) -> None:
            if self.ui_launcher:
                self.ui_launcher.request_restart()

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            try:
                if self.ui_launcher:
                    self.ui_launcher.stop()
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
                configure_logging(log_file=os.path.join(data_dir, "agent-service.log"))
                enforce_directory_acl_windows(data_dir, strict=True, public_subdir=os.path.join(data_dir, "public"))
                user_api = Win32UserSessionApi()
                self.launcher = SessionProcessLauncher(
                    build_session_agent_command(),
                    AGENT_DIR,
                    on_up=self._dns_up,
                    on_down=self._dns_down,
                    on_running=self._dns_refresh,
                    user_present=user_api.has_user,
                    on_tray_failure=self._restart_child_ui,
                )
                self.launcher.start()
                # NT1: giao diện + biểu tượng khay của trẻ tự mở khi đăng nhập, chạy bằng tài khoản của trẻ (không phải
                # SYSTEM), và được mở lại nếu bị tắt.
                self.ui_launcher = SessionProcessLauncher(
                    build_child_ui_command(), AGENT_DIR, api=Win32UserSessionApi(), label="giao diện của trẻ"
                )
                self.ui_launcher.start()
            except Exception as exc:
                servicemanager.LogErrorMsg(f"OGK-Agent không khởi động được: {exc!r}")
                self.ReportServiceStatus(win32service.SERVICE_STOPPED)
                return
            win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)

except ImportError:
    OGKWindowsServiceBase = None
