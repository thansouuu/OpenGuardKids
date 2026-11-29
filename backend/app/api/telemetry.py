"""
Module: routers/telemetry.py
Mục đích: Nhịp tim 60s, Thu thập sự kiện theo lô (chuẩn 7 trường F3, chống trùng)
          và Lệnh khẩn cấp qua WebSocket (< 5 giây) (Mục 2.3, F3, F4):
  - POST /api/v1/heartbeat                : Cập nhật trạng thái online, đối chiếu policy_version.
  - POST /api/v1/events/batch             : Lưu lô sự kiện 7 trường F3, chống trùng bằng idempotency_key.
  - POST /api/v1/commands/{child_id}/urgent: Ghi Audit Log và bắn lệnh khẩn (LOCK_NOW, UNLOCK, ADD_TIME)
                                            qua WebSocket xuống máy con trong < 5 giây.
  - WS   /ws/device/{device_id}           : Kênh WebSocket thời gian thực với OGK-Agent.
"""

import datetime
import json
import secrets
import time
from typing import Annotated, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.database import get_db, SessionLocal
from app.models import AuditLog, Device, Event, User
from app.api.policy import ensure_default_policy_for_child, policy_version_label
from app.schemas import (
    EventF3Item,
    HeartbeatRequest,
    HeartbeatResponse,
    UrgentCommandRequest,
)
from app.core.security import (
    authenticate_device_token,
    ensure_device_matches,
    get_current_device,
    get_current_parent,
    verify_child_ownership,
)
from app.services.notify import notify_from_event
from app.services.wipe import last_wipe_timestamp
from app.core.rate_limit import URGENT_LIMIT, rate_limit
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Telemetry, Heartbeat 60s & Urgent WebSocket (2.3, F3, F4)"])

# BE-03: giới hạn kích thước 1 lô sự kiện (hợp đồng giao thức); agent đẩy lặp đến khi hết hàng đợi
MAX_EVENTS_PER_BATCH = 500


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


@router.post("/api/v1/heartbeat", response_model=HeartbeatResponse)
def device_heartbeat(
    payload: HeartbeatRequest,
    db: Session = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    """
    OGK-Agent gọi định kỳ mỗi 60 giây (Mục 2.3), bắt buộc kèm `Authorization: Bearer <access_token>`:
    - Cập nhật trạng thái `is_online = True`, `last_heartbeat_at`, `policy_version_ack`,
      và số giây đã dùng Học tập / Giải trí trong ngày.
    - Đối chiếu `policy_version` của Agent với phiên bản mới nhất trên Server để báo `sync_policy_required`.
    - Trả kèm danh sách `pending_commands` nếu có lệnh khẩn được gửi khi WebSocket tạm ngắt.
    """
    ensure_device_matches(device, device_id=payload.device_id)

    device.is_online = True
    device.last_heartbeat_at = _utcnow()
    device.policy_version_ack = payload.policy_version
    device.entertainment_used_sec = payload.entertainment_used_sec
    device.study_used_sec = payload.study_used_sec
    device.enforcing = bool(payload.enforcing)

    policy = ensure_default_policy_for_child(db, device.child)
    db.commit()

    pending_cmds = ws_manager.pop_pending_commands(device.id)

    return HeartbeatResponse(
        server_time=int(time.time()),
        latest_policy_version=policy.version,
        sync_policy_required=(payload.policy_version < policy.version),
        pending_commands=pending_cmds,
        data_wiped_ts=last_wipe_timestamp(db, device.child_id),
    )


@router.post("/api/v1/events/batch", status_code=status.HTTP_201_CREATED)
def ingest_events_batch(
    events_batch: Annotated[List[EventF3Item], Body(max_length=MAX_EVENTS_PER_BATCH)],
    db: Session = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    """
    Nhận lô sự kiện chuẩn 7 trường mục F3 từ OGK-Agent (hỗ trợ đồng bộ lại sau khi mất mạng - Mục 2.3 & F3),
    bắt buộc kèm `Authorization: Bearer <access_token>` của thiết bị:
    - Mỗi sự kiện đã được `EventF3Item` kiểm tra nghiêm ngặt: chỉ gồm 7 trường chuẩn F3 + `idempotency_key`,
      cấm mọi trường ngoài luồng (`window_title`, `full_url`, ...), và tự động gọt `subject` về tên miền cấp 2.
    - Chống ghi trùng tuyệt đối bằng `idempotency_key` (bỏ qua nếu khóa đã tồn tại trong CSDL hoặc trùng trong lô).
    """
    if not events_batch:
        return {"inserted_count": 0, "skipped_duplicates_count": 0, "events": []}

    # BE-03: mọi sự kiện phải thuộc đúng thiết bị & hồ sơ trẻ trong token, không cho ghi vào hồ sơ trẻ khác
    for item in events_batch:
        ensure_device_matches(device, device_id=item.device_id, child_id=item.child_id)

    incoming_keys = list({item.idempotency_key for item in events_batch})
    existing_rows = (
        db.query(Event.idempotency_key)
        .filter(Event.idempotency_key.in_(incoming_keys))
        .all()
    )
    existing_key_set = {row[0] for row in existing_rows}

    wiped_ts = last_wipe_timestamp(db, device.child_id)
    seen_in_batch = set()
    inserted_events: List[Event] = []
    skipped_count = 0

    for item in events_batch:
        # F3: sự kiện xảy ra trước lần "Xóa toàn bộ dữ liệu" thì không nhận lại (vẫn báo thành công để agent bỏ đi)
        if wiped_ts is not None and item.ts < wiped_ts:
            skipped_count += 1
            continue
        if item.idempotency_key in existing_key_set or item.idempotency_key in seen_in_batch:
            skipped_count += 1
            continue

        seen_in_batch.add(item.idempotency_key)
        ev = Event(
            idempotency_key=item.idempotency_key,
            ts=item.ts,
            device_id=device.id,
            child_id=device.child_id,
            type=item.type,
            subject=item.subject,
            duration_sec=item.duration_sec,
            policy_id=item.policy_id,
        )
        db.add(ev)
        inserted_events.append(ev)
        notify_from_event(db, device, item.type, item.subject)  # NC-5: chỉnh đồng hồ, dừng agent, hết hạn ngoại tuyến

    if inserted_events:
        db.commit()

    return {
        "inserted_count": len(inserted_events),
        "skipped_duplicates_count": skipped_count,
        "events": [ev.to_f3_dict() for ev in inserted_events],
    }


@router.post("/api/v1/commands/{child_id}/urgent", dependencies=[Depends(rate_limit("urgent", URGENT_LIMIT))])
async def send_urgent_command(
    child_id: int,
    payload: UrgentCommandRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Phụ huynh bấm nút Lệnh khẩn cấp trên Dashboard (Khóa ngay `LOCK_NOW`, Mở khóa `UNLOCK`,
    Cộng thêm giờ `ADD_TIME`) - Mục 2.3 & F4:
    1. Kiểm tra chống IDOR (`child.parent_id == current_user.id`).
    2. Ghi vào bảng `audit_logs` kèm địa chỉ IP, giá trị cũ và giá trị mới.
    3. Nếu là `ADD_TIME`, đồng thời ghi sự kiện `override_granted` vào bảng `events`.
    4. Bắn tức thì qua kênh WebSocket `/ws/device/{device_id}` xuống máy con (< 5 giây).
    """
    child = verify_child_ownership(db, child_id, current_user)
    policy = ensure_default_policy_for_child(db, child)

    query = db.query(Device).filter(Device.child_id == child.id, Device.is_revoked == False)
    if payload.device_id:
        query = query.filter(Device.id == payload.device_id)
    target_devices = query.all()

    if not target_devices:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy thiết bị đang hoạt động nào của trẻ để nhận lệnh khẩn.",
        )

    client_ip = request.client.host if request.client else "127.0.0.1"
    audit_log = AuditLog(
        child_id=child.id,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        ip_address=client_ip,
        action=f"URGENT_{payload.type}",
        old_value_json=json.dumps({"state": "NORMAL"}, ensure_ascii=False),
        new_value_json=json.dumps({"command": payload.type, "payload": payload.payload}, ensure_ascii=False),
    )
    db.add(audit_log)

    # Nếu lệnh khẩn là cộng thêm giờ (ADD_TIME) hoặc khóa máy (LOCK_NOW), lưu sự kiện chuẩn F3 tương ứng
    now_ts = int(time.time())
    for dev in target_devices:
        if payload.type == "ADD_TIME":
            minutes = payload.payload["minutes"]  # đã kiểm tra 1..240 trong UrgentCommandRequest (BE-04)
            db.add(
                Event(
                    idempotency_key=f"urgent_addtime_{secrets.token_hex(8)}",
                    ts=now_ts,
                    device_id=dev.id,
                    child_id=child.id,
                    type="override_granted",
                    subject=f"+{minutes}m",
                    duration_sec=minutes * 60,
                    policy_id=policy_version_label(policy),
                )
            )
        elif payload.type == "LOCK_NOW":
            db.add(
                Event(
                    idempotency_key=f"urgent_lock_{secrets.token_hex(8)}",
                    ts=now_ts,
                    device_id=dev.id,
                    child_id=child.id,
                    type="locked",
                    subject="parent_urgent_lock",
                    duration_sec=0,
                    policy_id=policy_version_label(policy),
                )
            )

    db.commit()

    deliveries = []
    for dev in target_devices:
        result = await ws_manager.send_urgent_to_device(
            device_id=dev.id,
            command_type=payload.type,
            payload=payload.payload,
        )
        deliveries.append(result)

    return {
        "child_id": child.id,
        "command_type": payload.type,
        "audit_logged": True,
        "deliveries": deliveries,
    }


def _websocket_token(websocket: WebSocket) -> Optional[str]:
    """Lấy Access Token khi bắt tay WebSocket: ưu tiên header `Authorization: Bearer`, dự phòng `?token=`."""
    auth_header = websocket.headers.get("authorization", "")
    scheme, _, credentials = auth_header.partition(" ")
    if scheme.lower() == "bearer" and credentials.strip():
        return credentials.strip()
    return websocket.query_params.get("token")


@router.websocket("/ws/device/{device_id}")
async def websocket_device_endpoint(websocket: WebSocket, device_id: str):
    """
    Kênh WebSocket thời gian thực dành cho OGK-Agent (`/ws/device/{device_id}`).
    Đảm bảo mọi lệnh khẩn cấp (LOCK_NOW, UNLOCK, ADD_TIME, SYNC_POLICY, WIPE_LOCAL_CACHE)
    được đẩy tới máy con trong vòng chưa đầy 5 giây (Mục F4).

    BE-02: token được kiểm tra TRƯỚC `accept()`. Thiếu/sai token, thiết bị bị thu hồi, hoặc token của
    thiết bị khác -> từ chối bắt tay (client nhận HTTP 403), nên kẻ lạ không nghe được `SYNC_POLICY`
    và không chiếm được kết nối của agent thật. Token chỉ kiểm tra lúc kết nối; agent kết nối lại phải dùng
    Access Token mới (hạn 15 phút); thu hồi thiết bị sẽ chủ động đóng kết nối đang mở.

    Agent gửi token qua header `Authorization: Bearer <access_token>` khi bắt tay. `?token=` chỉ là
    phương án dự phòng cho trình duyệt (không đặt được header): uvicorn/proxy ghi cả query string vào log,
    nên token dạng này có thể lộ qua file log.
    """
    db = SessionLocal()
    try:
        try:
            dev = authenticate_device_token(db, _websocket_token(websocket))
            ensure_device_matches(dev, device_id=device_id)
        except HTTPException:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        # Đánh dấu thiết bị online khi mở kết nối WebSocket
        dev.is_online = True
        dev.last_heartbeat_at = _utcnow()
        db.commit()
    finally:
        db.close()

    await ws_manager.connect(device_id, websocket)

    try:
        while True:
            msg = await websocket.receive_json()
            if isinstance(msg, dict) and msg.get("type") == "PING":
                await websocket.send_json({"type": "PONG", "server_time": int(time.time())})
    except WebSocketDisconnect:
        ws_manager.disconnect(device_id, websocket)
    except Exception:
        ws_manager.disconnect(device_id, websocket)
