"""
Module: models.py
Mục đích: Định nghĩa các kiểu dữ liệu, Enum và cấu trúc cấu hình cho module Quản lý Tiến trình & Thời gian.
Tuân thủ tiêu chuẩn đạo đức & đặc tả kỹ thuật:
- NT1 & F1: Minh bạch các ngưỡng cảnh báo (10, 5, 1 phút) và khoảng ân hạn 60 giây (Grace Period).
- NT2 & F3: Tối thiểu dữ liệu (Data Minimization: Chỉ lưu ts, device_id, child_id, type, subject, duration_sec, policy_id;
            Tuyệt đối KHÔNG lưu URL đầy đủ, tiêu đề cửa sổ, nội dung gõ phím, ảnh chụp màn hình).
- NT3: Quyền lên tiếng của trẻ (ExtensionRequest).
- F1: Hỗ trợ hạn mức riêng cho ngày thường/cuối tuần và ma trận lịch tuần 7x48 (độ phân giải 30 phút).
- F2: Hỗ trợ đối chiếu mã băm SHA-256 của tệp thực thi (.exe).
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
import datetime
import time


class AppCategory(str, Enum):
    """Phân loại nhóm ứng dụng (tương thích 6 nhóm F2 và bộ đếm ngân sách F1)."""
    STUDY = "STUDY"                     # Ứng dụng học tập, giáo dục, lập trình
    ENTERTAINMENT = "ENTERTAINMENT"     # Giải trí, trò chơi, mạng xã hội
    EDUCATION = "EDUCATION"             # Nhóm Giáo dục (F2)
    SOCIAL = "SOCIAL"                   # Nhóm Mạng xã hội (F2)
    GAMES = "GAMES"                     # Nhóm Trò chơi (F2)
    INAPPROPRIATE = "INAPPROPRIATE"     # Nhóm Không phù hợp lứa tuổi (F2)
    SYSTEM = "SYSTEM"                   # Tiến trình nền hệ điều hành (Explorer, Taskmgr...)
    UNCLASSIFIED = "UNCLASSIFIED"       # Ứng dụng trung lập hoặc chưa được gán nhãn


class EventType(str, Enum):
    """9 loại sự kiện chuẩn theo đặc tả mục F3."""
    APP_START = "app_start"
    APP_STOP = "app_stop"
    DOMAIN_QUERY = "domain_query"
    BLOCKED_APP = "blocked_app"
    BLOCKED_DOMAIN = "blocked_domain"
    QUOTA_WARNING = "quota_warning"
    LOCKED = "locked"
    UNLOCK_REQUEST = "unlock_request"
    OVERRIDE_GRANTED = "override_granted"


@dataclass
class TelemetryEvent:
    """
    Lược đồ sự kiện chuẩn mục F3 & NT2:
    BẮT BUỘC chỉ gồm 7 trường: ts, device_id, child_id, type, subject, duration_sec, policy_id.
    Trường subject chỉ là tên ứng dụng (.exe) hoặc tên miền cấp hai, tuyệt đối không chứa tiêu đề cửa sổ hay URL đầy đủ.
    """
    ts: int
    device_id: str
    child_id: str
    type: str
    subject: str
    duration_sec: int = 0
    policy_id: str = "policy_default_v1"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ts": int(self.ts),
            "device_id": self.device_id,
            "child_id": self.child_id,
            "type": self.type.value if isinstance(self.type, EventType) else str(self.type),
            "subject": self.subject,
            "duration_sec": int(round(self.duration_sec)),
            "policy_id": self.policy_id,
        }


@dataclass
class WindowInfo:
    """
    Thông tin về tiến trình cửa sổ đang kích hoạt (Foreground Window) trong RAM.
    Lưu ý NT2: Không thu thập/không lưu trữ window_title vào CSDL hay sự kiện gửi đi.
    Hỗ trợ sha256_hash và canonical_name để nhận diện chính xác khi trẻ đổi tên file .exe (F2).
    """
    hwnd: int
    pid: int
    process_name: str
    window_title: str = ""
    category: AppCategory = AppCategory.UNCLASSIFIED
    timestamp: float = field(default_factory=time.time)
    exe_path: str = ""
    sha256_hash: str = ""
    canonical_name: str = ""

    def is_valid(self) -> bool:
        """Kiểm tra cửa sổ có hợp lệ và thuộc tiến trình người dùng không."""
        return self.pid > 0 and bool(self.process_name) and self.process_name != "System Idle Process"


@dataclass
class ScreenTimePolicy:
    """
    Chính sách giới hạn thời gian và lịch biểu của phụ huynh (Tuân thủ mục F1 & F4):
    - daily_entertainment_limit_minutes: Hạn mức mặc định mỗi ngày (phút).
    - weekday_limit_minutes / weekend_limit_minutes: Cấu hình riêng cho ngày thường (T2-T6) và cuối tuần (T7-CN).
    - weekly_schedule: Ma trận 7x48 (7 ngày trong tuần x 48 khung 30 phút; True = cho phép, False = khóa).
    - warning_thresholds: Cảnh báo trước [10, 5, 1] phút (NT1 & F1).
    - grace_period_seconds: Khoảng ân hạn 60 giây để trẻ lưu bài trước khi khóa (F1).
    """
    daily_entertainment_limit_minutes: int = 60
    weekday_limit_minutes: Optional[int] = None
    weekend_limit_minutes: Optional[int] = None
    curfew_enabled: bool = True
    curfew_start_hour: int = 22
    curfew_start_minute: int = 0
    curfew_end_hour: int = 6
    curfew_end_minute: int = 0
    weekly_schedule: Optional[List[List[bool]]] = None  # Ma trận 7x48 (mỗi ô 30 phút)
    warning_thresholds: List[int] = field(default_factory=lambda: [10, 5, 1])
    grace_period_seconds: int = 60                      # Khoảng ân hạn 60 giây để trẻ lưu bài (F1)
    policy_id: str = "policy_default_v1"
    policy_version: int = 1
    # Ngân sách theo nhóm ứng dụng (F1, AG-23): {"STUDY": None, "ENTERTAINMENT": 60, "GAMES": 45}
    # None = không giới hạn; số nguyên = số phút/ngày cho riêng nhóm đó (độc lập với hạn mức ngày chung).
    app_budgets: Dict[str, Optional[int]] = field(default_factory=dict)
    # NC-4: nhắc nghỉ giải lao. break_reminder_minutes = 0 là TẮT; sau chừng này phút dùng LIÊN TỤC thì nhắc (không khóa).
    # break_length_minutes: khoảng không hoạt động liên tục được coi là đã nghỉ (bộ đếm liên tục được đặt lại).
    break_reminder_minutes: int = 0
    break_length_minutes: int = 5

    def get_limit_for_date(self, dt: Optional[datetime.date] = None) -> int:
        """Lấy hạn mức thời gian (phút) theo ngày thường (T2-T6) hoặc cuối tuần (T7-CN) (F1)."""
        if dt is None:
            try:
                from . import localclock
            except ImportError:
                import localclock
            dt = localclock.local_today()
        target_date = dt
        # weekday(): 0..4 là Thứ 2..Thứ 6; 5..6 là Thứ 7, Chủ Nhật
        if target_date.weekday() >= 5:
            if self.weekend_limit_minutes is not None:
                return self.weekend_limit_minutes
        else:
            if self.weekday_limit_minutes is not None:
                return self.weekday_limit_minutes
        return self.daily_entertainment_limit_minutes


@dataclass
class AppUsageRecord:
    """
    Bản ghi thống kê thời gian dùng từng ứng dụng (NT2: Chỉ lưu tên ứng dụng, phân loại, thời lượng, ngày;
    Tuyệt đối không lưu tiêu đề cửa sổ).
    """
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
