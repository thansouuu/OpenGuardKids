"""
Module: ws_manager.py
Mục đích: Quản lý kết nối WebSocket thời gian thực tới từng máy con (OGK-Agent)
          để đẩy lệnh khẩn cấp (LOCK_NOW, UNLOCK, ADD_TIME, WIPE_LOCAL_CACHE, SYNC_POLICY)
          với độ trễ < 5 giây theo tiêu chí nghiệm thu F4.
          Lệnh không gửi được qua WebSocket nằm trong hàng chờ ở CSDL (bảng `pending_commands`), trả về ở heartbeat 60s
          hoặc đẩy ngay khi máy con kết nối lại.
"""

import json
import secrets
import time
from typing import Any, Callable, Dict, List, Optional

from fastapi import WebSocket
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# BE-16: giới hạn hàng chờ mỗi thiết bị để không phình khi máy con offline lâu (bỏ lệnh CŨ nhất).
MAX_PENDING_COMMANDS_PER_DEVICE = 50
# D3: hàng chờ nay nằm trong CSDL nên còn sau khi máy chủ khởi động lại. Lệnh quá hạn này bị bỏ khi lấy ra:
# một lệnh "khóa ngay" từ nhiều ngày trước không còn đúng ý phụ huynh (agent offline quá 7 ngày cũng chuyển sang luật mặc định).
PENDING_COMMAND_TTL_SECONDS = 7 * 24 * 3600


def _default_session_factory() -> Session:
    from app.core.database import SessionLocal  # nạp muộn: tránh vòng import khi app khởi động

    return SessionLocal()


class DeviceWebSocketManager:
    """Quản lý ống kết nối WebSocket theo từng `device_id` và hàng chờ lệnh khẩn (lưu CSDL)."""

    def __init__(self, session_factory: Optional[Callable[[], Session]] = None) -> None:
        self.active_connections: Dict[str, WebSocket] = {}
        self._session_factory = session_factory or _default_session_factory

    async def connect(self, device_id: str, websocket: WebSocket) -> None:
        """Chấp nhận và lưu kết nối WebSocket của thiết bị `device_id`."""
        await websocket.accept()
        self.active_connections[device_id] = websocket

        # Nếu có lệnh khẩn đang chờ trong lúc thiết bị offline, đẩy xuống ngay khi kết nối
        queued = self.pop_pending_commands(device_id)
        for index, cmd in enumerate(queued):
            try:
                await websocket.send_json(cmd)
            except Exception:
                # Gửi lỗi giữa chừng: đưa lại lệnh này và các lệnh chưa gửi vào hàng chờ (giữ thứ tự)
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
        self.clear_pending_commands(device_id)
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
        Nếu thiết bị chưa mở WebSocket, lưu vào hàng chờ trong CSDL để trả về ở Heartbeat kế tiếp.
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
        """Thêm lệnh vào hàng chờ; vượt giới hạn thì bỏ lệnh CŨ nhất (lệnh mới phản ánh trạng thái mới nhất)."""
        from app.models import PendingCommand

        with self._session_factory() as db:
            db.add(PendingCommand(
                device_id=device_id,
                command_id=str(command.get("command_id", "")),
                command_type=str(command.get("type", "")),
                payload_json=json.dumps(command.get("payload") or {}, ensure_ascii=False),
                issued_at=int(command.get("issued_at") or time.time()),
            ))
            db.flush()
            surplus = (
                db.query(PendingCommand.id)
                .filter(PendingCommand.device_id == device_id)
                .order_by(PendingCommand.id.desc())
                .offset(MAX_PENDING_COMMANDS_PER_DEVICE)
                .all()
            )
            if surplus:
                db.query(PendingCommand).filter(PendingCommand.id.in_([row.id for row in surplus])).delete(
                    synchronize_session=False
                )
            db.commit()

    def pop_pending_commands(self, device_id: str) -> List[Dict[str, Any]]:
        """Lấy và xóa các lệnh đang chờ của `device_id` (heartbeat 60s hoặc lúc kết nối WebSocket), theo thứ tự xếp hàng."""
        try:
            return self._pop_pending_once(device_id)
        except OperationalError:
            # SQLite WAL: một giao dịch khác vừa ghi cùng lúc (heartbeat và WebSocket) -> thử lại một lần trên ảnh mới
            return self._pop_pending_once(device_id)

    def _pop_pending_once(self, device_id: str) -> List[Dict[str, Any]]:
        from app.models import PendingCommand

        oldest_allowed = int(time.time()) - PENDING_COMMAND_TTL_SECONDS
        commands: List[Dict[str, Any]] = []
        with self._session_factory() as db:
            rows = (
                db.query(PendingCommand)
                .filter(PendingCommand.device_id == device_id)
                .order_by(PendingCommand.id)
                .all()
            )
            for row in rows:
                # Xóa từng dòng và chỉ trả dòng mình thật sự xóa được: heartbeat và kết nối WebSocket chạy cùng lúc
                # thì mỗi lệnh chỉ được giao một lần.
                taken = db.query(PendingCommand).filter(PendingCommand.id == row.id).delete(synchronize_session=False)
                if not taken or row.issued_at < oldest_allowed:
                    continue
                try:
                    payload = json.loads(row.payload_json or "{}")
                except ValueError:
                    payload = {}
                commands.append({
                    "command_id": row.command_id,
                    "type": row.command_type,
                    "payload": payload,
                    "issued_at": row.issued_at,
                })
            db.commit()
        return commands

    def clear_pending_commands(self, device_id: str) -> None:
        """Bỏ mọi lệnh đang chờ của `device_id` (thiết bị bị thu hồi)."""
        from app.models import PendingCommand

        with self._session_factory() as db:
            db.query(PendingCommand).filter(PendingCommand.device_id == device_id).delete(synchronize_session=False)
            db.commit()


ws_manager = DeviceWebSocketManager()
