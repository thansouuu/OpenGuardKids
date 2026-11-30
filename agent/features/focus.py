"""
Module: agent/features/focus.py
NC-6: Chế độ tập trung (focus). Trong một phiên tập trung:
  - ứng dụng giải trí / trò chơi / mạng xã hội bị chặn kèm lý do rõ ràng (NT4);
  - DNS chặn nhóm entertainment / social / games (danh sách miễn trừ NT6 vẫn được ưu tiên);
  - ứng dụng học tập và ứng dụng chưa phân loại (trình duyệt...) vẫn dùng bình thường.
Phiên do Bố/Mẹ bắt đầu thì trẻ KHÔNG tự dừng được; phiên do trẻ tự bắt đầu thì trẻ dừng được.
Trạng thái được lưu (bảng kv_store) để sống qua khởi động lại agent.
"""

import threading
import time
from typing import Any, Callable, Dict, Optional

from process_monitor import localclock

PARENT = "PARENT"
CHILD = "CHILD"
MAX_PARENT_MINUTES = 240
MAX_CHILD_MINUTES = 120
_KV_KEY = "focus_session"


class FocusSession:
    def __init__(self, cache: Optional[Any] = None, clock: Callable[[], float] = time.time):
        self._cache = cache
        self._clock = clock
        self._lock = threading.RLock()
        self.active = False
        self.ends_ts = 0
        self.started_ts = 0
        self.started_by = ""
        self.reason = ""
        self._ended: Optional[Dict[str, Any]] = None  # phiên vừa kết thúc, chờ poll_end() lấy một lần
        self._load()

    # -- lưu / khôi phục --
    def _load(self) -> None:
        if self._cache is None:
            return
        try:
            data = self._cache.kv_get(_KV_KEY)
        except Exception:
            return
        if isinstance(data, dict) and int(data.get("ends_ts", 0)) > self._clock() and data.get("started_by") in (PARENT, CHILD):
            self.active = True
            self.ends_ts = int(data["ends_ts"])
            self.started_ts = int(data.get("started_ts", 0))
            self.started_by = data["started_by"]
            self.reason = str(data.get("reason", ""))

    def _save(self) -> None:
        if self._cache is None:
            return
        try:
            payload = (
                {"ends_ts": self.ends_ts, "started_ts": self.started_ts, "started_by": self.started_by, "reason": self.reason}
                if self.active
                else None
            )
            self._cache.kv_set(_KV_KEY, payload)
        except Exception:
            pass

    # -- điều khiển --
    def start(self, minutes: Any, started_by: str, reason: str = "") -> Dict[str, Any]:
        if started_by not in (PARENT, CHILD):
            raise ValueError("started_by phải là PARENT hoặc CHILD")
        try:
            mins = int(minutes)
        except (TypeError, ValueError):
            raise ValueError("Số phút không hợp lệ")
        limit = MAX_PARENT_MINUTES if started_by == PARENT else MAX_CHILD_MINUTES
        if mins < 1 or mins > limit:
            raise ValueError(f"Số phút phải từ 1 đến {limit}")
        with self._lock:
            now = self._clock()
            if self._is_active_locked(now) and self.started_by == PARENT and started_by == CHILD:
                raise PermissionError("Bố/Mẹ đang đặt giờ tập trung, con chưa thay đổi được nhé.")
            self.active = True
            self.started_by = started_by
            self.started_ts = int(now)
            self.ends_ts = int(now + mins * 60)
            self.reason = (reason or "").strip()[:120]
            self._ended = None
            self._save()
            return self.snapshot(now)

    def stop(self, by: str) -> bool:
        """Dừng sớm. Trẻ chỉ dừng được phiên do chính trẻ bắt đầu."""
        with self._lock:
            now = self._clock()
            if not self._is_active_locked(now):
                return False
            if by == CHILD and self.started_by == PARENT:
                raise PermissionError("Giờ tập trung do Bố/Mẹ đặt, con chưa dừng được nhé.")
            self._finish_locked(now, early=True)
            return True

    def _finish_locked(self, now: float, early: bool) -> None:
        self._ended = {"started_by": self.started_by, "duration_sec": int(max(0, now - self.started_ts)), "early": early}
        self.active = False
        self._save()

    def _is_active_locked(self, now: float) -> bool:
        if self.active and now >= self.ends_ts:
            self._finish_locked(now, early=False)
        return self.active

    # -- truy vấn --
    def is_active(self, now: Optional[float] = None) -> bool:
        with self._lock:
            return self._is_active_locked(self._clock() if now is None else now)

    def poll_end(self, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Trả thông tin phiên vừa kết thúc ĐÚNG MỘT lần (để thông báo + ghi sự kiện), hoặc None."""
        with self._lock:
            self._is_active_locked(self._clock() if now is None else now)
            ended, self._ended = self._ended, None
            return ended

    def describe_reason(self) -> str:
        """Câu giải thích khi chặn (NT4): nêu giờ kết thúc và AI đặt luật."""
        with self._lock:
            who = "Bố/Mẹ" if self.started_by == PARENT else "con"
            end = localclock.strftime_local("%H:%M", self.ends_ts) if self.ends_ts else "--:--"
            extra = f" ({self.reason})" if self.reason else ""
            return f"Đang giờ tập trung đến {end}, do {who} đặt{extra}"

    def owner_label(self) -> str:
        return "Phụ huynh" if self.started_by == PARENT else "Con (tự đặt giờ tập trung)"

    def snapshot(self, now: Optional[float] = None) -> Dict[str, Any]:
        with self._lock:
            now = self._clock() if now is None else now
            active = self._is_active_locked(now)
            return {
                "active": active,
                "ends_ts": self.ends_ts if active else 0,
                "remaining_seconds": int(max(0, self.ends_ts - now)) if active else 0,
                "started_by": self.started_by if active else "",
                "reason": self.reason if active else "",
            }
