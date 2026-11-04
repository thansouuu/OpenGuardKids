"""
Module: agent/features/reminders.py
NC-4: Hẹn giờ / nhắc nhở "còn N phút cho việc X" để trẻ tự chủ thời gian.
  - source PARENT: do phụ huynh tạo, đồng bộ từ server (trẻ chỉ đánh dấu "đã xong", không xóa được).
  - source CHILD : do trẻ tự đặt, CHỈ lưu trên máy này (tiêu đề là văn bản tự do; không gửi lên server,
                   không đi vào 7 trường sự kiện F3).
Nhắc nhở KHÔNG tính vào hạn mức và KHÔNG khóa máy: chỉ thông báo thân thiện ở các mốc trước hạn và lúc đến hạn.
"""

import time
from typing import Any, Callable, Dict, List, Optional

DEFAULT_THRESHOLDS = (10, 5, 1)
MAX_TITLE = 60
MAX_MINUTES = 1440


class ReminderManager:
    def __init__(self, cache: Any, notify: Optional[Callable[..., Any]] = None, clock: Callable[[], float] = time.time):
        self.cache = cache
        self.notify = notify
        self._clock = clock

    # -- tạo / hoàn thành --
    def add_child_reminder(self, title: Any, minutes: Any) -> Dict[str, Any]:
        clean = " ".join(str(title or "").split())[:MAX_TITLE]
        if not clean:
            raise ValueError("Hãy ghi việc cần nhắc.")
        try:
            mins = int(minutes)
        except (TypeError, ValueError):
            raise ValueError("Số phút không hợp lệ")
        if mins < 1 or mins > MAX_MINUTES:
            raise ValueError(f"Số phút phải từ 1 đến {MAX_MINUTES}")
        # Chỉ đặt các mốc nằm TRƯỚC hạn (nhắc "còn 10 phút" cho việc chỉ còn 5 phút là vô nghĩa)
        thresholds = [t for t in DEFAULT_THRESHOLDS if t < mins]
        rid = self.cache.add_reminder("CHILD", clean, int(self._clock() + mins * 60), thresholds)
        return self._decorate(self.cache.get_reminder(rid), self._clock())

    def finish(self, reminder_id: Any) -> bool:
        """Trẻ bấm 'Con đã xong'. Dùng được cho cả nhắc nhở của Bố/Mẹ (chỉ đánh dấu xong, không xóa trên server)."""
        try:
            rid = int(reminder_id)
        except (TypeError, ValueError):
            raise ValueError("Mã nhắc nhở không hợp lệ")
        row = self.cache.get_reminder(rid)
        if not row or row["status"] not in ("ACTIVE", "DUE"):
            return False
        self.cache.update_reminder(rid, status="DONE")
        return True

    # -- lập lịch (gọi mỗi chu kỳ tick) --
    def check(self, now: Optional[float] = None) -> List[Dict[str, Any]]:
        now = self._clock() if now is None else now
        fired_now: List[Dict[str, Any]] = []
        for row in self.cache.list_reminders(only_open=True):
            remaining = row["due_ts"] - now
            fired = set(row["fired"])
            changed = False
            # Mốc nhỏ nhất đã đạt được báo MỘT lần; các mốc lớn hơn bị bỏ qua nếu bỏ lỡ (máy ngủ)
            reached = [t for t in row["thresholds"] if 0 < remaining <= t * 60]
            todo = [t for t in reached if t not in fired]
            if todo:
                t = min(todo)
                fired.update(todo)
                changed = True
                self._notify(row, f"⏰ Còn {t} phút: {row['title']}", "Con chuẩn bị nhé, sắp đến giờ rồi!")
                fired_now.append({"id": row["id"], "kind": "BEFORE", "minutes": t})
            if remaining <= 0 and 0 not in fired:
                fired.add(0)
                self._notify(row, f"⏰ Đến giờ rồi: {row['title']}", "Con bấm 'Con đã xong' khi hoàn thành nhé.")
                fired_now.append({"id": row["id"], "kind": "DUE", "minutes": 0})
                self.cache.update_reminder(row["id"], status="DUE", fired=sorted(fired))
                continue
            if changed:
                self.cache.update_reminder(row["id"], fired=sorted(fired))
        return fired_now

    def _notify(self, row: Dict[str, Any], title: str, message: str) -> None:
        if self.notify is None:
            return
        prefix = "Bố/Mẹ nhắc. " if row["source"] == "PARENT" else ""
        try:
            self.notify(title=title, message=prefix + message, category="REMINDER_NT")
        except Exception:
            pass

    # -- hiển thị --
    @staticmethod
    def _decorate(row: Dict[str, Any], now: float) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "source": row["source"],
            "title": row["title"],
            "due_ts": row["due_ts"],
            "remaining_seconds": int(max(0, row["due_ts"] - now)),
            "status": row["status"],
            "local_only": row["source"] == "CHILD",
            "can_delete": False,
        }

    def snapshot(self, now: Optional[float] = None) -> List[Dict[str, Any]]:
        now = self._clock() if now is None else now
        return [self._decorate(r, now) for r in self.cache.list_reminders(only_open=False, limit=30)]

    def next_reminder(self, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        now = self._clock() if now is None else now
        open_rows = [r for r in self.cache.list_reminders(only_open=True) if r["due_ts"] > now]
        if not open_rows:
            return None
        row = min(open_rows, key=lambda r: r["due_ts"])
        return {"title": row["title"], "remaining_seconds": int(row["due_ts"] - now)}
