"""
Module: manager.py
Mục đích: Quản lý ngân sách thời gian sử dụng màn hình (Screen-Time Budget), lịch tuần 7x48,
          giờ giới nghiêm (Curfew), phát thông báo cảnh báo trước (10, 5, 1 phút) kèm khoảng ân hạn 60s (F1 & NT1),
          chống chỉnh lùi đồng hồ hệ thống (Anti-Clock Tampering - F1), chặn ứng dụng theo SHA-256 kèm giải thích (F2 & NT4),
          và cơ chế xin thêm giờ (NT3).
"""

import time
import datetime
from typing import Dict, List, Optional, Callable, Set, Any
import ctypes
import psutil

try:
    from .models import (
        AppCategory,
        WindowInfo,
        ScreenTimePolicy,
        ExtensionRequest,
        EventType,
        TelemetryEvent,
    )
    from .tracker import WindowTracker
except ImportError:
    from models import (
        AppCategory,
        WindowInfo,
        ScreenTimePolicy,
        ExtensionRequest,
        EventType,
        TelemetryEvent,
    )
    from tracker import WindowTracker


class ScreenTimeManager:
    """Quản lý thời gian sử dụng máy tính, giờ giới nghiêm, chống gian lận giờ và cảnh báo minh bạch."""

    def __init__(
        self,
        policy: Optional[ScreenTimePolicy] = None,
        tracker: Optional[WindowTracker] = None,
        on_warning: Optional[Callable[[int, str], None]] = None,
        on_action: Optional[Callable[[str, str, str], None]] = None,
        device_id: str = "dev_local",
        child_id: str = "child_local",
        enable_ui_popup: bool = False,
    ):
        self.policy = policy or ScreenTimePolicy()
        self.tracker = tracker or WindowTracker()
        self.device_id = device_id
        self.child_id = child_id
        self.enable_ui_popup = enable_ui_popup

        # Callbacks sự kiện
        # on_warning(remaining_minutes: int, reason: str)
        self.on_warning = on_warning
        # on_action(action: str, process_name: str, reason: str)
        self.on_action = on_action

        # Neo đồng hồ đơn điệu (Monotonic Clock Anchor) để chống chỉnh đồng hồ hệ thống (F1 BẮT BUỘC)
        self._anchor_wall_time: float = time.time()
        self._anchor_mono_time: float = time.monotonic()
        self.clock_tampering_detected: bool = False
        self.clock_tampering_events: List[Dict[str, Any]] = []

        # Theo dõi thời gian trong ngày (dựa trên đồng hồ đáng tin cậy)
        self._current_date = self.get_trusted_now().date().isoformat()
        self.entertainment_seconds_used: float = 0.0
        self.study_seconds_used: float = 0.0
        self.app_usage_seconds: Dict[str, float] = {}

        # Trạng thái khoảng ân hạn 60 giây để trẻ lưu bài (F1 BẮT BUỘC)
        self._grace_period_active: bool = False
        self.grace_period_remaining_seconds: float = float(self.policy.grace_period_seconds)

        # Thêm giờ gia hạn đã cấp (phút)
        self.extra_minutes_granted: int = 0

        # Lưu các mốc cảnh báo đã thông báo hôm nay để tránh spam lặp lại
        self._triggered_budget_warnings: Set[int] = set()
        self._triggered_curfew_warnings: Set[int] = set()

        # Danh sách yêu cầu gia hạn của trẻ (NT3)
        self.extension_requests: List[ExtensionRequest] = []

        # Hàng đợi sự kiện chuẩn F3 (7 trường: ts, device_id, child_id, type, subject, duration_sec, policy_id)
        self.telemetry_events: List[TelemetryEvent] = []
        self._current_active_app: Optional[str] = None

    def _record_f3_event(self, event_type: EventType, subject: str, duration_sec: float = 0.0) -> TelemetryEvent:
        """Ghi nhận sự kiện theo đúng lược đồ 7 trường của mục F3 & NT2."""
        evt = TelemetryEvent(
            ts=int(self.get_trusted_timestamp()),
            device_id=self.device_id,
            child_id=self.child_id,
            type=event_type.value,
            subject=subject,
            duration_sec=int(round(duration_sec)),
            policy_id=self.policy.policy_id,
        )
        self.telemetry_events.append(evt)
        return evt

    def get_trusted_timestamp(self, current_mono: Optional[float] = None) -> float:
        """
        Tính dấu thời gian thực tế dựa trên đồng hồ đơn điệu phần cứng (time.monotonic).
        Bất kể người dùng chỉnh lùi hay tiến đồng hồ Windows, giá trị này luôn trôi chuẩn xác (F1).
        """
        mono_now = current_mono if current_mono is not None else time.monotonic()
        mono_elapsed = max(0.0, mono_now - self._anchor_mono_time)
        return self._anchor_wall_time + mono_elapsed

    def get_trusted_now(self, current_mono: Optional[float] = None) -> datetime.datetime:
        """Lấy đối tượng datetime đáng tin cậy không bị ảnh hưởng khi trẻ chỉnh giờ hệ thống."""
        return datetime.datetime.fromtimestamp(self.get_trusted_timestamp(current_mono))

    def check_clock_tampering(
        self,
        current_wall_time: Optional[float] = None,
        current_mono_time: Optional[float] = None,
        tolerance_seconds: float = 60.0
    ) -> bool:
        """
        Kiểm tra hành vi chỉnh đồng hồ hệ thống để kéo dài thời gian (F1 BẮT BUỘC).
        Tiêu chí nghiệm thu F1: 'Lùi đồng hồ 3 giờ: quota không được tăng, sự kiện bị ghi nhận.'
        Returns:
            True nếu phát hiện chỉnh đồng hồ vượt ngưỡng tolerance_seconds.
        """
        wall_now = current_wall_time if current_wall_time is not None else time.time()
        expected_wall = self.get_trusted_timestamp(current_mono_time)
        drift_seconds = wall_now - expected_wall

        if abs(drift_seconds) > tolerance_seconds:
            self.clock_tampering_detected = True
            tamper_record = {
                "ts": int(expected_wall),
                "system_wall_ts": int(wall_now),
                "expected_ts": int(expected_wall),
                "drift_seconds": int(round(drift_seconds)),
                "reason": f"Phát hiện thay đổi đồng hồ hệ thống lệch {int(round(drift_seconds))} giây",
            }
            self.clock_tampering_events.append(tamper_record)
            self._record_f3_event(EventType.QUOTA_WARNING, "clock_tamper_detected", 0)
            if self.on_action:
                self.on_action("CLOCK_TAMPERED", "system_clock", tamper_record["reason"])
            return True
        return False

    def _get_today_str(self) -> str:
        """Lấy chuỗi ngày YYYY-MM-DD theo đồng hồ đáng tin cậy (chống lùi ngày để reset quota)."""
        return self.get_trusted_now().date().isoformat()

    def _check_and_reset_if_new_day(self) -> None:
        """
        Tự động reset ngân sách khi bước sang ngày mới thực sự (theo Monotonic Clock).
        Nếu trẻ lùi đồng hồ về ngày hôm qua, _get_today_str() vẫn giữ ngày thực tế nên quota không bị reset.
        """
        today = self._get_today_str()
        if today > self._current_date:
            self._current_date = today
            self.entertainment_seconds_used = 0.0
            self.study_seconds_used = 0.0
            self.app_usage_seconds.clear()
            self.extra_minutes_granted = 0
            self._grace_period_active = False
            self.grace_period_remaining_seconds = float(self.policy.grace_period_seconds)
            self._triggered_budget_warnings.clear()
            self._triggered_curfew_warnings.clear()

    def get_daily_limit_minutes(self, now: Optional[datetime.datetime] = None) -> int:
        """Lấy hạn mức thời gian trong ngày (hỗ trợ cấu hình riêng ngày thường / cuối tuần - F1)."""
        ref_dt = (now or self.get_trusted_now()).date()
        return self.policy.get_limit_for_date(ref_dt)

    def get_remaining_entertainment_seconds(self, now: Optional[datetime.datetime] = None) -> float:
        """Số giây giải trí còn lại trong ngày (đã tính thời gian phụ huynh thưởng thêm)."""
        base_limit_minutes = self.get_daily_limit_minutes(now)
        total_allowed = (base_limit_minutes + self.extra_minutes_granted) * 60.0
        remaining = total_allowed - self.entertainment_seconds_used
        return max(0.0, remaining)

    def is_curfew_active(self, now: Optional[datetime.datetime] = None) -> bool:
        """
        Kiểm tra thời điểm hiện tại có đang trong khung giờ khóa / giới nghiêm hay không (F1 BẮT BUỘC):
        1. Kiểm tra ma trận lịch tuần 7x48 (độ phân giải 30 phút) nếu được cấu hình.
        2. Kiểm tra khung giờ giới nghiêm (hỗ trợ vắt qua nửa đêm, VD: 22:00 -> 06:00).
        """
        now = now or self.get_trusted_now()

        # 1. Kiểm tra ma trận lịch tuần 7x48 (7 ngày x 48 ô 30 phút) (F1)
        if self.policy.weekly_schedule and len(self.policy.weekly_schedule) == 7:
            day_idx = now.weekday()  # 0 = Thứ 2 ... 6 = Chủ nhật
            slot_idx = now.hour * 2 + (1 if now.minute >= 30 else 0)  # 0..47
            day_slots = self.policy.weekly_schedule[day_idx]
            if len(day_slots) == 48 and not day_slots[slot_idx]:
                return True

        # 2. Kiểm tra giờ giới nghiêm hàng ngày
        if not self.policy.curfew_enabled:
            return False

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

        now = now or self.get_trusted_now()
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
        """Phụ huynh phê duyệt gia hạn thêm thời gian chơi cho trẻ (NT3 & F3)."""
        if minutes > 0:
            self.extra_minutes_granted += minutes
            self._grace_period_active = False
            self.grace_period_remaining_seconds = float(self.policy.grace_period_seconds)
            # Reset một số cảnh báo để nếu còn thời gian thì cảnh báo lại khi sắp hết
            self._triggered_budget_warnings = {
                w for w in self._triggered_budget_warnings
                if self.get_remaining_entertainment_seconds() < w * 60
            }
            self._record_f3_event(EventType.OVERRIDE_GRANTED, f"+{minutes}m", minutes * 60)

    def request_extension(self, minutes: int, reason: str) -> ExtensionRequest:
        """Trẻ gửi yêu cầu xin thêm thời gian (NT3 - Quyền lên tiếng & F3)."""
        req = ExtensionRequest(
            request_id=f"ext_{int(self.get_trusted_timestamp())}",
            timestamp=self.get_trusted_timestamp(),
            requested_minutes=minutes,
            reason=reason.strip(),
            status="PENDING"
        )
        self.extension_requests.append(req)
        self._record_f3_event(EventType.UNLOCK_REQUEST, f"request_{minutes}m", 0)
        return req

    def explain_and_block_app(self, window: WindowInfo, reason: str, terminate: bool = False) -> None:
        """
        Thực thi chặn ứng dụng kèm giải thích rõ lý do và người đặt quy tắc (F2 & NT4 BẮT BUỘC):
        'Khi chặn: kết thúc tiến trình và hiển thị cửa sổ giải thích lý do, không im lặng.'
        """
        subject_name = window.canonical_name or window.process_name.lower()
        self._record_f3_event(EventType.BLOCKED_APP, subject_name, 0)

        if self.on_action:
            self.on_action("BLOCKED_APP", subject_name, reason)

        # Kết thúc tiến trình nếu được yêu cầu (và không phải tiến trình hệ thống)
        if terminate and window.pid > 0 and window.category != AppCategory.SYSTEM:
            try:
                proc = psutil.Process(window.pid)
                proc.terminate()
            except Exception:
                pass

        # Hiển thị cửa sổ giải thích minh bạch theo NT4 (nếu bật UI popup trên máy thật)
        if self.enable_ui_popup:
            try:
                msg = (
                    f"Ứng dụng '{subject_name}' tạm thời bị hạn chế.\n\n"
                    f"• Lý do: {reason}\n"
                    f"• Người đặt quy tắc: Phụ huynh (Chính sách {self.policy.policy_id})\n\n"
                    f"Con có thể bấm nút 'Xin thêm giờ / Gửi ý kiến' trên khay hệ thống OpenGuard Kids."
                )
                ctypes.windll.user32.MessageBoxW(
                    0,
                    msg,
                    "OpenGuard Kids - Giải Thích Quy Tắc (NT4)",
                    0x00000040 | 0x00040000  # MB_ICONINFORMATION | MB_TOPMOST
                )
            except Exception:
                pass

    def tick(self, elapsed_seconds: float) -> Optional[WindowInfo]:
        """
        Được gọi tuần tự theo chu kỳ (ví dụ mỗi 1 đến 5 giây):
        1. Kiểm tra gian lận đồng hồ hệ thống (Anti-Clock Tampering - F1).
        2. Kiểm tra trạng thái Idle (quá 5 phút) hoặc khóa màn hình (F1).
        3. Xác định tiến trình đang hoạt động và đối chiếu SHA-256 (F2).
        4. Tích lũy thời gian và kiểm tra cảnh báo 10, 5, 1 phút + ân hạn 60s (NT1 & F1).
        5. Thực thi hạn chế nếu vi phạm ngân sách hoặc giờ giới nghiêm.
        """
        # 1. Phát hiện chỉnh đồng hồ hệ thống
        self.check_clock_tampering()
        self._check_and_reset_if_new_day()

        # 2. Nếu người dùng đang vắng mặt quá 5 phút (Idle) -> Tạm dừng đếm giờ (F1)
        if self.tracker.is_user_idle():
            return None

        window = self.tracker.get_foreground_window_info()
        if not window or not window.is_valid():
            return None

        # Tên tiến trình chuẩn hóa (ưu tiên tên gốc từ SHA-256 nếu trẻ đổi tên file .exe - F2)
        pname = (window.canonical_name or window.process_name).lower()

        # Ghi nhận sự kiện chuyển đổi ứng dụng chuẩn F3 (app_start / app_stop)
        if pname != self._current_active_app:
            if self._current_active_app:
                self._record_f3_event(
                    EventType.APP_STOP,
                    self._current_active_app,
                    self.app_usage_seconds.get(self._current_active_app, 0.0),
                )
            self._current_active_app = pname
            self._record_f3_event(EventType.APP_START, pname, 0)

        # 3. Kiểm tra ứng dụng có nằm trong danh sách bị chặn theo tên / SHA-256 không (F2)
        if hasattr(self.tracker, "classifier") and self.tracker.classifier:
            is_blocked, canonical_blocked, block_reason = self.tracker.classifier.is_app_blocked(
                window.process_name,
                exe_path=window.exe_path,
                sha256_hash=window.sha256_hash,
            )
            if is_blocked:
                window.canonical_name = canonical_blocked
                self.explain_and_block_app(window, block_reason, terminate=True)
                return window

        self.app_usage_seconds[pname] = self.app_usage_seconds.get(pname, 0.0) + elapsed_seconds

        # 4. Tích lũy theo danh mục
        if window.category in (AppCategory.STUDY, AppCategory.EDUCATION):
            self.study_seconds_used += elapsed_seconds

        elif window.category in (AppCategory.ENTERTAINMENT, AppCategory.GAMES, AppCategory.SOCIAL):
            self.entertainment_seconds_used += elapsed_seconds

            # --- KIỂM TRA CẢNH BÁO MINH BẠCH TRƯỚC 10, 5, 1 PHÚT (NT1 & F1) ---
            rem_sec = self.get_remaining_entertainment_seconds()

            for threshold in sorted(self.policy.warning_thresholds, reverse=True):
                # Khi thời gian còn lại giảm xuống ngưỡng cảnh báo
                if rem_sec <= threshold * 60 and threshold not in self._triggered_budget_warnings:
                    self._triggered_budget_warnings.add(threshold)
                    self._record_f3_event(EventType.QUOTA_WARNING, f"remaining_{threshold}m", rem_sec)
                    if self.on_warning:
                        self.on_warning(threshold, "BUDGET_LOW")

            # --- KIỂM TRA CẢNH BÁO GIỜ GIỚI NGHIÊM (NT1) ---
            min_to_curfew = self.get_minutes_until_curfew()
            if min_to_curfew is not None and min_to_curfew > 0:
                for threshold in self.policy.warning_thresholds:
                    if min_to_curfew <= threshold and threshold not in self._triggered_curfew_warnings:
                        self._triggered_curfew_warnings.add(threshold)
                        self._record_f3_event(EventType.QUOTA_WARNING, f"curfew_{threshold}m", min_to_curfew * 60)
                        if self.on_warning:
                            self.on_warning(threshold, "CURFEW_APPROACHING")

            # --- THỰC THI CHÍNH SÁCH NẾU QUÁ GIỜ HOẶC GIỚI NGHIÊM (KÈM ÂN HẠN 60 GIÂY - F1) ---
            is_curfew = self.is_curfew_active()
            is_exhausted = rem_sec <= 0

            if is_curfew or is_exhausted:
                reason = "CURFEW" if is_curfew else "TIME_LIMIT_EXCEEDED"
                if not self._grace_period_active and self.policy.grace_period_seconds > 0:
                    # Kích hoạt khoảng ân hạn 60 giây để trẻ lưu bài (F1)
                    self._grace_period_active = True
                    self.grace_period_remaining_seconds = float(self.policy.grace_period_seconds)
                elif self._grace_period_active:
                    self.grace_period_remaining_seconds = max(
                        0.0, self.grace_period_remaining_seconds - elapsed_seconds
                    )

                self._enforce_limit(window, reason)

        return window

    def _enforce_limit(self, window: WindowInfo, reason: str) -> None:
        """
        Thực thi hạn chế ứng dụng giải trí khi hết giờ hoặc trong giờ giới nghiêm:
        - Trong 60 giây ân hạn đầu tiên: Cảnh báo và thu nhỏ cửa sổ để trẻ kịp lưu dữ liệu.
        - Sau 60 giây ân hạn: Ghi sự kiện LOCKED chuẩn F3 và đóng/khóa ứng dụng giải trí.
        Chỉ can thiệp ứng dụng giải trí, tuyệt đối không can thiệp tiến trình SYSTEM (NT6).
        """
        if window.category == AppCategory.SYSTEM:
            return

        if self.on_action:
            self.on_action("ENFORCE", window.process_name, reason)

        if self.grace_period_remaining_seconds <= 0:
            self._record_f3_event(EventType.LOCKED, window.canonical_name or window.process_name.lower(), 0)

        # Thu nhỏ cửa sổ (SW_MINIMIZE = 6) để không làm mất dữ liệu của trẻ
        try:
            ctypes.windll.user32.ShowWindow(window.hwnd, 6)
        except Exception:
            pass
