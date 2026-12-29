"""
Module: agent_core/session_launcher.py
Mục đích: Chạy agent TRONG PHIÊN ĐĂNG NHẬP CỦA TRẺ bằng token SYSTEM nhân bản (AG-22):
Win32SessionApi (lời gọi Win32), SessionProcessLauncher (vòng giám sát), dựng dòng lệnh khởi chạy.
"""

import logging
import os
import subprocess
import sys
import threading
import time
from typing import Any, Callable, List, Optional, Tuple

from agent_core.settings import AGENT_DIR, DEFAULT_IPC_PORT, DEFAULT_SERVER_URL, EXIT_TRAY_UNAVAILABLE

logger = logging.getLogger("ogk.agent")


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

    def exit_code(self, handle: Any) -> int:
        import win32process

        return win32process.GetExitCodeProcess(handle)

    def terminate(self, handle: Any) -> None:
        import win32api
        import win32process

        try:
            win32process.TerminateProcess(handle, 0)
        finally:
            win32api.CloseHandle(handle)


class Win32UserSessionApi(Win32SessionApi):
    """
    Chạy một tiến trình trong phiên đang hoạt động bằng token CỦA CHÍNH NGƯỜI ĐANG ĐĂNG NHẬP (WTSQueryUserToken).
    Dùng cho giao diện của trẻ (NT1): giao diện không được mang quyền SYSTEM. WTSQueryUserToken chỉ gọi được từ
    tiến trình SYSTEM (dịch vụ), và ném lỗi khi chưa có ai đăng nhập (đang ở màn hình đăng nhập).
    """

    def has_user(self) -> bool:
        """True khi có người đã đăng nhập ở phiên đang hoạt động (không phải màn hình đăng nhập)."""
        try:
            import win32ts

            self._enable_privileges()
            win32ts.WTSQueryUserToken(win32ts.WTSGetActiveConsoleSessionId()).Close()
            return True
        except Exception:
            return False

    def launch_in_session(self, session_id: int, command_line: str, cwd: str) -> Tuple[Any, int]:
        import win32con
        import win32process
        import win32profile
        import win32security
        import win32ts

        self._enable_privileges()
        user_token = win32ts.WTSQueryUserToken(session_id)
        primary = win32security.DuplicateTokenEx(
            user_token, win32security.SecurityImpersonation, win32con.MAXIMUM_ALLOWED, win32security.TokenPrimary, None
        )
        startup = win32process.STARTUPINFO()
        startup.lpDesktop = "winsta0\\default"
        env = win32profile.CreateEnvironmentBlock(primary, False)
        flags = win32con.CREATE_UNICODE_ENVIRONMENT | win32con.NORMAL_PRIORITY_CLASS
        h_process, h_thread, pid, _tid = win32process.CreateProcessAsUser(
            primary, None, command_line, None, None, False, flags, env, cwd, startup
        )
        h_thread.Close()
        return h_process, pid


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
        label: str = "agent",
        user_present: Optional[Callable[[], bool]] = None,
        on_tray_failure: Optional[Callable[[], None]] = None,
        max_tray_failures: int = 3,
        tray_cooldown_seconds: float = 1800.0,
        healthy_seconds: float = 600.0,
        clock: Callable[[], float] = time.monotonic,
        on_running: Optional[Callable[[], None]] = None,
    ):
        # F5: agent tự dừng vì không hiện được biểu tượng thì chỉ được thử lại vài lần, sau đó để dừng một thời gian
        self.user_present = user_present
        self.on_tray_failure = on_tray_failure
        self.max_tray_failures = max_tray_failures
        self.tray_cooldown_seconds = tray_cooldown_seconds
        self.healthy_seconds = healthy_seconds
        self._clock = clock
        self._tray_failures = 0
        self._suspended_until: Optional[float] = None
        self._user_was_present = False
        self._last_session: Optional[int] = None
        self._started_at = 0.0
        self._restart_requested = threading.Event()
        self.command_line = command_line
        self.working_dir = working_dir
        self.api = api or Win32SessionApi()
        self.poll_interval = poll_interval
        self.on_up = on_up
        self.on_down = on_down
        self.on_running = on_running
        self.label = label
        self._last_error: Optional[str] = None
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
                logger.exception("Không dừng được tiến trình %s cũ", self.label)
            self._handle = None
            self._session_id = None

    def request_restart(self) -> None:
        """Yêu cầu khởi chạy lại ở bước kiểm tra kế tiếp (an toàn khi gọi từ luồng khác)."""
        self._restart_requested.set()

    def _has_user(self) -> bool:
        if self.user_present is None:
            return True
        try:
            return bool(self.user_present())
        except Exception:
            logger.exception("Không kiểm tra được người đăng nhập")
            return False

    def _reset_tray_failures(self) -> None:
        self._tray_failures = 0
        self._suspended_until = None

    def _note_exit(self, user_present: bool) -> None:
        """Tiến trình vừa thoát: nếu là agent tự dừng vì thiếu biểu tượng thì đếm lần thất bại."""
        read_code = getattr(self.api, "exit_code", None)
        if read_code is None:
            return
        try:
            code = read_code(self._handle)
        except Exception:
            logger.exception("Không đọc được mã thoát của %s", self.label)
            return
        # Ở màn hình đăng nhập chưa thể có giao diện / biểu tượng nên không tính là thất bại
        if code != EXIT_TRAY_UNAVAILABLE or not user_present:
            return
        if self._clock() - self._started_at >= self.healthy_seconds:
            self._tray_failures = 0  # đã chạy ổn định lâu: đây là sự cố mới
        self._tray_failures += 1
        if self.on_tray_failure:
            try:
                self.on_tray_failure()  # mở lại giao diện của trẻ trước khi thử lại
            except Exception:
                logger.exception("Không yêu cầu mở lại được giao diện của trẻ")
        if self._tray_failures >= self.max_tray_failures:
            self._suspended_until = self._clock() + self.tray_cooldown_seconds
            logger.error(
                "F5: %d lần liên tiếp không hiển thị được biểu tượng. Để agent dừng %.0f phút rồi mới thử lại.",
                self._tray_failures, self.tray_cooldown_seconds / 60.0,
            )

    def ensure_running(self) -> str:
        """Một bước kiểm tra. Trả về: 'running' | 'started' | 'no_session' | 'suspended' | 'error'."""
        try:
            session_id = self.api.active_session_id()
        except Exception:
            logger.exception("Không đọc được phiên đăng nhập đang hoạt động")
            return "error"
        if session_id in (None, NO_ACTIVE_SESSION):
            self._terminate_child()
            self._set_up(False)
            return "no_session"
        user_present = self._has_user()
        if (user_present and not self._user_was_present) or session_id != self._last_session:
            self._reset_tray_failures()  # vừa đăng nhập / đổi phiên: thử lại từ đầu, bộ lọc chạy ngay
        self._user_was_present = user_present
        self._last_session = session_id
        if self._restart_requested.is_set():
            self._restart_requested.clear()
            self._terminate_child()
        alive = self._handle is not None and self.api.is_alive(self._handle)
        if alive and self._session_id == session_id:
            if self.on_running:
                try:
                    self.on_running()
                except Exception:
                    logger.exception("Việc định kỳ khi %s đang chạy thất bại", self.label)
            return "running"
        if self._handle is not None and not alive and self._session_id == session_id:
            self._note_exit(user_present)
        self._terminate_child()  # tiến trình đã thoát, hoặc đang ở phiên cũ
        if self._suspended_until is not None:
            if self._clock() < self._suspended_until:
                self._set_up(False)  # trả DNS card mạng về như cũ trong lúc agent dừng
                return "suspended"
            self._reset_tray_failures()
        try:
            handle, pid = self.api.launch_in_session(session_id, self.command_line, self.working_dir)
        except Exception as exc:
            # Lỗi lặp lại mỗi chu kỳ (vd. chưa ai đăng nhập) chỉ ghi nhật ký một lần để không làm đầy tệp log
            if repr(exc) != self._last_error:
                self._last_error = repr(exc)
                logger.exception("Không chạy được %s trong phiên %s", self.label, session_id)
            self._set_up(False)
            return "error"
        self._last_error = None
        self._handle, self._session_id = handle, session_id
        self._started_at = self._clock()
        self.launch_count += 1
        logger.info("Đã chạy %s trong phiên %s (pid %s)", self.label, session_id, pid)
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


def build_child_ui_command() -> str:
    """Dòng lệnh mở giao diện + biểu tượng khay của trẻ (chạy với thư mục làm việc là agent/ để nạp được gói tray_ui)."""
    if getattr(sys, "frozen", False):  # bản cài đặt: <app>\\agent\\OGK-Agent.exe và <app>\\ui\\OGK-GocCuaCon.exe
        app_dir = os.path.dirname(os.path.dirname(sys.executable))
        return subprocess.list2cmdline([os.path.join(app_dir, "ui", "OGK-GocCuaCon.exe")])
    return subprocess.list2cmdline([find_pythonw(), "-m", "tray_ui.Desktop_ui.desktop_ui"])


def block_doh_enabled() -> bool:
    """NC-10 khi chạy dạng dịch vụ: bật bằng `install_service.ps1 -BlockDoh` (đặt OGK_BLOCK_DOH=1)."""
    return os.getenv("OGK_BLOCK_DOH", "0").strip() == "1"


def build_session_agent_command(extra_args: Optional[List[str]] = None) -> str:
    # Bản cài đặt: chính OGK-Agent.exe chạy agent, máy không cần Python
    program = [sys.executable] if getattr(sys, "frozen", False) else [find_pythonw(), os.path.join(AGENT_DIR, "service.py")]
    args = program + [
        "--run", "--enforce", "--user-session", "--strict-acl",
        "--dns-port", "53", "--block-port", "80", "--ipc-port", str(DEFAULT_IPC_PORT),
        "--server", DEFAULT_SERVER_URL,
    ]
    if block_doh_enabled():
        args.append("--block-doh")
    return subprocess.list2cmdline(args + list(extra_args or []))
