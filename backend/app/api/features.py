"""
Module: routers/features.py
Mục đích: Tính năng nâng cao theo hợp đồng API ở backend/readme.md mục 3.0.
  - NC-4 Nhắc nhở của phụ huynh:   POST/GET /api/v1/reminders/{child_id}, DELETE /api/v1/reminders/{child_id}/{id}
  - NC-7 Nhiệm vụ + thưởng giờ:     POST/GET /api/v1/tasks/{child_id}, DELETE .../{id}, POST .../{id}/review
  - NC-5 Thông báo cho phụ huynh:   GET /api/v1/notifications, POST .../{id}/read, POST .../read-all
  - Phía thiết bị (token thiết bị): GET /api/v1/device/reminders, GET /api/v1/device/tasks,
                                    POST /api/v1/device/tasks/{id}/claim, GET /api/v1/device/requests (mục 1.1)
Mọi endpoint của phụ huynh kiểm tra quyền sở hữu hồ sơ trẻ (chống IDOR); endpoint của thiết bị chỉ thấy dữ liệu
của đúng trẻ gắn với token.
"""

import datetime
import json
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AuditLog, Child, Device, Event, Notification, ParentMessage, Reminder, Task, UnlockRequest, User
from app.services.notify import create_notification
from app.api.policy import ensure_default_policy_for_child, policy_version_label
from app.schemas import MessageAck, MessageCreate, ReminderCreate, TaskClaim, TaskCreate, TaskReview
from app.core.security import get_current_device, get_current_parent, verify_child_ownership
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Tính năng nâng cao (NC-4, NC-5, NC-7)"])


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _iso(value):
    return value.isoformat() + "Z" if value else None


def _audit(db: Session, request: Request, child: Child, user: User, action: str, old: dict, new: dict) -> None:
    db.add(
        AuditLog(
            child_id=child.id,
            actor_id=user.id,
            actor_name=user.full_name,
            ip_address=request.client.host if request.client else "127.0.0.1",
            action=action,
            old_value_json=json.dumps(old, ensure_ascii=False),
            new_value_json=json.dumps(new, ensure_ascii=False),
        )
    )


async def _push_to_child_devices(db: Session, child_id: int, command_type: str, payload: dict) -> None:
    devices = db.query(Device).filter(Device.child_id == child_id, Device.is_revoked == False).all()  # noqa: E712
    for dev in devices:
        await ws_manager.send_urgent_to_device(device_id=dev.id, command_type=command_type, payload=payload)


# ------------------------------------------------------------------------------
# NC-4: NHẮC NHỞ
# ------------------------------------------------------------------------------
def _reminder_out(row: Reminder) -> dict:
    return {
        "id": row.id,
        "title": row.title,
        "due_at": _iso(row.due_at),
        "due_ts": int(row.due_at.replace(tzinfo=datetime.timezone.utc).timestamp()),
        "remind_before_minutes": json.loads(row.remind_before_json),
        "created_at": _iso(row.created_at),
    }


@router.post("/api/v1/reminders/{child_id}", status_code=status.HTTP_201_CREATED)
async def create_reminder(
    child_id: int,
    payload: ReminderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = Reminder(
        child_id=child.id,
        title=payload.title,
        due_at=_utcnow() + datetime.timedelta(minutes=payload.due_in_minutes),
        remind_before_json=json.dumps(payload.remind_before_minutes),
    )
    db.add(row)
    _audit(db, request, child, current_user, "CREATE_REMINDER", {}, {"title": payload.title, "due_in_minutes": payload.due_in_minutes})
    db.commit()
    db.refresh(row)
    await _push_to_child_devices(db, child.id, "SYNC_REMINDERS", {})
    return _reminder_out(row)


@router.get("/api/v1/reminders/{child_id}")
def list_reminders(child_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    child = verify_child_ownership(db, child_id, current_user)
    rows = (
        db.query(Reminder)
        .filter(Reminder.child_id == child.id, Reminder.due_at >= _utcnow())
        .order_by(Reminder.due_at.asc())
        .all()
    )
    return {"items": [_reminder_out(r) for r in rows]}


@router.delete("/api/v1/reminders/{child_id}/{reminder_id}")
async def delete_reminder(
    child_id: int,
    reminder_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = db.query(Reminder).filter(Reminder.id == reminder_id, Reminder.child_id == child.id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhắc nhở.")
    _audit(db, request, child, current_user, "DELETE_REMINDER", {"title": row.title}, {})
    db.delete(row)
    db.commit()
    await _push_to_child_devices(db, child.id, "SYNC_REMINDERS", {})
    return {"deleted": True}


@router.get("/api/v1/device/reminders")
def device_reminders(db: Session = Depends(get_db), device: Device = Depends(get_current_device)):
    rows = (
        db.query(Reminder)
        .filter(Reminder.child_id == device.child_id, Reminder.due_at >= _utcnow())
        .order_by(Reminder.due_at.asc())
        .all()
    )
    return {"items": [_reminder_out(r) for r in rows]}


# ------------------------------------------------------------------------------
# NC-7: NHIỆM VỤ + THƯỞNG GIỜ
# ------------------------------------------------------------------------------
def _task_out(row: Task) -> dict:
    return {
        "id": row.id,
        "title": row.title,
        "reward_minutes": row.reward_minutes,
        "status": row.status,
        "child_note": row.child_note or "",
        "parent_note": row.parent_note or "",
        "created_at": _iso(row.created_at),
        "claimed_at": _iso(row.claimed_at),
        "reviewed_at": _iso(row.reviewed_at),
    }


@router.post("/api/v1/tasks/{child_id}", status_code=status.HTTP_201_CREATED)
async def create_task(
    child_id: int,
    payload: TaskCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = Task(child_id=child.id, title=payload.title, reward_minutes=payload.reward_minutes, status="ASSIGNED")
    db.add(row)
    _audit(db, request, child, current_user, "CREATE_TASK", {}, {"title": payload.title, "reward_minutes": payload.reward_minutes})
    db.commit()
    db.refresh(row)
    await _push_to_child_devices(db, child.id, "SYNC_TASKS", {})
    return _task_out(row)


@router.get("/api/v1/tasks/{child_id}")
def list_tasks(child_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    child = verify_child_ownership(db, child_id, current_user)
    rows = db.query(Task).filter(Task.child_id == child.id).order_by(Task.created_at.desc(), Task.id.desc()).limit(100).all()
    return {"items": [_task_out(r) for r in rows]}


@router.delete("/api/v1/tasks/{child_id}/{task_id}")
async def delete_task(
    child_id: int,
    task_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = db.query(Task).filter(Task.id == task_id, Task.child_id == child.id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ.")
    _audit(db, request, child, current_user, "DELETE_TASK", {"title": row.title, "status": row.status}, {})
    db.delete(row)
    db.commit()
    await _push_to_child_devices(db, child.id, "SYNC_TASKS", {})
    return {"deleted": True}


@router.post("/api/v1/tasks/{child_id}/{task_id}/review")
async def review_task(
    child_id: int,
    task_id: int,
    payload: TaskReview,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = db.query(Task).filter(Task.id == task_id, Task.child_id == child.id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ.")

    # Giống BE-05: chỉ duyệt khi đang CLAIMED, bằng 1 câu UPDATE có điều kiện để bấm 2 lần không thưởng 2 lần
    claimed = (
        db.query(Task)
        .filter(Task.id == row.id, Task.status == "CLAIMED")
        .update(
            {Task.status: payload.status, Task.parent_note: payload.note, Task.reviewed_at: _utcnow()},
            synchronize_session=False,
        )
    )
    if claimed != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nhiệm vụ chưa được báo xong hoặc đã được duyệt.")

    _audit(
        db, request, child, current_user,
        "APPROVE_TASK" if payload.status == "APPROVED" else "REJECT_TASK",
        {"task_id": row.id, "status": "CLAIMED"},
        {"task_id": row.id, "status": payload.status, "subject": row.title, "note": payload.note},
    )
    target_device = row.claimed_device_id
    if payload.status == "APPROVED" and target_device:
        policy = ensure_default_policy_for_child(db, child)
        db.add(
            Event(
                idempotency_key=f"task_{row.id}_{secrets.token_hex(4)}",
                ts=int(time.time()),
                device_id=target_device,
                child_id=child.id,
                type="override_granted",
                subject=f"+{row.reward_minutes}m",
                duration_sec=row.reward_minutes * 60,
                policy_id=policy_version_label(policy),
            )
        )
    db.commit()

    if payload.status == "APPROVED":
        command = {"minutes": row.reward_minutes, "task_id": row.id, "parent_note": payload.note}
        if target_device:
            await ws_manager.send_urgent_to_device(device_id=target_device, command_type="ADD_TIME", payload=command)
        else:
            await _push_to_child_devices(db, child.id, "ADD_TIME", command)
    else:
        await _push_to_child_devices(db, child.id, "SYNC_TASKS", {})
    db.refresh(row)
    return _task_out(row)


@router.get("/api/v1/device/tasks")
def device_tasks(db: Session = Depends(get_db), device: Device = Depends(get_current_device)):
    rows = db.query(Task).filter(Task.child_id == device.child_id).order_by(Task.created_at.desc()).limit(100).all()
    return {"items": [_task_out(r) for r in rows]}


@router.post("/api/v1/device/tasks/{task_id}/claim")
def device_claim_task(
    task_id: int,
    payload: TaskClaim,
    db: Session = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    row = db.query(Task).filter(Task.id == task_id, Task.child_id == device.child_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhiệm vụ.")
    claimed = (
        db.query(Task)
        .filter(Task.id == row.id, Task.status == "ASSIGNED")
        .update(
            {
                Task.status: "CLAIMED",
                Task.child_note: payload.note.strip() or None,
                Task.claimed_at: _utcnow(),
                Task.claimed_device_id: device.id,
            },
            synchronize_session=False,
        )
    )
    if claimed != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nhiệm vụ này đã được báo xong trước đó.")
    create_notification(
        db, device.child, "TASK_CLAIMED", f"{device.child.child_name} báo đã xong nhiệm vụ: {row.title}", device_id=device.id
    )
    db.commit()
    db.refresh(row)
    return _task_out(row)


# ------------------------------------------------------------------------------
# LỜI NHẮN KHẨN: phụ huynh -> máy con (một chiều, chỉ chữ)
# ------------------------------------------------------------------------------
_REPLY_LABELS = {"READ": "đã đọc", "ON_IT": "sẽ làm ngay", "NEED_TALK": "cần nói chuyện với Bố/Mẹ"}


def _message_out(row: ParentMessage) -> dict:
    return {
        "id": row.id,
        "sender_name": row.sender_name,
        "text": row.text,
        "created_at": _iso(row.created_at),
        "created_ts": int(row.created_at.replace(tzinfo=datetime.timezone.utc).timestamp()),
        "delivered_at": _iso(row.delivered_at),
        "read_at": _iso(row.read_at),
        "reply_code": row.reply_code,
    }


@router.post("/api/v1/messages/{child_id}", status_code=status.HTTP_201_CREATED)
async def send_message(
    child_id: int,
    payload: MessageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    child = verify_child_ownership(db, child_id, current_user)
    row = ParentMessage(child_id=child.id, sender_name=current_user.full_name, text=payload.text)
    db.add(row)
    db.flush()
    # Trẻ xem được nhật ký này (NT5). Không chép nội dung vào nhật ký vì nhật ký không bị xóa theo dữ liệu của trẻ.
    _audit(db, request, child, current_user, "SEND_MESSAGE", {}, {"message_id": row.id})
    db.commit()
    db.refresh(row)
    # Chỉ gửi tín hiệu qua WebSocket; agent tự tải nội dung bằng token thiết bị. Máy đang tắt sẽ nhận ở nhịp tim sau.
    await _push_to_child_devices(db, child.id, "SYNC_MESSAGES", {})
    return _message_out(row)


@router.get("/api/v1/messages/{child_id}")
def list_messages(child_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    child = verify_child_ownership(db, child_id, current_user)
    rows = (
        db.query(ParentMessage)
        .filter(ParentMessage.child_id == child.id)
        .order_by(ParentMessage.created_at.desc(), ParentMessage.id.desc())
        .limit(20)
        .all()
    )
    return {"items": [_message_out(r) for r in rows]}


@router.get("/api/v1/device/messages")
def device_messages(db: Session = Depends(get_db), device: Device = Depends(get_current_device)):
    """Các lời nhắn CHƯA ĐỌC của đúng trẻ gắn với token thiết bị, cũ nhất trước."""
    rows = (
        db.query(ParentMessage)
        .filter(ParentMessage.child_id == device.child_id, ParentMessage.read_at.is_(None))
        .order_by(ParentMessage.created_at.asc(), ParentMessage.id.asc())
        .limit(20)
        .all()
    )
    now = _utcnow()
    for row in rows:
        if row.delivered_at is None:
            row.delivered_at = now
    db.commit()
    return {"items": [_message_out(r) for r in rows]}


@router.post("/api/v1/device/messages/{message_id}/ack")
def device_ack_message(
    message_id: int,
    payload: MessageAck,
    db: Session = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    row = (
        db.query(ParentMessage)
        .filter(ParentMessage.id == message_id, ParentMessage.child_id == device.child_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy lời nhắn.")
    updated = (
        db.query(ParentMessage)
        .filter(ParentMessage.id == row.id, ParentMessage.read_at.is_(None))
        .update(
            {ParentMessage.read_at: _utcnow(), ParentMessage.reply_code: payload.reply,
             ParentMessage.read_device_id: device.id},
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lời nhắn đã được xác nhận trước đó.")
    if payload.reply == "NEED_TALK":
        create_notification(
            db, device.child, "MESSAGE_REPLY",
            f"{device.child.child_name} {_REPLY_LABELS['NEED_TALK']} sau khi đọc lời nhắn.", device_id=device.id,
        )
    db.commit()
    db.refresh(row)
    return _message_out(row)


# ------------------------------------------------------------------------------
# Mục 1.1: kết quả duyệt yêu cầu cho agent đang ngoại tuyến lúc phụ huynh duyệt
# ------------------------------------------------------------------------------
@router.get("/api/v1/device/requests")
def device_requests(db: Session = Depends(get_db), device: Device = Depends(get_current_device)):
    rows = (
        db.query(UnlockRequest)
        .filter(UnlockRequest.device_id == device.id)
        .order_by(UnlockRequest.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "request_type": r.request_type,
                "subject": r.subject,
                "status": r.status,
                "parent_note": r.parent_response_note or "",
                "reviewed_at": _iso(r.reviewed_at),
            }
            for r in rows
        ]
    }


# ------------------------------------------------------------------------------
# NC-5: THÔNG BÁO CHO PHỤ HUYNH
# ------------------------------------------------------------------------------
@router.get("/api/v1/notifications")
def list_notifications(
    unread: int = Query(default=0, ge=0, le=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    query = db.query(Notification).filter(Notification.parent_id == current_user.id)
    if unread:
        query = query.filter(Notification.read_at.is_(None))
    rows = query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(50).all()
    unread_count = (
        db.query(Notification)
        .filter(Notification.parent_id == current_user.id, Notification.read_at.is_(None))
        .count()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "child_id": n.child_id,
                "kind": n.kind,
                "message": n.message,
                "created_at": _iso(n.created_at),
                "read": n.read_at is not None,
            }
            for n in rows
        ],
    }


@router.post("/api/v1/notifications/read-all")
def read_all_notifications(db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    count = (
        db.query(Notification)
        .filter(Notification.parent_id == current_user.id, Notification.read_at.is_(None))
        .update({Notification.read_at: _utcnow()}, synchronize_session=False)
    )
    db.commit()
    return {"marked": count}


@router.post("/api/v1/notifications/{notification_id}/read")
def read_notification(notification_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    row = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.parent_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thông báo.")
    if row.read_at is None:
        row.read_at = _utcnow()
        db.commit()
    return {"id": row.id, "read": True}
