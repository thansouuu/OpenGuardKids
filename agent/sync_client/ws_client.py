"""
Module: agent/sync_client/ws_client.py
Mục đích (AG-01, Mục 2.3 & F4): Máy khách WebSocket giữ kết nối liên tục tới OGK-Server
(`/ws/device/{device_id}`, token gửi qua header `Authorization: Bearer <access_token>` - không đặt trong URL vì
server/proxy ghi cả query string vào log) để nhận lệnh khẩn (LOCK_NOW, UNLOCK, ADD_TIME, SYNC_POLICY,
WIPE_LOCAL_CACHE, REQUEST_REJECTED) với độ trễ < 5 giây, thay vì chờ nhịp tim 60 giây.

- Tự nối lại với thời gian chờ tăng dần (1s, 2s, 4s ... tối đa 30s).
- Gửi `PING` định kỳ để giữ kết nối và phát hiện đứt mạng.
- Mỗi lần nối lại đều lấy access token mới nhất (đã được làm mới nếu sắp hết hạn).
- Nếu thiếu thư viện `websockets` thì tự tắt và log cảnh báo; agent vẫn nhận lệnh qua heartbeat 60 giây.
"""

import json
import logging
import ssl
import threading
from typing import Any, Callable, Dict, Optional
from urllib.parse import quote, urlparse

logger = logging.getLogger("ogk.agent.ws")

try:  # pragma: no cover - phụ thuộc môi trường cài đặt
    from websockets.sync.client import connect as _ws_connect

    HAS_WEBSOCKETS = True
except Exception:  # ImportError hoặc phiên bản websockets quá cũ chưa có API đồng bộ
    _ws_connect = None
    HAS_WEBSOCKETS = False


def build_ws_url(server_url: str, device_id: str, force_plain: bool = False) -> str:
    """http://host:8000 -> ws://host:8000/ws/device/{id} ; https -> wss (hoặc ws nếu force_plain). KHÔNG chứa token."""
    parsed = urlparse(server_url)
    scheme = "wss" if (parsed.scheme == "https" and not force_plain) else "ws"
    return f"{scheme}://{parsed.netloc}/ws/device/{quote(device_id, safe='')}"


class DeviceWebSocketClient:
    """Luồng nền duy trì kết nối WebSocket với server và chuyển mỗi lệnh nhận được cho `on_message`."""

    def __init__(
        self,
        server_url: str,
        get_credentials: Callable[[], Optional[Dict[str, Any]]],
        get_token: Callable[[], str],
        on_message: Callable[[Dict[str, Any]], None],
        ssl_context_factory: Optional[Callable[[], ssl.SSLContext]] = None,
        socket_factory: Optional[Callable[[str, int], Any]] = None,
        ping_interval: float = 20.0,
        max_backoff: float = 30.0,
    ):
        self.server_url = server_url.rstrip("/")
        self.get_credentials = get_credentials
        self.get_token = get_token
        self.on_message = on_message
        self.ssl_context_factory = ssl_context_factory
        # socket_factory(host, port) -> socket TLS ĐÃ xác thực + ghim chứng chỉ. Dùng nó thì kiểm tra diễn ra TRƯỚC
        # khi gửi bắt tay WebSocket (nên token không bao giờ tới máy chủ giả mạo).
        self.socket_factory = socket_factory
        self.ping_interval = ping_interval
        self.max_backoff = max_backoff

        self.connected: bool = False
        self.messages_received: int = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._ws = None

    # ------------------------------------------------------------------
    def start(self) -> bool:
        if not HAS_WEBSOCKETS:
            logger.warning("Thiếu thư viện 'websockets': lệnh khẩn chỉ nhận qua heartbeat 60 giây (pip install websockets).")
            return False
        if self._thread and self._thread.is_alive():
            return True
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="ogk-ws-client", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        ws = self._ws
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass
        if self._thread:
            self._thread.join(timeout=3.0)

    # ------------------------------------------------------------------
    def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            creds = None
            try:
                creds = self.get_credentials()
            except Exception:
                logger.exception("Không đọc được thông tin thiết bị")
            if not creds:
                # Chưa ghép đôi: chờ ngắn rồi thử lại để nối ngay sau khi ghép đôi xong
                self._stop.wait(1.0)
                continue

            try:
                token = self.get_token()
                kwargs: Dict[str, Any] = {
                    "open_timeout": 8,
                    "max_size": 1_048_576,
                    "additional_headers": {"Authorization": f"Bearer {token}"},
                }
                parsed = urlparse(self.server_url)
                if parsed.scheme == "https" and self.socket_factory is not None:
                    # TLS + ghim chứng chỉ làm trước trên socket riêng, rồi chạy WebSocket thường (ws://) trên socket đó
                    kwargs["sock"] = self.socket_factory(parsed.hostname or "127.0.0.1", parsed.port or 443)
                    url = build_ws_url(self.server_url, creds["device_id"], force_plain=True)
                else:
                    url = build_ws_url(self.server_url, creds["device_id"])
                    if url.startswith("wss://"):
                        kwargs["ssl"] = self.ssl_context_factory() if self.ssl_context_factory else ssl.create_default_context()
                with _ws_connect(url, **kwargs) as ws:
                    self._ws = ws
                    self.connected = True
                    backoff = 1.0
                    logger.info("WebSocket đã kết nối tới máy chủ (%s)", creds["device_id"])
                    self._session(ws)
            except Exception as exc:
                if not self._stop.is_set():
                    logger.warning("WebSocket gián đoạn: %s", exc)
            finally:
                self.connected = False
                self._ws = None

            if self._stop.is_set():
                break
            self._stop.wait(backoff)
            backoff = min(backoff * 2.0, self.max_backoff)

    def _session(self, ws) -> None:
        """Vòng nhận tin: PING định kỳ khi im lặng; chuyển mọi lệnh khác cho on_message."""
        while not self._stop.is_set():
            try:
                raw = ws.recv(timeout=self.ping_interval)
            except TimeoutError:
                ws.send(json.dumps({"type": "PING"}))
                continue
            try:
                msg = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if not isinstance(msg, dict) or msg.get("type") == "PONG":
                continue
            self.messages_received += 1
            try:
                self.on_message(msg)
            except Exception:
                logger.exception("Xử lý lệnh khẩn thất bại: %s", msg.get("type"))
