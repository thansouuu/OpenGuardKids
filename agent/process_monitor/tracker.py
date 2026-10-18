"""
Module: tracker.py
Mục đích: Sử dụng Windows Win32 API để theo dõi cửa sổ đang kích hoạt (Foreground Window)
và phát hiện trạng thái không hoạt động (User Idle Detection).
Tuân thủ tiêu chuẩn đạo đức:
- NT1: Minh bạch, không chạy giấu lén.
- NT2: Thu nhỏ dữ liệu (Data Minimization) - Không ghi bàn phím (NO keylogger), không chụp màn hình (NO screen capture).
"""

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


class WindowTracker:
    """Theo dõi cửa sổ đang thao tác và đo đếm thời gian thực trên Windows."""

    def __init__(self, classifier: Optional[AppClassifier] = None, idle_threshold_seconds: float = 120.0):
        self.classifier = classifier or AppClassifier()
        self.idle_threshold_seconds = idle_threshold_seconds  # Mặc định 2 phút không động chuột/phím -> Coi là Idle
        self._is_windows = sys.platform == "win32"

    def get_idle_duration_seconds(self) -> float:
        """
        Tính toán thời gian người dùng không chạm vào bàn phím hoặc chuột.
        Nếu trẻ rời máy đi uống nước/làm bài tập giấy, ta không đếm trừ giờ giải trí.
        """
        if not self._is_windows:
            return 0.0

        try:
            lii = LASTINPUTINFO()
            lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
            if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
                millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
                return max(0.0, millis / 1000.0)
        except Exception:
            pass
        return 0.0

    def is_user_idle(self) -> bool:
        """Kiểm tra người dùng có đang ở trạng thái nhàn rỗi (vắng mặt) không."""
        return self.get_idle_duration_seconds() >= self.idle_threshold_seconds

    def _get_process_name_from_pid(self, pid: int) -> str:
        """Lấy tên file thực thi (.exe) từ Process ID (PID)."""
        if pid <= 0:
            return ""
        try:
            process = psutil.Process(pid)
            return process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            return ""

    def _sanitize_title(self, raw_title: str) -> str:
        """
        Làm sạch tiêu đề cửa sổ theo nguyên tắc NT2 (Data Minimization):
        - Cắt ngắn tối đa 80 ký tự.
        - Loại bỏ các ký tự xuống dòng hoặc khoảng trắng thừa.
        """
        if not raw_title:
            return ""
        cleaned = " ".join(raw_title.strip().split())
        if len(cleaned) > 80:
            cleaned = cleaned[:77] + "..."
        return cleaned

    def get_foreground_window_info(self) -> Optional[WindowInfo]:
        """
        Lấy thông tin cửa sổ hiện tại mà người dùng đang tương tác.
        Trả về None nếu máy tính đang khóa màn hình hoặc ở màn hình chờ (Screensaver).
        """
        if not self._is_windows:
            return None

        try:
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            if not hwnd:
                return None

            # 1. Lấy Tiêu đề cửa sổ
            length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            title = ""
            if length > 0:
                buffer = ctypes.create_unicode_buffer(length + 1)
                ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = buffer.value

            # 2. Lấy Process ID
            pid = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid_val = pid.value

            if pid_val <= 0:
                return None

            # 3. Lấy tên tiến trình (.exe)
            process_name = self._get_process_name_from_pid(pid_val)
            if not process_name:
                return None

            # 4. Phân loại ứng dụng
            sanitized_title = self._sanitize_title(title)
            category = self.classifier.classify(process_name, sanitized_title)

            return WindowInfo(
                hwnd=hwnd,
                pid=pid_val,
                process_name=process_name,
                window_title=sanitized_title,
                category=category,
                timestamp=time.time()
            )
        except Exception:
            return None
