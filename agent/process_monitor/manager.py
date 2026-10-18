"""
Module: manager.py
Mục đích: Quản lý ngân sách thời gian sử dụng màn hình (Screen-Time Budget), kiểm tra giờ giới nghiêm (Curfew),
và phát thông báo cảnh báo trước (Grace Period Warning - NT1) và cơ chế xin thêm giờ (NT3).
"""

import time
import datetime
from typing import Dict, List, Optional, Callable, Set
import ctypes
import psutil

try:
    from .models import AppCategory, WindowInfo, ScreenTimePolicy, ExtensionRequest
    from .tracker import WindowTracker
except ImportError:
    from models import AppCategory, WindowInfo, ScreenTimePolicy, ExtensionRequest
    from tracker import WindowTracker


class ScreenTimeManager:
    """Quản lý thời gian sử dụng máy tính, giờ giới nghiêm và cảnh báo minh bạch."""

    def __init__(
        self,
        policy: Optional[ScreenTimePolicy] = None,
        tracker: Optional[WindowTracker] = None,
        on_warning: Optional[Callable[[int, str], None]] = None,
        on_action: Optional[Callable[[str, str, str], None]] = None
    ):
        self.policy = policy or ScreenTimePolicy()
        self.tracker = tracker or WindowTracker()

        # Callbacks sự kiện
        # on_warning(remaining_minutes: int, reason: str)
        self.on_warning = on_warning
        # on_action(action: str, process_name: str, reason: str)
        self.on_action = on_action

        # Theo dõi thời gian trong ngày
        self._current_date = self._get_today_str()
        self.entertainment_seconds_used: float = 0.0
        self.study_seconds_used: float = 0.0
        self.app_usage_seconds: Dict[str, float] = {}

        # Thêm giờ gia hạn đã cấp (phút)
        self.extra_minutes_granted: int = 0

        # Lưu các mốc cảnh báo đã thông báo hôm nay để tránh spam lặp lại
        self._triggered_budget_warnings: Set[int] = set()
        self._triggered_curfew_warnings: Set[int] = set()

        # Danh sách yêu cầu gia hạn của trẻ (NT3)
        self.extension_requests: List[ExtensionRequest] = []

    def _get_today_str(self) -> str:
        return datetime.date.today().isoformat()

    def _check_and_reset_if_new_day(self) -> None:
        """Tự động reset ngân sách sang ngày mới (00:00)."""
        today = self._get_today_str()
        if today != self._current_date:
            self._current_date = today
            self.entertainment_seconds_used = 0.0
            self.study_seconds_used = 0.0
            self.app_usage_seconds.clear()
            self.extra_minutes_granted = 0
            self._triggered_budget_warnings.clear()
            self._triggered_curfew_warnings.clear()

    def get_remaining_entertainment_seconds(self) -> float:
        """Số giây giải trí còn lại trong ngày (đã tính thời gian phụ huynh thưởng thêm)."""
        total_allowed = (self.policy.daily_entertainment_limit_minutes + self.extra_minutes_granted) * 60.0
        remaining = total_allowed - self.entertainment_seconds_used
        return max(0.0, remaining)

    def is_curfew_active(self, now: Optional[datetime.datetime] = None) -> bool:
        """
        Kiểm tra thời điểm hiện tại có đang trong khung giờ giới nghiêm hay không.
        Hỗ trợ khung giờ vắt qua nửa đêm (ví dụ: 22:00 đêm -> 06:00 sáng hôm sau).
        """
        if not self.policy.curfew_enabled:
            return False

        now = now or datetime.datetime.now()
        cur_minute = now.hour * 60 + now.minute
        start_minute = self.policy.curfew_start_hour * 60 + self.policy.curfew_start_minute
        end_minute = self.policy.curfew_end_hour * 60 + self.policy.curfew_end_minute

        if start_minute > end_minute:
            # Khung giờ qua đêm (ví dụ: 22:00 đến 06:00)
            return cur_minute >= start_minute or cur_minute < end_minute
        else:
            # Khung giờ cùng ngày (ví dụ: 13:00 đến 14:00)
            return start_minute <= cur_minute < end_minute

    def get_minutes_until_curfew(self, now: Optional[datetime.datetime] = None) -> Optional[int]:
        """Số phút còn lại trước khi bắt đầu giờ giới nghiêm (nếu giới nghiêm bật)."""
        if not self.policy.curfew_enabled:
            return None

        now = now or datetime.datetime.now()
        if self.is_curfew_active(now):
            return 0

        cur_minute = now.hour * 60 + now.minute
        start_minute = self.policy.curfew_start_hour * 60 + self.policy.curfew_start_minute

        if start_minute > cur_minute:
            return start_minute - cur_minute
        else:
            # Giờ bắt đầu qua ngày hôm sau
            return (24 * 60 - cur_minute) + start_minute

    def grant_extension(self, minutes: int) -> None:
        """Phụ huynh phê duyệt gia hạn thêm thời gian chơi cho trẻ (NT3)."""
        if minutes > 0:
            self.extra_minutes_granted += minutes
            # Reset một số cảnh báo để nếu còn thời gian thì cảnh báo lại khi sắp hết
            self._triggered_budget_warnings = {
                w for w in self._triggered_budget_warnings
                if self.get_remaining_entertainment_seconds() < w * 60
            }

    def request_extension(self, minutes: int, reason: str) -> ExtensionRequest:
        """Trẻ gửi yêu cầu xin thêm thời gian (NT3 - Quyền lên tiếng)."""
        req = ExtensionRequest(
            request_id=f"ext_{int(time.time())}",
            timestamp=time.time(),
            requested_minutes=minutes,
            reason=reason.strip(),
            status="PENDING"
        )
        self.extension_requests.append(req)
        return req

    def tick(self, elapsed_seconds: float) -> Optional[WindowInfo]:
        """
        Được gọi tuần tự theo chu kỳ (ví dụ mỗi 1 đến 5 giây):
        1. Kiểm tra trạng thái Idle của máy tính.
        2. Xác định ứng dụng đang hoạt động (Foreground Window).
        3. Tích lũy thời gian và kiểm tra cảnh báo (NT1).
        4. Thực thi hạn chế nếu vi phạm ngân sách hoặc giờ giới nghiêm.
        """
        self._check_and_reset_if_new_day()

        # Nếu người dùng đang vắng mặt (Idle) -> Tạm dừng đếm giờ
        if self.tracker.is_user_idle():
            return None

        window = self.tracker.get_foreground_window_info()
        if not window or not window.is_valid():
            return None

        pname = window.process_name.lower()
        self.app_usage_seconds[pname] = self.app_usage_seconds.get(pname, 0.0) + elapsed_seconds

        # Tích lũy theo danh mục
        if window.category == AppCategory.STUDY:
            self.study_seconds_used += elapsed_seconds

        elif window.category == AppCategory.ENTERTAINMENT:
            self.entertainment_seconds_used += elapsed_seconds

            # --- KIỂM TRA CẢNH BÁO MINH BẠCH (NT1) ---
            rem_sec = self.get_remaining_entertainment_seconds()
            rem_min = int(rem_sec // 60)

            for threshold in sorted(self.policy.warning_thresholds, reverse=True):
                # Khi thời gian còn lại giảm xuống ngưỡng cảnh báo
                if rem_sec <= threshold * 60 and threshold not in self._triggered_budget_warnings:
                    self._triggered_budget_warnings.add(threshold)
                    if self.on_warning:
                        self.on_warning(threshold, "BUDGET_LOW")

            # --- KIỂM TRA CẢNH BÁO GIỜ GIỚI NGHIÊM (NT1) ---
            min_to_curfew = self.get_minutes_until_curfew()
            if min_to_curfew is not None and min_to_curfew > 0:
                for threshold in self.policy.warning_thresholds:
                    if min_to_curfew <= threshold and threshold not in self._triggered_curfew_warnings:
                        self._triggered_curfew_warnings.add(threshold)
                        if self.on_warning:
                            self.on_warning(threshold, "CURFEW_APPROACHING")

            # --- THỰC THI CHÍNH SÁCH NẾU QUÁ GIỜ HOẶC GIỚI NGHIÊM ---
            is_curfew = self.is_curfew_active()
            is_exhausted = rem_sec <= 0

            if is_curfew or is_exhausted:
                reason = "CURFEW" if is_curfew else "TIME_LIMIT_EXCEEDED"
                self._enforce_limit(window, reason)

        return window

    def _enforce_limit(self, window: WindowInfo, reason: str) -> None:
        """
        Thực thi hạn chế ứng dụng giải trí khi hết giờ (Soft/Hard enforcement).
        Chỉ can thiệp khi là ứng dụng ENTERTAINMENT, tuyệt đối không can thiệp SYSTEM.
        """
        if window.category != AppCategory.ENTERTAINMENT:
            return

        if self.on_action:
            self.on_action("ENFORCE", window.process_name, reason)

        # Cách can thiệp chuẩn: Thu nhỏ cửa sổ (SW_MINIMIZE = 6) để không làm mất dữ liệu của trẻ
        try:
            ctypes.windll.user32.ShowWindow(window.hwnd, 6)
        except Exception:
            pass
