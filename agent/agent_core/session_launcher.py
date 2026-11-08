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
from typing import Any, Callable, List, Optional, Tuple

from agent_core.settings import AGENT_DIR, DEFAULT_IPC_PORT, DEFAULT_SERVER_URL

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
        os.path.join(AGENT_DIR, "service.py"),
        "--run", "--enforce", "--user-session", "--strict-acl",
        "--dns-port", "53", "--block-port", "80", "--ipc-port", str(DEFAULT_IPC_PORT),
        "--server", DEFAULT_SERVER_URL,
    ] + list(extra_args or [])
    return subprocess.list2cmdline(args)
