"""
Module: tracker.py
Mục đích: Sử dụng Windows Win32 API để theo dõi tiến trình cửa sổ đang kích hoạt (Foreground Window),
          kiểm tra khóa màn hình và phát hiện trạng thái không hoạt động (User Idle Detection - 5 phút).
Tuân thủ tiêu chuẩn đạo đức & kỹ thuật:
- NT1: Minh bạch, không chạy giấu lén.
- NT2: Tối thiểu dữ liệu (Data Minimization) - Tuyệt đối KHÔNG lưu tiêu đề cửa sổ, không ghi bàn phím (NO keylogger),
       không chụp màn hình (NO screen capture).
- F1: Không tính thời gian khi máy khóa màn hình hoặc không có thao tác quá 5 phút (300 giây).
- F2: Lấy đường dẫn tệp thực thi và mã băm SHA-256 để nhận diện chính xác ứng dụng khi bị đổi tên.
"""

import os
import sys
import time
import ctypes
from typing import Optional, Tuple
import psutil

try:
    from .models import WindowInfo, AppCategory
    from .classifier import AppClassifier
except ImportError:
    from models import WindowInfo, AppCategory
    from classifier import AppClassifier


class LASTINPUTINFO(ctypes.Structure):
    """Cấu trúc dữ liệu Win32 cho hàm GetLastInputInfo."""
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwTime", ctypes.c_uint)
    ]


CHILD_UI_ARGS = ["-m", "tray_ui.Desktop_ui.desktop_ui"]
_AGENT_ROOT = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PYTHON_DIRS = {
    os.path.normcase(d) for d in (
        os.path.dirname(sys.executable), sys.prefix, sys.base_prefix, os.path.join(sys.prefix, "Scripts"),
    )
}


def is_own_window(pid: int) -> bool:
    """
    True cho hộp thoại của agent và cửa sổ trẻ chạy từ mã nguồn. Để trò chơi không giả dạng được, cửa sổ trẻ phải là
    đúng trình thông dịch Python của agent, chạy đúng lệnh, ở đúng thư mục agent (nên nạp đúng mã của agent).
    Bản cài đặt không đi đường này (ogk-goccuacon.exe đã nằm trong danh sách hệ thống).
    """
    if getattr(sys, "frozen", False):
        return False
    if pid == os.getpid():
        return True
    try:
        proc = psutil.Process(pid)
        exe = os.path.normcase(proc.exe())
        return (
            os.path.basename(exe) in ("python.exe", "pythonw.exe")
            and os.path.dirname(exe) in _PYTHON_DIRS
            and proc.cmdline()[1:] == CHILD_UI_ARGS
            and os.path.normcase(proc.cwd()) == _AGENT_ROOT
        )
    except Exception:
        return False


class WindowTracker:
    """Theo dõi tiến trình đang thao tác và đo đếm thời gian thực trên Windows."""

    LOCK_SCREEN_PROCESSES = {"lockapp.exe", "logonui.exe", "scrnsave.scr"}

    def __init__(
        self,
        classifier: Optional[AppClassifier] = None,
        idle_threshold_seconds: float = 300.0,
        store_window_title: bool = False,
    ):
        self.classifier = classifier or AppClassifier()
        # F1 BẮT BUỘC: Không tính thời gian khi không có thao tác quá 5 phút (300 giây)
        self.idle_threshold_seconds = idle_threshold_seconds
        # NT2 BẮT BUỘC: Không lưu tiêu đề cửa sổ vào đối tượng kết quả / bản ghi
        self.store_window_title = store_window_title
        self._is_windows = sys.platform == "win32"

    def get_idle_duration_seconds(self) -> float:
        """
        Tính toán thời gian người dùng không chạm vào bàn phím hoặc chuột.
        Nếu trẻ rời máy quá 5 phút (300s), hệ thống không đếm trừ giờ sử dụng (F1).
        """
        if not self._is_windows:
            return 0.0

        try:
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                # Xử lý tràn số unsigned 32-bit của GetTickCount
                tick_now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
                elapsed_ms = (tick_now - (lii.dwTime & 0xFFFFFFFF)) & 0xFFFFFFFF
                return max(0.0, elapsed_ms / 1000.0)
        except Exception:
            pass
        return 0.0

    def is_user_idle(self) -> bool:
        """Kiểm tra người dùng có đang ở trạng thái nhàn rỗi (quá 5 phút không thao tác) không."""
        return self.get_idle_duration_seconds() >= self.idle_threshold_seconds

    def _get_process_details_from_pid(self, pid: int) -> Tuple[str, str]:
        """Lấy tên file thực thi (.exe) và đường dẫn đầy đủ từ Process ID (PID)."""
        if pid <= 0:
            return ("", "")
        try:
            process = psutil.Process(pid)
            name = process.name() or ""
            try:
                exe_path = process.exe() or ""
            except (psutil.AccessDenied, Exception):
                exe_path = ""
            return (name, exe_path)
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            return ("", "")

    def get_foreground_window_info(self) -> Optional[WindowInfo]:
        """
        Lấy thông tin tiến trình hiện tại mà người dùng đang tương tác.
        Trả về None nếu máy tính đang khóa màn hình (LockApp/LogonUI) hoặc ở màn hình chờ (F1).
        Tuân thủ NT2: Không lưu tiêu đề cửa sổ vào WindowInfo trả về (trừ khi bật cờ debug cục bộ).
        """
        if not self._is_windows:
            return None

        try:
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            if not hwnd:
                # Khi màn hình khóa (Win+L) hoặc UAC secure desktop, GetForegroundWindow trả về 0
                return None

            # 1. Lấy Process ID
            pid = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid_val = pid.value

            if pid_val <= 0:
                return None

            # 2. Lấy tên tiến trình (.exe) và đường dẫn tệp thực thi
            process_name, exe_path = self._get_process_details_from_pid(pid_val)
            if not process_name:
                return None

            # Nếu đang ở màn hình khóa Windows (LockApp.exe / LogonUI.exe) -> coi như máy đang khóa (F1)
            if process_name.lower() in self.LOCK_SCREEN_PROCESSES:
                return None

            # 3. Tính mã băm SHA-256 (có cache) và tên chuẩn để chống đổi tên file .exe (F2)
            sha256_hash = self.classifier.compute_file_sha256(exe_path) if exe_path else ""
            canonical_name = self.classifier.resolve_canonical_name(
                process_name, exe_path=exe_path, sha256_hash=sha256_hash
            )

            # 4. Phân loại ứng dụng (NT2: không lưu tiêu đề cửa sổ)
            category = self.classifier.classify(
                process_name,
                window_title="",
                exe_path=exe_path,
                sha256_hash=sha256_hash,
            )
            # Cửa sổ của chính OpenGuard Kids (bản chạy bằng Python) không bị trừ giờ
            if is_own_window(pid_val):
                category = AppCategory.SYSTEM

            return WindowInfo(
                hwnd=hwnd,
                pid=pid_val,
                process_name=process_name,
                window_title="",  # NT2: Không lưu tiêu đề cửa sổ
                category=category,
                timestamp=time.time(),
                exe_path=exe_path,
                sha256_hash=sha256_hash,
                canonical_name=canonical_name,
            )
        except Exception:
            return None
