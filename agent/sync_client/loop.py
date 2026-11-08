"""
Module: sync_client/loop.py
Mục đích: Vòng lặp đồng bộ nền (heartbeat 60 giây) và WebSocket lệnh khẩn.
"""

import logging
import threading
import time

logger = logging.getLogger("ogk.agent.sync")


class LoopMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # 5. VÒNG LẶP ĐỒNG BỘ CHẠY NỀN (HEARTBEAT 60S)
    # --------------------------------------------------------------------------
    def _heartbeat_loop(self) -> None:
        while self._running:
            try:
                self.send_heartbeat()
                self.cache.purge_expired_events_90d()
            except Exception:
                logger.exception("Vòng heartbeat gặp lỗi (sẽ thử lại ở chu kỳ sau)")
            for _ in range(self.heartbeat_interval_sec):
                if not self._running:
                    break
                time.sleep(1.0)

    def start_background_sync(self) -> None:
        if self._running:
            return
        self._running = True
        self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self._hb_thread.start()
        if self._ws_client is not None:
            self._ws_client.start()

    def stop_background_sync(self) -> None:
        self._running = False
        if self._ws_client is not None:
            self._ws_client.stop()
        if self._hb_thread:
            self._hb_thread.join(timeout=2.0)

    @property
    def websocket_connected(self) -> bool:
        return bool(self._ws_client and self._ws_client.connected)
