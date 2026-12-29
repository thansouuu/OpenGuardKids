"""
Module: manager.py
Mục đích: Quản lý ngân sách thời gian sử dụng màn hình (Screen-Time Budget), lịch tuần 7x48,
          giờ giới nghiêm (Curfew), phát thông báo cảnh báo trước (10, 5, 1 phút) kèm khoảng ân hạn 60s (F1 & NT1),
          chống chỉnh lùi đồng hồ hệ thống (Anti-Clock Tampering - F1), chặn ứng dụng theo SHA-256 kèm giải thích (F2 & NT4),
          và cơ chế xin thêm giờ (NT3).
"""

import logging
import sys
import threading
import time
import datetime
from typing import Dict, List, Optional, Callable, Set, Any, Tuple
import ctypes
import psutil

logger = logging.getLogger("ogk.agent.screen_time")

# Nhóm ứng dụng được TÍNH VÀO HẠN MỨC NGÀY (F1: "đếm thời gian sử dụng thực").
# UNCLASSIFIED (trình duyệt, ứng dụng chưa gán nhãn) cũng bị tính để thời gian lướt web không bị bỏ sót;
# ứng dụng học tập (STUDY/EDUCATION) và tiến trình hệ thống (SYSTEM) không trừ vào hạn mức.
QUOTA_CATEGORIES = ("ENTERTAINMENT", "GAMES", "SOCIAL", "INAPPROPRIATE", "UNCLASSIFIED")

# Ngân sách theo nhóm (AG-23): nhóm ứng dụng nào không có khóa riêng trong `app_budgets` thì dùng khóa dự phòng này.
# Ví dụ GAMES có ngân sách riêng (45 phút) -> chỉ trò chơi bị trừ vào đó; SOCIAL/UNCLASSIFIED rơi về ENTERTAINMENT.
BUDGET_FALLBACK = {
    "EDUCATION": "STUDY",
    "SOCIAL": "ENTERTAINMENT",
    "GAMES": "ENTERTAINMENT",
    "INAPPROPRIATE": "ENTERTAINMENT",
    "UNCLASSIFIED": "ENTERTAINMENT",
}


def _default_lock_workstation() -> bool:
    """Khóa phiên đăng nhập hiện tại (Win+L). Chỉ có tác dụng khi gọi từ tiến trình CHẠY TRONG PHIÊN NGƯỜI DÙNG."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.user32.LockWorkStation())
    except Exception:
        return False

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
    from . import localclock
except ImportError:
    import localclock
    from models import (
        AppCategory,
        WindowInfo,
        ScreenTimePolicy,
        ExtensionRequest,
        EventType,
        TelemetryEvent,
    )
    from tracker import WindowTracker


# NC-6: nhóm ứng dụng bị chặn trong giờ tập trung (học tập, hệ thống, chưa phân loại vẫn dùng được)
FOCUS_BLOCKED_CATEGORIES = frozenset(
    {AppCategory.ENTERTAINMENT, AppCategory.GAMES, AppCategory.SOCIAL, AppCategory.INAPPROPRIATE}
)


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
        on_event: Optional[Callable[[TelemetryEvent], None]] = None,
        enable_real_actions: bool = False,
        lock_fn: Optional[Callable[[], bool]] = None,
        lock_cooldown_seconds: float = 10.0,
        popup_fn: Optional[Callable[[str, str], None]] = None,
    ):
        self.policy = policy or ScreenTimePolicy()
        self.tracker = tracker or WindowTracker()
        self.device_id = device_id
        self.child_id = child_id
        self.enable_ui_popup = enable_ui_popup
        # popup_fn(tiêu đề, nội dung): thay được trong test; mặc định là hộp thoại Windows luôn nằm trên cùng
        self._popup_fn = popup_fn
        self._popup_open = False
        self._last_policy_block_mono: Dict[str, float] = {}

        # on_event(evt): mọi sự kiện F3 phát sinh ở đây được chuyển tiếp (vd. vào hàng đợi SQLite để gửi lên server).
        self.on_event = on_event
        # enable_real_actions=False (mặc định, an toàn cho test/dev): KHÔNG khóa máy, KHÔNG thu nhỏ cửa sổ,
        # KHÔNG kết thúc tiến trình thật. Service bật True khi chạy thật trong phiên người dùng.
        self.enable_real_actions = enable_real_actions
        self._lock_fn = lock_fn
        self.lock_cooldown_seconds = lock_cooldown_seconds
        self._last_lock_mono: Optional[float] = None
        self._grace_notified: bool = False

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
        # Bộ đếm độc lập theo NHÓM ngân sách (AG-23): {"GAMES": giây, "ENTERTAINMENT": giây, ...}
        self.group_seconds_used: Dict[str, float] = {}
        self._triggered_group_warnings: Set[str] = set()   # "GAMES:5" = đã cảnh báo còn 5 phút của nhóm GAMES
        self._last_group_block_mono: Dict[str, float] = {}

        # Trạng thái khoảng ân hạn 60 giây để trẻ lưu bài (F1 BẮT BUỘC)
        self._grace_period_active: bool = False
        self.grace_period_remaining_seconds: float = float(self.policy.grace_period_seconds)
        # Lý do (và nhóm ngân sách) khiến ân hạn bắt đầu: chỉ khi CHÍNH vi phạm đó hết thì ân hạn mới được đặt lại.
        # Trước đây chuyển sang ứng dụng học tập vài giây là ân hạn về lại 60 giây, lặp mãi thì máy không bao giờ bị khóa.
        self._grace_reason: Optional[str] = None
        self._grace_group: Optional[str] = None

        # Thêm giờ gia hạn đã cấp (phút)
        self.extra_minutes_granted: int = 0
        # Cộng giờ TRONG khung khóa / giới nghiêm: khung đó tạm mở tới mốc này (giây, theo đồng hồ tin cậy)
        self._curfew_override_until: float = 0.0

        # Lưu các mốc cảnh báo đã thông báo hôm nay để tránh spam lặp lại
        self._triggered_budget_warnings: Set[int] = set()
        self._triggered_curfew_warnings: Set[int] = set()

        # Danh sách yêu cầu gia hạn của trẻ (NT3)
        self.extension_requests: List[ExtensionRequest] = []

        # NC-6: phiên tập trung (do orchestrator gán `features.FocusSession`); NC-4: bộ đếm nhắc nghỉ giải lao
        self.focus: Optional[Any] = None
        self._last_focus_block_mono: Dict[str, float] = {}
        self._continuous_active_seconds: float = 0.0
        self._inactive_gap_seconds: float = 0.0
        self._break_notified: bool = False

        # Bộ đếm của những ngày chưa được máy chủ xác nhận (ngày -> trạng thái), xem sync_trusted_time()
        self._unverified_days: Dict[str, Dict[str, Any]] = {}
        # Độ lệch đã báo gần nhất; None = đang không lệch (để một lần chỉnh giờ chỉ báo MỘT lần)
        self._reported_clock_drift: Optional[float] = None
        # Múi giờ Windows lạ đã báo gần nhất (phút lệch UTC); None = đang trùng múi giờ đã ghim
        self._reported_tz_offset: Optional[int] = None

        # Hàng đợi sự kiện chuẩn F3 (7 trường: ts, device_id, child_id, type, subject, duration_sec, policy_id)
        self.telemetry_events: List[TelemetryEvent] = []
        self._current_active_app: Optional[str] = None
        self._session_seconds: float = 0.0          # thời lượng PHIÊN của ứng dụng đang dùng (cho app_stop)
        self.total_active_seconds: float = 0.0      # tổng thời gian tương tác thực trong ngày (không tính SYSTEM)

    def set_identity(self, device_id: str, child_id: Any) -> None:
        """Gán định danh thật sau khi ghép đôi để sự kiện mang đúng device_id/child_id (thay cho dev_local)."""
        self.device_id = str(device_id)
        self.child_id = child_id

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
        # Giữ tối đa 500 sự kiện gần nhất trong RAM (nguồn chính thức là hàng đợi SQLite qua on_event)
        self.telemetry_events.append(evt)
        if len(self.telemetry_events) > 500:
            del self.telemetry_events[: len(self.telemetry_events) - 500]
        if self.on_event is not None:
            try:
                self.on_event(evt)
            except Exception:
                logger.exception("on_event thất bại khi chuyển tiếp sự kiện %s", evt.type)
        return evt

    # --------------------------------------------------------------------------
    # LƯU / KHÔI PHỤC BỘ ĐẾM GIỜ QUA LẦN KHỞI ĐỘNG LẠI (AG-11)
    # --------------------------------------------------------------------------
    def export_state(self) -> Dict[str, Any]:
        """Ảnh chụp bộ đếm trong ngày (không chứa tiêu đề cửa sổ/URL - NT2) để lưu xuống SQLite."""
        return {
            "version": 1,
            "date": self._current_date,
            "entertainment_seconds_used": self.entertainment_seconds_used,
            "study_seconds_used": self.study_seconds_used,
            "total_active_seconds": self.total_active_seconds,
            "extra_minutes_granted": self.extra_minutes_granted,
            "curfew_override_until": self._curfew_override_until,
            "app_usage_seconds": dict(self.app_usage_seconds),
            "group_seconds_used": dict(self.group_seconds_used),
            "triggered_group_warnings": sorted(self._triggered_group_warnings),
            "triggered_budget_warnings": sorted(self._triggered_budget_warnings),
            "triggered_curfew_warnings": sorted(self._triggered_curfew_warnings),
            "last_trusted_ts": self.get_trusted_timestamp(),
            "unverified_days": dict(self._unverified_days),
        }

    def restore_state(self, state: Optional[Dict[str, Any]], now_wall: Optional[float] = None,
                      rewind_tolerance_seconds: float = 120.0) -> bool:
        """
        Khôi phục bộ đếm sau khi khởi động lại. Trả về True nếu đã khôi phục số liệu của NGÀY HIỆN TẠI.

        Chống lùi đồng hồ qua lần khởi động lại: nếu giờ hệ thống hiện tại THẤP hơn mốc đồng hồ tin cậy đã lưu
        lần trước quá `rewind_tolerance_seconds`, trẻ đã lùi giờ rồi restart -> giữ mốc cũ làm neo (đồng hồ tin cậy
        không bị lùi), ghi sự kiện và báo `CLOCK_TAMPERED`. Nếu giờ hệ thống >= mốc cũ (kể cả khi máy tắt qua đêm)
        thì dùng giờ hệ thống như bình thường.
        """
        if not state:
            return False
        now_wall = now_wall if now_wall is not None else time.time()
        try:
            last_trusted = float(state.get("last_trusted_ts", 0.0))
        except (TypeError, ValueError):
            last_trusted = 0.0

        if last_trusted - now_wall > rewind_tolerance_seconds:
            drift = int(round(now_wall - last_trusted))
            self._anchor_wall_time = last_trusted
            self._anchor_mono_time = time.monotonic()
            self.clock_tampering_detected = True
            reason = f"Phát hiện đồng hồ hệ thống bị lùi {-drift} giây so với lần chạy trước (khởi động lại)"
            self.clock_tampering_events.append(
                {"ts": int(last_trusted), "system_wall_ts": int(now_wall), "expected_ts": int(last_trusted),
                 "drift_seconds": drift, "reason": reason}
            )
            self._record_f3_event(EventType.QUOTA_WARNING, "clock_tamper_detected", 0)
            if self.on_action:
                self.on_action("CLOCK_TAMPERED", "system_clock", reason)
            self._current_date = self._get_today_str()

        self._curfew_override_until = float(state.get("curfew_override_until", 0.0) or 0.0)
        self._unverified_days = {
            str(day): dict(saved)
            for day, saved in (state.get("unverified_days") or {}).items()
            if isinstance(saved, dict)
        }
        if state.get("date") != self._get_today_str():
            # Sang ngày mới: bộ đếm bắt đầu lại từ 0. Giờ hệ thống có thể đã bị chỉnh TỚI trước khi khởi động lại,
            # nên giữ bộ đếm cũ cho tới khi máy chủ xác nhận ngày thật (sync_trusted_time).
            if state.get("date"):
                self._unverified_days[str(state["date"])] = {
                    k: v for k, v in state.items() if k != "unverified_days"
                }
                for day in sorted(self._unverified_days)[:-7]:
                    del self._unverified_days[day]
            return False

        self.entertainment_seconds_used = float(state.get("entertainment_seconds_used", 0.0))
        self.study_seconds_used = float(state.get("study_seconds_used", 0.0))
        self.total_active_seconds = float(state.get("total_active_seconds", 0.0))
        self.extra_minutes_granted = int(state.get("extra_minutes_granted", 0))
        self.app_usage_seconds = {str(k): float(v) for k, v in (state.get("app_usage_seconds") or {}).items()}
        self.group_seconds_used = {str(k): float(v) for k, v in (state.get("group_seconds_used") or {}).items()}
        self._triggered_group_warnings = {str(x) for x in state.get("triggered_group_warnings", [])}
        self._triggered_budget_warnings = {int(x) for x in state.get("triggered_budget_warnings", [])}
        self._triggered_curfew_warnings = {int(x) for x in state.get("triggered_curfew_warnings", [])}
        return True

    def sync_trusted_time(self, server_ts: Any, tolerance_seconds: float = 120.0) -> bool:
        """
        Đối chiếu đồng hồ tin cậy với giờ máy chủ (nhận ở mỗi nhịp tim). Đồng hồ đơn điệu chỉ bảo vệ khi agent đang
        chạy, còn kiểm tra lúc khởi động chỉ thấy chỉnh LÙI. Bước này phát hiện cả trường hợp chỉnh TỚI rồi khởi động
        lại: lấy lại giờ thật và cộng trả bộ đếm của đúng ngày đó. Khi máy không liên lạc được máy chủ thì không kiểm
        được. Trả về True nếu đã phải chỉnh đồng hồ tin cậy.
        """
        if isinstance(server_ts, bool) or not isinstance(server_ts, (int, float)) or server_ts <= 0:
            return False
        drift = self.get_trusted_timestamp() - float(server_ts)
        pending, self._unverified_days = self._unverified_days, {}
        if abs(drift) <= tolerance_seconds:
            return False  # giờ đang đúng: các ngày cũ đã thật sự qua

        self._anchor_wall_time = float(server_ts)
        self._anchor_mono_time = time.monotonic()
        today = self._get_today_str()
        if today < self._current_date:
            # Trước đó agent tưởng đã sang ngày sau; quay về ngày thật nhưng KHÔNG xóa phần đã dùng
            self._current_date = today
        else:
            self._check_and_reset_if_new_day()
        if today in pending:
            self._merge_usage(pending[today])

        self.clock_tampering_detected = True
        reason = f"Đồng hồ trên máy lệch {int(round(drift))} giây so với giờ máy chủ"
        self.clock_tampering_events.append(
            {"ts": int(server_ts), "system_wall_ts": int(time.time()), "expected_ts": int(server_ts),
             "drift_seconds": int(round(drift)), "reason": reason}
        )
        self._record_f3_event(EventType.QUOTA_WARNING, "clock_tamper_detected", 0)
        if self.on_action:
            self.on_action("CLOCK_TAMPERED", "system_clock", reason)
        return True

    def _merge_usage(self, saved: Dict[str, Any]) -> None:
        """Cộng bộ đếm đã lưu của hôm nay vào phần dùng thêm từ lúc khởi động lại."""
        self.entertainment_seconds_used += float(saved.get("entertainment_seconds_used", 0.0))
        self.study_seconds_used += float(saved.get("study_seconds_used", 0.0))
        self.total_active_seconds += float(saved.get("total_active_seconds", 0.0))
        self.extra_minutes_granted += int(saved.get("extra_minutes_granted", 0))
        for attribute in ("app_usage_seconds", "group_seconds_used"):
            current = getattr(self, attribute)
            for key, value in (saved.get(attribute) or {}).items():
                current[str(key)] = current.get(str(key), 0.0) + float(value)
        self._triggered_group_warnings |= {str(x) for x in saved.get("triggered_group_warnings", [])}
        self._triggered_budget_warnings |= {int(x) for x in saved.get("triggered_budget_warnings", [])}
        self._triggered_curfew_warnings |= {int(x) for x in saved.get("triggered_curfew_warnings", [])}

    def close_session(self) -> None:
        """Ghi app_stop cho ứng dụng đang dùng (gọi khi agent dừng) để không mất thời lượng phiên cuối."""
        if self._current_active_app:
            self._record_f3_event(EventType.APP_STOP, self._current_active_app, self._session_seconds)
            self._current_active_app = None
            self._session_seconds = 0.0

    def get_trusted_timestamp(self, current_mono: Optional[float] = None) -> float:
        """
        Tính dấu thời gian thực tế dựa trên đồng hồ đơn điệu phần cứng (time.monotonic).
        Bất kể người dùng chỉnh lùi hay tiến đồng hồ Windows, giá trị này luôn trôi chuẩn xác (F1).
        """
        mono_now = current_mono if current_mono is not None else time.monotonic()
        mono_elapsed = max(0.0, mono_now - self._anchor_mono_time)
        return self._anchor_wall_time + mono_elapsed

    def get_trusted_now(self, current_mono: Optional[float] = None) -> datetime.datetime:
        """Giờ địa phương đáng tin cậy: không đổi khi trẻ chỉnh giờ hệ thống hoặc đổi múi giờ Windows (localclock)."""
        return localclock.local_datetime(self.get_trusted_timestamp(current_mono))

    def check_timezone_change(self) -> bool:
        """
        Múi giờ Windows khác múi giờ đã ghim lúc ghép đôi -> báo MỘT lần cho mỗi múi giờ lạ (như chỉnh đồng hồ).
        Giờ giới nghiêm, lịch tuần và ngày của hạn mức vẫn tính theo múi giờ đã ghim nên đổi múi giờ không có tác dụng.
        """
        pinned = localclock.get_pinned_offset_minutes()
        if pinned is None:
            return False
        current = localclock.system_offset_minutes()
        if current == pinned:
            self._reported_tz_offset = None
            return False
        if self._reported_tz_offset == current:
            return False
        self._reported_tz_offset = current
        reason = (
            f"Múi giờ Windows bị đổi sang {localclock.format_offset(current)}; OpenGuard Kids vẫn tính giờ theo "
            f"múi giờ lúc ghép đôi ({localclock.format_offset(pinned)})"
        )
        self.clock_tampering_detected = True
        self.clock_tampering_events.append(
            {"ts": int(self.get_trusted_timestamp()), "system_offset_minutes": current,
             "pinned_offset_minutes": pinned, "reason": reason}
        )
        self._record_f3_event(EventType.QUOTA_WARNING, "timezone_change_detected", 0)
        if self.on_action:
            self.on_action("CLOCK_TAMPERED", "system_timezone", reason)
        return True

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

        if abs(drift_seconds) <= tolerance_seconds:
            self._reported_clock_drift = None
        else:
            # Độ lệch giữ nguyên qua các chu kỳ tick là CÙNG một lần chỉnh giờ: chỉ báo lại khi nó thay đổi thêm
            already_reported = (
                self._reported_clock_drift is not None
                and abs(drift_seconds - self._reported_clock_drift) <= tolerance_seconds
            )
            if already_reported:
                return True
            self._reported_clock_drift = drift_seconds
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
            self.group_seconds_used.clear()
            self._triggered_group_warnings.clear()
            self._last_group_block_mono.clear()
            self.extra_minutes_granted = 0
            self.total_active_seconds = 0.0
            self._reset_grace()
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

    # --------------------------------------------------------------------------
    # NGÂN SÁCH THEO NHÓM ỨNG DỤNG (F1, AG-23)
    # --------------------------------------------------------------------------
    def get_budget_group(self, category: Any) -> Optional[str]:
        """Nhóm ngân sách áp dụng cho một nhóm ứng dụng (None nếu chính sách không đặt ngân sách cho nhóm đó)."""
        budgets = self.policy.app_budgets or {}
        name = category.value if hasattr(category, "value") else str(category)
        if name in budgets:
            return name
        fallback = BUDGET_FALLBACK.get(name)
        if fallback in budgets:
            return fallback
        return None

    def get_group_budget_minutes(self, group: str) -> Optional[int]:
        """Ngân sách (phút) của nhóm; None = không giới hạn."""
        value = (self.policy.app_budgets or {}).get(group)
        if value is None:
            return None
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return None

    def get_group_remaining_seconds(self, group: str) -> Optional[float]:
        """Số giây còn lại của nhóm (đã tính giờ phụ huynh thưởng thêm); None nếu nhóm không giới hạn."""
        minutes = self.get_group_budget_minutes(group)
        if minutes is None:
            return None
        allowed = (minutes + self.extra_minutes_granted) * 60.0
        return max(0.0, allowed - self.group_seconds_used.get(group, 0.0))

    def is_curfew_active(self, now: Optional[datetime.datetime] = None) -> bool:
        """
        Kiểm tra thời điểm hiện tại có đang trong khung giờ khóa / giới nghiêm hay không (F1 BẮT BUỘC):
        1. Kiểm tra ma trận lịch tuần 7x48 (độ phân giải 30 phút) nếu được cấu hình.
        2. Kiểm tra khung giờ giới nghiêm (hỗ trợ vắt qua nửa đêm, VD: 22:00 -> 06:00).
        """
        # Phụ huynh vừa cộng giờ trong khung khóa (so bằng đồng hồ tin cậy nên chỉnh giờ máy không kéo dài được)
        if self.get_trusted_timestamp() < self._curfew_override_until:
            return False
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
        override_left = self._curfew_override_until - self.get_trusted_timestamp()
        if override_left > 0:  # sắp hết giờ được cộng thêm: vẫn cảnh báo 10/5/1 phút trước khi khóa lại
            return int(-(-override_left // 60))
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
            now_ts = self.get_trusted_timestamp()
            if now_ts < self._curfew_override_until or self.is_curfew_active():
                self._curfew_override_until = max(now_ts, self._curfew_override_until) + minutes * 60
                self._triggered_curfew_warnings.clear()
            self.extra_minutes_granted += minutes
            self._reset_grace()
            # Reset một số cảnh báo để nếu còn thời gian thì cảnh báo lại khi sắp hết
            self._triggered_budget_warnings = {
                w for w in self._triggered_budget_warnings
                if self.get_remaining_entertainment_seconds() < w * 60
            }
            self._triggered_group_warnings = {
                k for k in self._triggered_group_warnings
                if (self.get_group_remaining_seconds(k.split(":")[0]) or 0.0) < int(k.split(":")[1]) * 60
            }
            self._record_f3_event(EventType.OVERRIDE_GRANTED, f"+{minutes}m", minutes * 60)

    def cancel_curfew_override(self) -> None:
        """Phụ huynh đổi lịch / giới nghiêm thì luật mới áp ngay, không còn hưởng giờ cộng trong khung cũ."""
        self._curfew_override_until = 0.0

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

        # Kết thúc tiến trình nếu được yêu cầu (và không phải tiến trình hệ thống).
        # Chỉ làm thật khi enable_real_actions=True (service); mặc định tắt để test/dev không giết tiến trình thật.
        if terminate and self.enable_real_actions and window.pid > 0 and window.category != AppCategory.SYSTEM:
            try:
                proc = psutil.Process(window.pid)
                proc.terminate()
            except Exception:
                pass

        # Hiển thị cửa sổ giải thích minh bạch theo NT4 (nếu bật UI popup trên máy thật)
        if self.enable_ui_popup:
            self._show_block_popup(subject_name, reason)

    def _friendly_reason(self, reason: str) -> Tuple[str, str]:
        """(lý do dễ hiểu, người đặt quy tắc) cho các mã lý do nội bộ."""
        owner = f"Phụ huynh (Chính sách {self.policy.policy_id})"
        if reason == "FOCUS_MODE" and self.focus is not None:
            return self.focus.describe_reason(), self.focus.owner_label()
        if reason == "APP_BUDGET_EXCEEDED":
            return "Nhóm ứng dụng này đã dùng hết thời gian được phép trong ngày.", owner
        return reason, owner

    def _show_block_popup(self, subject_name: str, reason: str) -> None:
        """
        Hộp thoại giải thích (NT4) chạy ở LUỒNG RIÊNG nên không làm đứng vòng đếm giờ, và chỉ mở một hộp tại một thời điểm.
        Trước đây hộp thoại chạy ngay trong vòng tick (chặn tới khi bấm OK) và bị tắt mặc định, nên trẻ không thấy giải thích.
        """
        if self._popup_open:
            return
        why, owner = self._friendly_reason(reason)
        title = "OpenGuard Kids - Vì sao ứng dụng bị hạn chế"
        message = (
            f"Ứng dụng '{subject_name}' tạm thời bị hạn chế.\n\n"
            f"• Lý do: {why}\n"
            f"• Người đặt quy tắc: {owner}\n\n"
            "Nếu con thấy chưa đúng, con có thể bấm 'Xin thêm giờ' hoặc gửi ý kiến cho Bố/Mẹ trong cửa sổ OpenGuard Kids."
        )

        def _run() -> None:
            try:
                if self._popup_fn is not None:
                    self._popup_fn(title, message)
                else:
                    # MB_ICONINFORMATION | MB_SETFOREGROUND | MB_TOPMOST: luôn nằm trên cùng, không bị cửa sổ khác che
                    ctypes.windll.user32.MessageBoxW(0, message, title, 0x00000040 | 0x00010000 | 0x00040000)
            except Exception:
                logger.exception("Không hiện được hộp thoại giải thích")
            finally:
                self._popup_open = False

        self._popup_open = True
        threading.Thread(target=_run, name="ogk-block-popup", daemon=True).start()

    def _terminate_if_real(self, window: WindowInfo) -> None:
        if self.enable_real_actions and window.pid > 0 and window.category != AppCategory.SYSTEM:
            try:
                psutil.Process(window.pid).terminate()
            except Exception:
                pass

    def _handle_policy_blocked_app(self, window: WindowInfo, subject: str, reason: str) -> None:
        """
        Ứng dụng nằm trong danh sách chặn của phụ huynh: LUÔN kết thúc (khi chạy thật) nhưng chỉ ghi sự kiện, thông báo và hộp
        thoại giải thích tối đa 1 lần / 30 giây cho mỗi ứng dụng. Trước đây mỗi chu kỳ 2 giây đều ghi sự kiện và thông báo
        (ở chế độ thử, ứng dụng không bị tắt nên lặp mãi, làm ngập hàng đợi).
        """
        now = time.monotonic()
        last = self._last_policy_block_mono.get(subject)
        if last is not None and (now - last) < 30.0:
            self._terminate_if_real(window)
            return
        self._last_policy_block_mono[subject] = now
        self.explain_and_block_app(window, reason, terminate=True)

    @property
    def active_grace_remaining_seconds(self) -> float:
        """Số giây ân hạn còn lại, CHỈ khi ân hạn đang chạy; ngoài ân hạn trả 0.

        `grace_period_remaining_seconds` luôn được nạp sẵn bằng độ dài ân hạn (60 giây) để dùng khi hết giờ,
        nên đọc thẳng nó sẽ báo nhầm "sắp khóa" ngay cả khi trẻ còn nguyên hạn mức.
        """
        return self.grace_period_remaining_seconds if self._grace_period_active else 0.0

    def tick(self, elapsed_seconds: float) -> Optional[WindowInfo]:
        """
        Được gọi tuần tự theo chu kỳ (mỗi 1 đến 5 giây) bởi vòng lặp nền của service:
        1. Kiểm tra gian lận đồng hồ hệ thống (Anti-Clock Tampering - F1).
        2. Kiểm tra trạng thái Idle (quá 5 phút) hoặc khóa màn hình (F1).
        3. Xác định tiến trình đang hoạt động và đối chiếu SHA-256 (F2).
        4. Tích lũy thời gian (mọi ứng dụng không phải SYSTEM; xem QUOTA_CATEGORIES) và cảnh báo 10, 5, 1 phút (NT1 & F1).
        5. Thực thi hạn chế: hết hạn mức -> ân hạn 60 giây rồi khóa máy; ngoài khung giờ -> khóa ngay (F1).
        """
        # 1. Phát hiện chỉnh đồng hồ hệ thống
        self.check_clock_tampering()
        self._check_and_reset_if_new_day()

        # 2. Nếu người dùng đang vắng mặt quá 5 phút (Idle) -> Tạm dừng đếm giờ (F1)
        if self.tracker.is_user_idle():
            self._note_inactive(elapsed_seconds)
            return None

        window = self.tracker.get_foreground_window_info()
        if not window or not window.is_valid():
            self._note_inactive(elapsed_seconds)
            return None
        self._note_active(elapsed_seconds)

        # Tên tiến trình chuẩn hóa (ưu tiên tên gốc từ SHA-256 nếu trẻ đổi tên file .exe - F2)
        pname = (window.canonical_name or window.process_name).lower()

        # Ghi nhận sự kiện chuyển đổi ứng dụng chuẩn F3 (app_start / app_stop).
        # app_stop mang thời lượng của PHIÊN vừa kết thúc (không phải tổng cộng dồn cả ngày).
        if pname != self._current_active_app:
            if self._current_active_app:
                self._record_f3_event(EventType.APP_STOP, self._current_active_app, self._session_seconds)
            self._current_active_app = pname
            self._session_seconds = 0.0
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
                note = self.tracker.classifier.parent_reason(canonical_blocked or pname)
                if note:
                    block_reason = f"{block_reason} Lời nhắn của Bố/Mẹ: {note}"
                self._handle_policy_blocked_app(window, canonical_blocked or pname, block_reason)
                return window

        # NC-6: giờ tập trung -> chặn ứng dụng giải trí / trò chơi / mạng xã hội (ứng dụng học tập, hệ thống, chưa phân loại vẫn dùng được)
        if (
            self.focus is not None
            and window.category in FOCUS_BLOCKED_CATEGORIES
            and self.focus.is_active()
        ):
            self._block_app_for_focus(window, pname)
            return window

        self._session_seconds += elapsed_seconds
        self.app_usage_seconds[pname] = self.app_usage_seconds.get(pname, 0.0) + elapsed_seconds

        category = window.category
        is_system = category == AppCategory.SYSTEM
        counts_toward_quota = category in QUOTA_CATEGORIES

        # 4. Tích lũy thời gian
        if not is_system:
            self.total_active_seconds += elapsed_seconds
        if category in (AppCategory.STUDY, AppCategory.EDUCATION):
            self.study_seconds_used += elapsed_seconds
        elif counts_toward_quota:
            self.entertainment_seconds_used += elapsed_seconds

        # Bộ đếm độc lập theo nhóm ngân sách (AG-23): chỉ nhóm của ứng dụng đang dùng bị trừ
        group = None if is_system else self.get_budget_group(category)
        group_rem_sec: Optional[float] = None
        if group is not None:
            self.group_seconds_used[group] = self.group_seconds_used.get(group, 0.0) + elapsed_seconds
            group_rem_sec = self.get_group_remaining_seconds(group)
            if group_rem_sec is not None:
                for threshold in sorted(self.policy.warning_thresholds, reverse=True):
                    key = f"{group}:{threshold}"
                    if group_rem_sec <= threshold * 60 and key not in self._triggered_group_warnings:
                        self._triggered_group_warnings.add(key)
                        self._record_f3_event(EventType.QUOTA_WARNING, f"{group.lower()}_remaining_{threshold}m",
                                              group_rem_sec)
                        if self.on_warning:
                            self.on_warning(threshold, "APP_BUDGET_LOW")

        rem_sec = self.get_remaining_entertainment_seconds()

        if counts_toward_quota:
            # --- CẢNH BÁO MINH BẠCH TRƯỚC 10, 5, 1 PHÚT (NT1 & F1) ---
            for threshold in sorted(self.policy.warning_thresholds, reverse=True):
                if rem_sec <= threshold * 60 and threshold not in self._triggered_budget_warnings:
                    self._triggered_budget_warnings.add(threshold)
                    self._record_f3_event(EventType.QUOTA_WARNING, f"remaining_{threshold}m", rem_sec)
                    if self.on_warning:
                        self.on_warning(threshold, "BUDGET_LOW")

        # --- CẢNH BÁO GIỜ GIỚI NGHIÊM / NGOÀI KHUNG GIỜ (NT1): áp dụng cho MỌI ứng dụng không phải SYSTEM ---
        if not is_system:
            min_to_curfew = self.get_minutes_until_curfew()
            if min_to_curfew is not None and min_to_curfew > 0:
                for threshold in self.policy.warning_thresholds:
                    if min_to_curfew <= threshold and threshold not in self._triggered_curfew_warnings:
                        self._triggered_curfew_warnings.add(threshold)
                        self._record_f3_event(EventType.QUOTA_WARNING, f"curfew_{threshold}m", min_to_curfew * 60)
                        if self.on_warning:
                            self.on_warning(threshold, "CURFEW_APPROACHING")

        # 5. THỰC THI CHÍNH SÁCH
        is_curfew = self.is_curfew_active()
        is_exhausted = counts_toward_quota and rem_sec <= 0
        is_group_exhausted = group_rem_sec is not None and group_rem_sec <= 0

        if is_curfew or is_exhausted or is_group_exhausted:
            if is_curfew:
                reason = "CURFEW"
            elif is_exhausted:
                reason = "TIME_LIMIT_EXCEEDED"
            else:
                reason = "APP_BUDGET_EXCEEDED"
            if reason == "CURFEW":
                # Ngoài khung giờ cho phép: khóa trong vài giây (đã có cảnh báo 10/5/1 phút trước đó) - không ân hạn.
                self._grace_period_active = True
                self.grace_period_remaining_seconds = 0.0
                self._grace_reason, self._grace_group = reason, None
            elif not self._grace_period_active and self.policy.grace_period_seconds > 0:
                # Hết hạn mức: ân hạn 60 giây để trẻ lưu bài (F1)
                self._grace_period_active = True
                self.grace_period_remaining_seconds = float(self.policy.grace_period_seconds)
                self._grace_reason = reason
                self._grace_group = group if reason == "APP_BUDGET_EXCEEDED" else None
            elif self._grace_period_active:
                self.grace_period_remaining_seconds = max(
                    0.0, self.grace_period_remaining_seconds - elapsed_seconds
                )
            self._enforce_limit(window, reason)
        elif self._grace_period_active and self._grace_violation_resolved(rem_sec):
            # Vi phạm đã hết thật (được gia hạn / hết giờ giới nghiêm / sang ngày mới) -> đặt lại trạng thái ân hạn.
            # Chỉ đổi sang ứng dụng không bị trừ giờ thì ân hạn TẠM DỪNG (giữ số giây còn lại), không đặt lại.
            self._reset_grace()

        return window

    def _reset_grace(self) -> None:
        self._grace_period_active = False
        self._grace_notified = False
        self.grace_period_remaining_seconds = float(self.policy.grace_period_seconds)
        self._grace_reason = None
        self._grace_group = None

    def _grace_violation_resolved(self, rem_sec: float) -> bool:
        """
        Vi phạm đã khiến ân hạn bắt đầu còn hay đã hết (gọi khi ứng dụng hiện tại không vi phạm gì).
        Hạn mức ngày đã hết thì KHÔNG bao giờ coi là hết vi phạm, kể cả khi lý do ghi nhận cuối là giờ giới nghiêm: trước
        đây hết giờ giới nghiêm lúc trẻ đang ở ứng dụng học tập thì ân hạn về lại 60 giây dù hạn mức đã hết.
        """
        if rem_sec <= 0:
            return False
        if self._grace_reason == "APP_BUDGET_EXCEEDED" and self._grace_group:
            remaining = self.get_group_remaining_seconds(self._grace_group)
            return remaining is None or remaining > 0
        return True

    # --------------------------------------------------------------------------
    # NC-4: NHẮC NGHỈ GIẢI LAO (thân thiện, không khóa)
    # --------------------------------------------------------------------------
    def _note_inactive(self, elapsed: float) -> None:
        self._inactive_gap_seconds += elapsed
        if self._inactive_gap_seconds >= max(1, self.policy.break_length_minutes) * 60:
            self._continuous_active_seconds = 0.0
            self._break_notified = False

    def _note_active(self, elapsed: float) -> None:
        self._inactive_gap_seconds = 0.0
        self._continuous_active_seconds += elapsed
        limit = int(self.policy.break_reminder_minutes or 0)
        if limit > 0 and not self._break_notified and self._continuous_active_seconds >= limit * 60:
            self._break_notified = True
            self._record_f3_event(EventType.QUOTA_WARNING, "break_reminder", self._continuous_active_seconds)
            if self.on_warning:
                self.on_warning(limit, "BREAK_REMINDER")

    # --------------------------------------------------------------------------
    # NC-6: CHẶN ỨNG DỤNG TRONG GIỜ TẬP TRUNG
    # --------------------------------------------------------------------------
    def _block_app_for_focus(self, window: WindowInfo, subject: str) -> None:
        """Ghi sự kiện + giải thích tối đa 1 lần / 30 giây / ứng dụng; luôn kết thúc ứng dụng (khi enforce)."""
        now = time.monotonic()
        last = self._last_focus_block_mono.get(subject)
        if last is not None and (now - last) < 30.0:
            if self.enable_real_actions and window.pid > 0:
                try:
                    psutil.Process(window.pid).terminate()
                except Exception:
                    pass
            return
        self._last_focus_block_mono[subject] = now
        self.explain_and_block_app(window, "FOCUS_MODE", terminate=True)

    def lock_workstation(self, reason: str = "LOCK", subject: str = "lock", record_event: bool = True) -> bool:
        """
        Khóa phiên đăng nhập của trẻ (LockWorkStation), có giãn cách `lock_cooldown_seconds` để không khóa liên tục.
        Trả về True nếu đã thực hiện lệnh khóa. Chỉ thực sự gọi Windows khi enable_real_actions=True
        (hoặc khi có lock_fn được truyền vào, dùng cho test).
        """
        now = time.monotonic()
        if self._last_lock_mono is not None and (now - self._last_lock_mono) < self.lock_cooldown_seconds:
            return False
        self._last_lock_mono = now

        fn = self._lock_fn or (_default_lock_workstation if self.enable_real_actions else None)
        locked = False
        if fn is not None:
            try:
                locked = bool(fn())
            except Exception:
                logger.exception("Không thể khóa máy (%s)", reason)
        if record_event:
            self._record_f3_event(EventType.LOCKED, subject, 0)
        if self.on_action:
            self.on_action("LOCKED", subject, reason)
        return locked

    def _block_app_for_group_budget(self, window: WindowInfo, subject: str) -> None:
        """Chặn (kết thúc) ứng dụng của nhóm đã hết ngân sách; ghi sự kiện blocked_app tối đa 1 lần/30 giây/ứng dụng."""
        now = time.monotonic()
        last = self._last_group_block_mono.get(subject)
        if last is not None and (now - last) < 30.0:
            if self.enable_real_actions and window.pid > 0:
                try:
                    psutil.Process(window.pid).terminate()
                except Exception:
                    pass
            return
        self._last_group_block_mono[subject] = now
        self.explain_and_block_app(window, "APP_BUDGET_EXCEEDED", terminate=True)

    def _enforce_limit(self, window: WindowInfo, reason: str) -> None:
        """
        Thực thi hạn chế khi hết giờ hoặc ngoài khung giờ cho phép (F1):
        - Trong khoảng ân hạn: chỉ thông báo MỘT lần (không thu nhỏ cửa sổ) để trẻ kịp lưu bài.
        - Hết ân hạn: ghi sự kiện LOCKED, KHÓA MÁY thật, và kết thúc ứng dụng giải trí/trò chơi (nếu bật).
        Tiến trình SYSTEM không bao giờ bị thu nhỏ/kết thúc (NT6); chỉ khi ngoài khung giờ thì vẫn khóa phiên.
        """
        is_system = window.category == AppCategory.SYSTEM
        if is_system and reason != "CURFEW":
            return

        subject = window.canonical_name or window.process_name.lower()

        if self.grace_period_remaining_seconds > 0:
            if not self._grace_notified:
                self._grace_notified = True
                if self.on_action:
                    self.on_action("ENFORCE", window.process_name, reason)
            return

        if reason == "APP_BUDGET_EXCEEDED":
            # Hết ngân sách của RIÊNG một nhóm (vd. trò chơi 45 phút): chỉ chặn ứng dụng thuộc nhóm đó,
            # KHÔNG khóa cả máy để các nhóm khác (vd. học tập không giới hạn) vẫn dùng được (AG-23).
            self._block_app_for_group_budget(window, subject)
            return

        # Hết ân hạn -> khóa máy (có giãn cách), rồi xử lý ứng dụng
        locked = self.lock_workstation(reason=reason, subject=subject)

        if not is_system and window.category in (AppCategory.ENTERTAINMENT, AppCategory.GAMES, AppCategory.SOCIAL):
            if self.enable_real_actions and window.pid > 0:
                try:
                    psutil.Process(window.pid).terminate()
                except Exception:
                    pass

        # Không khóa được (hệ điều hành khác / lỗi) -> dự phòng: thu nhỏ cửa sổ
        if not locked and self.enable_real_actions and not is_system:
            try:
                ctypes.windll.user32.ShowWindow(window.hwnd, 6)  # SW_MINIMIZE
            except Exception:
                pass
