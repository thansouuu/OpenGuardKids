"""
Module: models.py
Mục đích: Định nghĩa các kiểu dữ liệu, Enum và cấu trúc cấu hình cho module Quản lý Tiến trình & Thời gian.
Tuân thủ tiêu chuẩn đạo đức:
- NT1: Minh bạch các ngưỡng cảnh báo (Warning thresholds).
- NT2: Thu nhỏ dữ liệu (Data Minimization: Chỉ lưu process_name, tiêu đề rút gọn, thời lượng).
- NT3: Quyền lên tiếng của trẻ (ChildExtensionRequest).
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional
import time


class AppCategory(str, Enum):
    """Phân loại nhóm ứng dụng."""
    STUDY = "STUDY"                     # Ứng dụng học tập, tra cứu, lập trình
    ENTERTAINMENT = "ENTERTAINMENT"     # Game, phim ảnh, mạng xã hội, giải trí
    SYSTEM = "SYSTEM"                   # Tiến trình nền hệ điều hành (Explorer, Taskmgr...)
    UNCLASSIFIED = "UNCLASSIFIED"       # Ứng dụng trung lập hoặc chưa được gán nhãn


@dataclass
class WindowInfo:
    """Thông tin về cửa sổ ứng dụng đang kích hoạt (Foreground Window)."""
    hwnd: int
    pid: int
    process_name: str
    window_title: str
    category: AppCategory = AppCategory.UNCLASSIFIED
    timestamp: float = field(default_factory=time.time)

    def is_valid(self) -> bool:
        """Kiểm tra cửa sổ có hợp lệ và thuộc tiến trình người dùng không."""
        return self.pid > 0 and bool(self.process_name) and self.process_name != "System Idle Process"


@dataclass
class ScreenTimePolicy:
    """Chính sách giới hạn thời gian và giờ giới nghiêm của phụ huynh."""
    daily_entertainment_limit_minutes: int = 60    # Ngân sách giải trí mỗi ngày (phút)
    curfew_enabled: bool = True                    # Bật/tắt giờ giới nghiêm
    curfew_start_hour: int = 22                    # Bắt đầu giới nghiêm (22:00)
    curfew_start_minute: int = 0
    curfew_end_hour: int = 6                       # Kết thúc giới nghiêm (06:00 sáng hôm sau)
    curfew_end_minute: int = 0
    # NT1: Các mốc thông báo trước khi hết giờ hoặc tới giờ giới nghiêm (phút)
    warning_thresholds: List[int] = field(default_factory=lambda: [10, 5, 1])


@dataclass
class AppUsageRecord:
    """Bản ghi thống kê thời gian dùng từng ứng dụng (NT2: Chỉ lưu metadata)."""
    date: str                                      # Định dạng YYYY-MM-DD
    process_name: str
    category: AppCategory
    duration_seconds: float = 0.0


@dataclass
class ExtensionRequest:
    """Yêu cầu xin gia hạn thêm thời gian từ trẻ (NT3 - Quyền lên tiếng)."""
    request_id: str
    timestamp: float
    requested_minutes: int
    reason: str
    status: str = "PENDING"                        # PENDING, APPROVED, REJECTED
