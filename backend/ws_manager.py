"""
Module: ws_manager.py
Mục đích: Quản lý kết nối WebSocket thời gian thực tới từng máy con (OGK-Agent)
          để đẩy lệnh khẩn cấp (LOCK_NOW, UNLOCK, ADD_TIME, WIPE_LOCAL_CACHE, SYNC_POLICY)
          với độ trễ < 5 giây theo tiêu chí nghiệm thu F4.
          Đồng thời duy trì hàng đợi lệnh dự phòng (pending_commands) cho nhịp tim Heartbeat 60s.
"""

import secrets
import time
from typing import Any, Dict, List, Optional
from fastapi import WebSocket

# BE-16: hàng đợi lệnh chờ nằm trong RAM (mất khi restart server; agent vẫn tự đồng bộ chính sách qua heartbeat
# nhờ `sync_policy_required`). Giới hạn mỗi thiết bị để không phình bộ nhớ khi máy con offline lâu.
MAX_PENDING_COMMANDS_PER_DEVICE = 50


class DeviceWebSocketManager:
    """Quản lý ống kết nối WebSocket theo từng `device_id` và hàng đợi lệnh khẩn."""

    def __init__(self) -> None:
        self.active_connections: Dict[str, WebSocket] = {}
        self.pending_commands: Dict[str, List[Dict[str, Any]]] = {}

    async def connect(self, device_id: str, websocket: WebSocket) -> None:
        """Chấp nhận và lưu kết nối WebSocket của thiết bị `device_id`."""
        await websocket.accept()
        self.active_connections[device_id] = websocket

        # Nếu có lệnh khẩn đang chờ trong lúc thiết bị offline, đẩy xuống ngay khi kết nối
        queued = self.pending_commands.pop(device_id, [])
        for index, cmd in enumerate(queued):
            try:
                await websocket.send_json(cmd)
            except Exception:
                # Gửi lỗi giữa chừng: đưa lại lệnh này và các lệnh chưa gửi vào hàng đợi (trước đây mất các lệnh sau)
                for unsent in queued[index:]:
                    self._queue_pending(device_id, unsent)
                break

    def disconnect(self, device_id: str, websocket: Optional[WebSocket] = None) -> None:
        """
        Gỡ kết nối WebSocket của thiết bị `device_id`.
        Truyền `websocket` khi kết nối cũ tự đóng: chỉ gỡ nếu nó VẪN là kết nối đang dùng. Trước đây agent kết nối
        lại thì vòng lặp của kết nối cũ kết thúc và gỡ luôn kết nối MỚI, lệnh khẩn phải chờ heartbeat (tới 60s).
        """
        if websocket is not None and self.active_connections.get(device_id) is not websocket:
            return
        self.active_connections.pop(device_id, None)

    async def close_device(self, device_id: str, code: int = 1008, reason: str = "") -> bool:
        """
        Chủ động đóng kết nối đang mở của `device_id` và bỏ các lệnh đang chờ (dùng khi Phụ huynh thu hồi thiết bị).
        Token chỉ được kiểm tra lúc kết nối (BE-02), nên thu hồi phải tự cắt kết nối cũ. Trả về True nếu có kết nối bị đóng.
        """
        ws = self.active_connections.pop(device_id, None)
        self.pending_commands.pop(device_id, None)
        if ws is None:
            return False
        try:
            await ws.close(code=code, reason=reason)
        except Exception:
            pass
        return True

    def is_connected(self, device_id: str) -> bool:
        return device_id in self.active_connections

    async def send_urgent_to_device(
        self,
        device_id: str,
        command_type: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Bắn lệnh khẩn cấp (LOCK_NOW, UNLOCK, ADD_TIME, WIPE_LOCAL_CACHE, SYNC_POLICY)
        xuống máy con qua WebSocket tức thì (< 5 giây).
        Nếu thiết bị chưa mở WebSocket, lưu vào hàng đợi `pending_commands` để trả về ở Heartbeat kế tiếp.
        """
        command_envelope = {
            "command_id": f"cmd_{secrets.token_hex(4)}",
            "type": command_type,
            "payload": payload,
            "issued_at": int(time.time()),
        }

        ws = self.active_connections.get(device_id)
        delivered_via_ws = False
        if ws is not None:
            try:
                await ws.send_json(command_envelope)
                delivered_via_ws = True
            except Exception:
                self.disconnect(device_id, ws)

        if not delivered_via_ws:
            self._queue_pending(device_id, command_envelope)

        return {
            **command_envelope,
            "device_id": device_id,
            "delivered_via_ws": delivered_via_ws,
        }

    def _queue_pending(self, device_id: str, command: Dict[str, Any]) -> None:
        """Thêm lệnh vào hàng đợi; vượt giới hạn thì bỏ lệnh CŨ nhất (lệnh mới phản ánh trạng thái mới nhất)."""
        queue = self.pending_commands.setdefault(device_id, [])
        queue.append(command)
        if len(queue) > MAX_PENDING_COMMANDS_PER_DEVICE:
            del queue[: len(queue) - MAX_PENDING_COMMANDS_PER_DEVICE]

    def pop_pending_commands(self, device_id: str) -> List[Dict[str, Any]]:
        """Lấy và xóa các lệnh đang chờ của `device_id` khi Agent gọi Heartbeat 60s."""
        return self.pending_commands.pop(device_id, [])


ws_manager = DeviceWebSocketManager()
