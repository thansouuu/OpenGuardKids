"""
Module: agent/local_cache/event_writer.py
Mục đích (AG-09): Bộ ghi sự kiện F3 nền, theo lô.

Trước đây mỗi truy vấn DNS (kể cả được phép) mở một kết nối SQLite, giải mã token rồi ghi một dòng NGAY TRONG
đường xử lý DNS -> độ trễ trung vị ~7,5 ms. Giờ `put()` chỉ thêm vào một hàng đợi trong RAM (vài micro-giây);
một luồng nền gom tối đa `batch_size` sự kiện mỗi `interval` giây và ghi trong MỘT giao dịch.

- `flush()` ghi đồng bộ mọi sự kiện đang chờ (gọi trước khi đẩy lô lên server, trước khi đọc báo cáo, khi dừng).
- `discard_pending()` bỏ các sự kiện chưa ghi (dùng khi phụ huynh bấm "Xóa toàn bộ dữ liệu của con tôi" - F3).
- Hàng đợi có trần (`max_pending`): quá tải thì bỏ sự kiện CŨ NHẤT và đếm vào `dropped`, không phình RAM.
"""

import logging
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, Optional, Tuple

logger = logging.getLogger("ogk.agent.events")


class AsyncEventWriter:
    def __init__(
        self,
        cache,
        identity_provider: Optional[Callable[[], Tuple[Optional[str], Optional[int]]]] = None,
        batch_size: int = 500,
        interval: float = 0.25,
        max_pending: int = 50_000,
    ):
        self.cache = cache
        self.identity_provider = identity_provider
        self.batch_size = batch_size
        self.interval = interval
        self.max_pending = max_pending

        self.dropped = 0
        self.written = 0
        self._queue: Deque[Dict[str, Any]] = deque()
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    def put(
        self,
        event_type: str,
        subject: str,
        duration_sec: float = 0,
        policy_id: str = "policy_default_v1",
        ts: Optional[int] = None,
    ) -> None:
        item = {
            "event_type": event_type,
            "subject": subject,
            "duration_sec": duration_sec,
            "policy_id": policy_id,
            "ts": int(ts if ts is not None else time.time()),
        }
        with self._lock:
            if len(self._queue) >= self.max_pending:
                self._queue.popleft()
                self.dropped += 1
            self._queue.append(item)

    @property
    def pending(self) -> int:
        with self._lock:
            return len(self._queue)

    def discard_pending(self) -> int:
        with self._lock:
            n = len(self._queue)
            self._queue.clear()
            return n

    # ------------------------------------------------------------------
    def flush(self) -> int:
        """Ghi đồng bộ mọi sự kiện đang chờ. An toàn khi gọi từ nhiều luồng."""
        total = 0
        with self._write_lock:
            while True:
                with self._lock:
                    batch = [self._queue.popleft() for _ in range(min(self.batch_size, len(self._queue)))]
                if not batch:
                    break
                device_id, child_id = (None, None)
                if self.identity_provider:
                    try:
                        device_id, child_id = self.identity_provider()
                    except Exception:
                        device_id, child_id = (None, None)
                try:
                    total += self.cache.enqueue_f3_events_batch(batch, device_id, child_id)
                except Exception:
                    logger.exception("Ghi lô %d sự kiện thất bại", len(batch))
        self.written += total
        return total

    def _run(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(self.interval)
            self._wake.clear()
            try:
                self.flush()
            except Exception:
                logger.exception("Bộ ghi sự kiện gặp lỗi")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="ogk-event-writer", daemon=True)
        self._thread.start()

    def stop(self, flush: bool = True) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=3.0)
        if flush:
            self.flush()
