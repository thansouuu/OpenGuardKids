"""
Module: routers/reports.py
Mục đích: Tiếng nói của Trẻ (NT3), Báo cáo Minh bạch 2 chiều (F3 & NT5),
          Nhật ký Kiểm toán (Audit Log - F4 & NT5), và Quyền xóa dữ liệu (F3):
  - POST   /api/v1/requests                 : Trẻ gửi yêu cầu xin thêm giờ / báo chặn nhầm (NT3).
  - POST   /api/v1/requests/{id}/review     : Phụ huynh Duyệt / Từ chối kèm lời nhắn, bắn WS < 5s.
  - GET    /api/v1/reports/{child_id}/summary: Báo cáo Top 10 ứng dụng, Top 10 tên miền, biểu đồ
                                              dùng chung cho Phụ huynh & màn hình của Trẻ (NT5).
  - GET    /api/v1/audit/{child_id}         : Xem lịch sử thay đổi luật có phân trang (NT5).
  - DELETE /api/v1/children/{child_id}/data : Xóa sạch dữ liệu hoạt động của trẻ trên Server
                                              và gửi lệnh WIPE_LOCAL_CACHE xuống Agent (F3).
"""

import datetime
import json
import secrets
import time
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AuditLog, Child, Device, Event, Notification, ParentMessage, UnlockRequest, User, Reminder, Task
from app.services.notify import create_notification
from app.services.wipe import last_wipe_timestamp
from app.api.policy import (
    build_signable_policy_payload,
    ensure_default_policy_for_child,
    get_child_hmac_secret,
    policy_version_label,
    serialize_policy_response,
)
from app.schemas import (
    normalize_policy_domain,
    UnlockRequestCreate,
    UnlockRequestNote,
    UnlockRequestOut,
    UnlockRequestReview,
)
from app.core.security import (
    compute_policy_hmac,
    ensure_device_matches,
    get_current_device,
    get_current_parent,
    verify_child_ownership,
    verify_child_view_or_parent_access,
)
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Child Voice (NT3), Reports & Transparency (F3, NT5)"])


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


@router.post("/api/v1/requests", response_model=UnlockRequestOut, status_code=status.HTTP_201_CREATED)
def create_unlock_request(
    payload: UnlockRequestCreate,
    db: Session = Depends(get_db),
    device: Device = Depends(get_current_device),
):
    """
    Trẻ gửi yêu cầu xin thêm giờ (`TIME_EXTENSION`) hoặc báo trang học tập bị chặn nhầm (`UNBLOCK_DOMAIN`)
    từ giao diện OGK-Agent (Nguyên tắc NT3 - Quyền lên tiếng của trẻ), bắt buộc kèm Access Token thiết bị
    để không ai giả danh trẻ tạo yêu cầu:
    - Lưu vào bảng `unlock_requests` với trạng thái `PENDING`.
    - Đồng thời ghi 1 bản ghi sự kiện chuẩn F3 (`type="unlock_request"`) vào bảng `events`.
    """
    ensure_device_matches(device, device_id=payload.device_id, child_id=payload.child_id)

    wiped_ts = last_wipe_timestamp(db, device.child_id)
    if wiped_ts is not None and payload.created_ts is not None and payload.created_ts < wiped_ts:
        # F3: yêu cầu tạo trước lần xóa dữ liệu (gửi muộn từ máy ngoại tuyến) thì bỏ, báo 200 để agent không gửi lại
        return JSONResponse(status_code=status.HTTP_200_OK, content={"id": None, "status": "DISCARDED_AFTER_WIPE"})

    policy = ensure_default_policy_for_child(db, device.child)

    req_row = UnlockRequest(
        device_id=device.id,
        child_id=device.child_id,
        request_type=payload.request_type,
        subject=payload.subject,
        reason=payload.reason.strip(),
        status="PENDING",
    )
    db.add(req_row)

    # Ghi sự kiện unlock_request vào bảng events chuẩn 7 trường F3
    f3_event = Event(
        idempotency_key=f"req_{secrets.token_hex(8)}",
        ts=int(time.time()),
        device_id=device.id,
        child_id=device.child_id,
        type="unlock_request",
        subject=payload.subject,
        duration_sec=0,
        policy_id=policy_version_label(policy),
    )
    db.add(f3_event)
    label = "xin thêm giờ" if payload.request_type == "TIME_EXTENSION" else f"xin mở {payload.subject}"
    create_notification(
        db, device.child, "CHILD_REQUEST", f"{device.child.child_name} {label}: {payload.reason.strip()[:150]}",
        device_id=device.id,
    )
    db.commit()
    db.refresh(req_row)

    return UnlockRequestOut(
        id=req_row.id,
        device_id=req_row.device_id,
        child_id=req_row.child_id,
        request_type=req_row.request_type,
        subject=req_row.subject,
        reason=req_row.reason,
        status=req_row.status,
        parent_response_note=req_row.parent_response_note,
        created_at=req_row.created_at.isoformat() + "Z",
        reviewed_at=None,
    )


@router.post("/api/v1/requests/{request_id}/review")
async def review_unlock_request(
    request_id: int,
    payload: UnlockRequestReview,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Phụ huynh Duyệt (`APPROVED`) hoặc Từ chối (`REJECTED`) yêu cầu của trẻ (NT3 & F4):
    - Kiểm tra chống IDOR (`child.parent_id == current_user.id`).
    - Cập nhật trạng thái và lời nhắn phản hồi của cha mẹ (`parent_response_note`).
    - Ghi vào bảng `audit_logs`.
    - Nếu `APPROVED`:
      + Ghi sự kiện `override_granted` vào bảng `events`.
      + Nếu là `UNBLOCK_DOMAIN`: tự động thêm tên miền vào `custom_whitelist`, tăng `policy.version`,
        ký lại HMAC-SHA256 và đẩy xuống Agent.
      + Đẩy lệnh khẩn qua WebSocket xuống Agent trong vòng < 5 giây.
    """
    req_row = db.query(UnlockRequest).filter(UnlockRequest.id == request_id).first()
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy yêu cầu của trẻ.")
    if payload.status == "APPROVED" and req_row.request_type == "TIME_EXTENSION" and payload.extra_minutes < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Duyệt yêu cầu xin thêm giờ cần số phút cộng thêm từ 1 đến 240.",
        )

    child = verify_child_ownership(db, req_row.child_id, current_user)
    policy = ensure_default_policy_for_child(db, child)

    # BE-12: kiểm tra lại tên miền trước khi đưa vào whitelist (yêu cầu tạo trước bản sửa có thể chứa `*`)
    if payload.status == "APPROVED" and req_row.request_type == "UNBLOCK_DOMAIN":
        try:
            normalize_policy_domain(req_row.subject, allow_wildcard=False)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    # BE-05: chỉ xét duyệt yêu cầu đang PENDING, nếu không duyệt lại lần 2 sẽ cộng giờ / mở web thêm lần nữa.
    # Dùng 1 câu UPDATE có điều kiện thay vì `if req_row.status == "PENDING"`: khi Phụ huynh bấm "Duyệt" 2 lần
    # gần như cùng lúc, cả 2 request đều đọc thấy PENDING; còn UPDATE ... WHERE status='PENDING' thì SQLite
    # chỉ cho 1 request đổi được hàng, request kia nhận 0 hàng -> 409.
    old_status = "PENDING"
    claimed_rows = (
        db.query(UnlockRequest)
        .filter(UnlockRequest.id == req_row.id, UnlockRequest.status == "PENDING")
        .update(
            {
                UnlockRequest.status: payload.status,
                UnlockRequest.parent_response_note: payload.parent_response_note,
                UnlockRequest.reviewed_at: _utcnow(),
            },
            synchronize_session=False,
        )
    )
    if claimed_rows != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Yêu cầu này đã được xử lý trước đó, không thể duyệt hoặc từ chối lại.",
        )

    client_ip = request.client.host if request.client else "127.0.0.1"
    audit_log = AuditLog(
        child_id=child.id,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        ip_address=client_ip,
        action="APPROVE_REQUEST" if payload.status == "APPROVED" else "REJECT_REQUEST",
        old_value_json=json.dumps({"request_id": req_row.id, "status": old_status}, ensure_ascii=False),
        new_value_json=json.dumps(
            {
                "request_id": req_row.id,
                "status": payload.status,
                "request_type": req_row.request_type,
                "subject": req_row.subject,
                "note": payload.parent_response_note,
            },
            ensure_ascii=False,
        ),
    )
    db.add(audit_log)

    ws_delivery = None
    if payload.status == "APPROVED":
        duration_granted = payload.extra_minutes * 60 if req_row.request_type == "TIME_EXTENSION" else 0
        db.add(
            Event(
                idempotency_key=f"override_{req_row.id}_{secrets.token_hex(4)}",
                ts=int(time.time()),
                device_id=req_row.device_id,
                child_id=child.id,
                type="override_granted",
                subject=req_row.subject,
                duration_sec=duration_granted,
                policy_id=policy_version_label(policy),
            )
        )

        if req_row.request_type == "UNBLOCK_DOMAIN":
            whitelist = json.loads(policy.custom_whitelist_json)
            if req_row.subject not in whitelist:
                whitelist.append(req_row.subject)
                policy.custom_whitelist_json = json.dumps(whitelist)
                policy.version += 1
                secret_key = get_child_hmac_secret(db, child.id)
                policy.hmac_signature = compute_policy_hmac(build_signable_policy_payload(policy), secret_key)

            db.commit()
            secret_key = get_child_hmac_secret(db, child.id)
            ws_delivery = await ws_manager.send_urgent_to_device(
                device_id=req_row.device_id,
                command_type="SYNC_POLICY",
                payload={
                    "reason": "UNBLOCK_DOMAIN_APPROVED",
                    "domain": req_row.subject,
                    "parent_note": payload.parent_response_note,
                    "policy": serialize_policy_response(policy, secret_key),
                },
            )
        else:
            db.commit()
            ws_delivery = await ws_manager.send_urgent_to_device(
                device_id=req_row.device_id,
                command_type="ADD_TIME",
                payload={
                    "minutes": payload.extra_minutes,
                    "request_id": req_row.id,
                    "parent_note": payload.parent_response_note,
                },
            )
    else:
        db.commit()
        ws_delivery = await ws_manager.send_urgent_to_device(
            device_id=req_row.device_id,
            command_type="REQUEST_REJECTED",
            payload={
                "request_id": req_row.id,
                "parent_note": payload.parent_response_note,
            },
        )

    db.refresh(req_row)
    return {
        "request": {
            "id": req_row.id,
            "device_id": req_row.device_id,
            "child_id": req_row.child_id,
            "request_type": req_row.request_type,
            "subject": req_row.subject,
            "reason": req_row.reason,
            "status": req_row.status,
            "parent_response_note": req_row.parent_response_note,
            "reviewed_at": req_row.reviewed_at.isoformat() + "Z" if req_row.reviewed_at else None,
        },
        "ws_delivery": ws_delivery,
    }


@router.patch("/api/v1/requests/{request_id}/note")
def update_request_note(
    request_id: int,
    payload: UnlockRequestNote,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """Phụ huynh sửa lời nhắn của yêu cầu đã xử lý; máy trẻ nhận ở nhịp đồng bộ kế tiếp. Không đổi kết quả duyệt."""
    req_row = db.query(UnlockRequest).filter(UnlockRequest.id == request_id).first()
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy yêu cầu.")
    child = verify_child_ownership(db, req_row.child_id, current_user)
    if req_row.status == "PENDING":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Yêu cầu chưa được duyệt hoặc từ chối.")
    old_note = req_row.parent_response_note
    req_row.parent_response_note = payload.parent_response_note.strip()
    db.add(AuditLog(
        child_id=child.id,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        ip_address=request.client.host if request.client else "127.0.0.1",
        action="UPDATE_REQUEST_NOTE",
        old_value_json=json.dumps({"request_id": req_row.id, "note": old_note}, ensure_ascii=False),
        new_value_json=json.dumps({"request_id": req_row.id, "note": req_row.parent_response_note}, ensure_ascii=False),
    ))
    db.commit()
    return {"ok": True, "parent_response_note": req_row.parent_response_note}


@router.get("/api/v1/reports/{child_id}/summary")
def get_activity_summary(
    child_id: int,
    period: str = Query(default="day", pattern="^(day|week)$"),
    db: Session = Depends(get_db),
    child: Child = Depends(verify_child_view_or_parent_access),
):
    """
    Báo cáo tổng hợp hoạt động chuẩn Mục F3 & NT5 (Dùng chung cho cả Dashboard Phụ huynh
    và màn hình 'Hôm nay em đã dùng gì' của Trẻ):
    - Trả về tổng thời gian sử dụng theo Ngày (`day`) hoặc Tuần (`week`).
    - Top 10 ứng dụng (`top_10_apps`) chỉ gồm tên file `.exe` và số giây/phút (KHÔNG có `window_title`).
    - Top 10 tên miền (`top_10_domains`) chỉ gồm tên miền cấp 2 (KHÔNG có URL đầy đủ).
    - Thống kê số lần bị chặn (`blocked_apps_count`, `blocked_domains_count`).
    - Danh sách sự kiện gần nhất chuẩn đúng 7 trường F3 (`recent_events_f3`).
    - Danh sách các yêu cầu của trẻ (`unlock_requests`).
    - Chuỗi phút dùng máy theo ngày 7 ngày gần nhất (`daily_series`) và theo giờ hôm nay (`hourly_series`) để vẽ
      biểu đồ (mục 1.2).
    """
    return build_activity_summary(db, child, period)


def _usage_series(db: Session, child_id: int, now_ts: int) -> Dict[str, Any]:
    """Phút dùng ứng dụng theo từng ngày (7 ngày, giờ địa phương của server) và từng giờ của hôm nay."""
    today = datetime.datetime.fromtimestamp(now_ts).replace(hour=0, minute=0, second=0, microsecond=0)
    first_day = today - datetime.timedelta(days=6)
    rows = (
        db.query(Event.ts, Event.duration_sec)
        .filter(
            Event.child_id == child_id,
            Event.type.in_(("app_start", "app_stop")),
            Event.ts >= int(first_day.timestamp()),
        )
        .all()
    )
    days = [(first_day + datetime.timedelta(days=i)).date() for i in range(7)]
    daily = {d: 0 for d in days}
    hourly = [0] * 24
    for ts, duration in rows:
        moment = datetime.datetime.fromtimestamp(ts)
        if moment.date() in daily:
            daily[moment.date()] += duration
        if moment.date() == today.date():
            hourly[moment.hour] += duration
    return {
        "daily_series": [{"date": d.isoformat(), "minutes": round(daily[d] / 60.0, 1)} for d in days],
        "hourly_series": [{"hour": h, "minutes": round(sec / 60.0, 1)} for h, sec in enumerate(hourly)],
    }


# Sự kiện override_granted do SERVER ghi khi phụ huynh cho thêm giờ. Agent cũng báo một sự kiện override_granted riêng
# (khóa idempotency dạng UUID) khi nhận lệnh, nên chỉ đếm các khóa do server tạo để không cộng hai lần.
_SERVER_GRANT_KEY_PREFIXES = ("urgent_addtime_", "override_", "task_")


def extra_minutes_granted_today(db: Session, child_id: int, now_ts: Optional[int] = None) -> int:
    """Tổng số phút phụ huynh đã cho thêm TRONG HÔM NAY (giờ địa phương của server), cộng cả lệnh khẩn, duyệt yêu cầu và thưởng nhiệm vụ."""
    now_ts = int(time.time()) if now_ts is None else now_ts
    day_start = int(datetime.datetime.fromtimestamp(now_ts).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    rows = (
        db.query(Event.idempotency_key, Event.duration_sec)
        .filter(
            Event.child_id == child_id,
            Event.type == "override_granted",
            Event.ts >= day_start,
            Event.duration_sec > 0,
        )
        .all()
    )
    return sum(int(d) for key, d in rows if str(key).startswith(_SERVER_GRANT_KEY_PREFIXES)) // 60


def build_activity_summary(db: Session, child: Child, period: str) -> Dict[str, Any]:
    now_ts = int(time.time())
    # "Hôm nay" tính từ 0 giờ (giờ địa phương của server), "tuần" là 7 ngày lịch gần nhất kể cả hôm nay,
    # khớp với `daily_series` và với báo cáo trẻ xem trên máy (NT5).
    today_start = datetime.datetime.fromtimestamp(now_ts).replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff_ts = int((today_start - datetime.timedelta(days=0 if period == "day" else 6)).timestamp())

    events = (
        db.query(Event)
        .filter(Event.child_id == child.id, Event.ts >= cutoff_ts)
        .order_by(Event.ts.desc())
        .all()
    )

    app_durations: Dict[str, int] = defaultdict(int)
    domain_counts: Counter = Counter()
    blocked_apps_count = 0
    blocked_domains_count = 0
    total_active_seconds = 0

    for ev in events:
        if ev.type in ("app_start", "app_stop"):
            app_durations[ev.subject] += ev.duration_sec
            total_active_seconds += ev.duration_sec
        elif ev.type == "domain_query":
            domain_counts[ev.subject] += 1
        elif ev.type == "blocked_app":
            blocked_apps_count += 1
        elif ev.type == "blocked_domain":
            blocked_domains_count += 1
            domain_counts[ev.subject] += 1

    top_10_apps = [
        {
            "subject": app_name,
            "duration_sec": dur,
            "duration_minutes": round(dur / 60.0, 1),
        }
        for app_name, dur in sorted(app_durations.items(), key=lambda x: x[1], reverse=True)[:10]
    ]

    top_10_domains = [
        {
            "subject": dom,
            "queries": count,
        }
        for dom, count in domain_counts.most_common(10)
    ]

    requests_rows = (
        db.query(UnlockRequest)
        .filter(UnlockRequest.child_id == child.id)
        .order_by(UnlockRequest.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "child_id": child.id,
        "child_name": child.child_name,
        "period": period,
        "total_duration_sec": total_active_seconds,
        "total_duration_minutes": round(total_active_seconds / 60.0, 1),
        "extra_minutes_today": extra_minutes_granted_today(db, child.id, now_ts),
        **_usage_series(db, child.id, now_ts),
        "top_10_apps": top_10_apps,
        "top_10_domains": top_10_domains,
        "blocked_summary": {
            "blocked_apps_count": blocked_apps_count,
            "blocked_domains_count": blocked_domains_count,
            "total_blocked": blocked_apps_count + blocked_domains_count,
        },
        "recent_events_f3": [ev.to_f3_dict() for ev in events[:50]],
        "unlock_requests": [
            {
                "id": r.id,
                "device_id": r.device_id,
                "request_type": r.request_type,
                "subject": r.subject,
                "reason": r.reason,
                "status": r.status,
                "parent_response_note": r.parent_response_note,
                "created_at": r.created_at.isoformat() + "Z",
                "reviewed_at": r.reviewed_at.isoformat() + "Z" if r.reviewed_at else None,
            }
            for r in requests_rows
        ],
    }


@router.get("/api/v1/audit/{child_id}")
def get_audit_logs(
    child_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    child: Child = Depends(verify_child_view_or_parent_access),
):
    """
    Tra cứu Nhật ký kiểm toán (Audit Log) minh bạch hai chiều (Mục F4 & NT5 BẮT BUỘC):
    - Cả Phụ huynh và Trẻ (`child-view`) đều được quyền xem ai đã thay đổi quy tắc,
      vào lúc nào, từ địa chỉ IP nào, giá trị cũ và giá trị mới là gì.
    """
    total = db.query(AuditLog).filter(AuditLog.child_id == child.id).count()
    offset = (page - 1) * limit
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.child_id == child.id)
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = []
    for log in logs:
        try:
            old_val = json.loads(log.old_value_json)
        except Exception:
            old_val = log.old_value_json
        try:
            new_val = json.loads(log.new_value_json)
        except Exception:
            new_val = log.new_value_json

        items.append(
            {
                "id": log.id,
                "child_id": log.child_id,
                "actor_id": log.actor_id,
                "actor_name": log.actor_name,
                "ip_address": log.ip_address,
                "action": log.action,
                "old_value": old_val,
                "new_value": new_val,
                "timestamp": log.timestamp.isoformat() + "Z",
            }
        )

    return {
        "child_id": child.id,
        "page": page,
        "limit": limit,
        "total": total,
        "items": items,
    }


@router.delete("/api/v1/children/{child_id}/data")
async def wipe_child_data(
    child_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Nút 'Xóa toàn bộ dữ liệu của con tôi' (Mục F3 BẮT BUỘC):
    1. Kiểm tra quyền sở hữu của Phụ huynh (`verify_child_ownership`).
    2. Xóa toàn bộ bản ghi trong bảng `events` và `unlock_requests` của `child_id` trên Server.
    3. Ghi nhận thao tác vào `audit_logs`.
    4. Gửi lệnh `WIPE_LOCAL_CACHE` qua WebSocket xuống toàn bộ thiết bị của trẻ để xóa bộ đệm SQLite cục bộ.
    """
    child = verify_child_ownership(db, child_id, current_user)

    deleted_events = db.query(Event).filter(Event.child_id == child.id).delete(synchronize_session=False)
    deleted_requests = (
        db.query(UnlockRequest).filter(UnlockRequest.child_id == child.id).delete(synchronize_session=False)
    )
    db.query(Notification).filter(Notification.child_id == child.id).delete(synchronize_session=False)
    # Nhắc nhở và nhiệm vụ cũng là dữ liệu của trẻ (NC-4, NC-7)
    db.query(Reminder).filter(Reminder.child_id == child.id).delete(synchronize_session=False)
    db.query(Task).filter(Task.child_id == child.id).delete(synchronize_session=False)
    db.query(ParentMessage).filter(ParentMessage.child_id == child.id).delete(synchronize_session=False)

    client_ip = request.client.host if request.client else "127.0.0.1"
    db.add(
        AuditLog(
            child_id=child.id,
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            ip_address=client_ip,
            action="WIPE_CHILD_DATA",
            old_value_json=json.dumps(
                {"events_count": deleted_events, "unlock_requests_count": deleted_requests},
                ensure_ascii=False,
            ),
            new_value_json=json.dumps({"events_count": 0, "unlock_requests_count": 0}, ensure_ascii=False),
        )
    )
    db.commit()

    devices = db.query(Device).filter(Device.child_id == child.id, Device.is_revoked == False).all()
    ws_deliveries = []
    for dev in devices:
        res = await ws_manager.send_urgent_to_device(
            device_id=dev.id,
            command_type="WIPE_LOCAL_CACHE",
            payload={"child_id": child.id, "reason": "PARENT_REQUESTED_FULL_DATA_WIPE"},
        )
        ws_deliveries.append(res)

    return {
        "message": "Đã xóa toàn bộ dữ liệu hoạt động của trẻ trên máy chủ và phát lệnh xóa bộ đệm cục bộ xuống Agent.",
        "child_id": child.id,
        "deleted_events_count": deleted_events,
        "deleted_requests_count": deleted_requests,
        "agent_wipe_deliveries": ws_deliveries,
    }


# ------------------------------------------------------------------------------
# NC-3: XUẤT BÁO CÁO CSV (UTF-8 có BOM để Excel đọc đúng tiếng Việt)
# ------------------------------------------------------------------------------
def _csv_cell(value: Any) -> str:
    text = str(value)
    # Chống CSV injection: ô bắt đầu bằng = + - @ bị Excel hiểu là công thức
    if text[:1] in ("=", "+", "-", "@"):
        text = "'" + text
    if any(ch in text for ch in (",", '"', "\n")):
        text = '"' + text.replace('"', '""') + '"'
    return text


@router.get("/api/v1/reports/{child_id}/export")
def export_activity_report(
    child_id: int,
    period: str = Query(default="week", pattern="^(day|week)$"),
    format: str = Query(default="csv", pattern="^csv$"),
    db: Session = Depends(get_db),
    child: Child = Depends(verify_child_view_or_parent_access),
):
    """Báo cáo dạng CSV. Chỉ tên .exe, tên miền cấp hai và số phút (NT2): không URL đầy đủ, không tiêu đề cửa sổ."""
    summary = build_activity_summary(db, child, period)
    rows = [["muc", "ten", "gia_tri", "don_vi"]]
    rows.append(["tong_quan", "tong_thoi_gian", summary["total_duration_minutes"], "phut"])
    rows.append(["tong_quan", "so_lan_bi_chan", summary["blocked_summary"]["total_blocked"], "lan"])
    for item in summary["daily_series"]:
        rows.append(["theo_ngay", item["date"], item["minutes"], "phut"])
    for app in summary["top_10_apps"]:
        rows.append(["ung_dung", app["subject"], app["duration_minutes"], "phut"])
    for dom in summary["top_10_domains"]:
        rows.append(["ten_mien", dom["subject"], dom["queries"], "luot"])
    for req in summary["unlock_requests"]:
        rows.append(["yeu_cau", f"{req['request_type']}: {req['subject']}", req["status"], ""])

    body = "\ufeff" + "\r\n".join(",".join(_csv_cell(c) for c in row) for row in rows) + "\r\n"
    filename = f"ogk_bao_cao_{child.id}_{period}.csv"
    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ------------------------------------------------------------------------------
# NC-8: GỢI Ý CHÍNH SÁCH (thống kê đơn giản trên sự kiện đã có, không dùng AI)
# ------------------------------------------------------------------------------
@router.get("/api/v1/reports/{child_id}/suggestions")
def policy_suggestions(child_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_parent)):
    child = verify_child_ownership(db, child_id, current_user)
    policy = ensure_default_policy_for_child(db, child)
    now_ts = int(time.time())
    series = _usage_series(db, child.id, now_ts)["daily_series"]
    used = [d["minutes"] for d in series]
    if not any(used):
        return {"items": []}

    suggestions = []
    active_days = [m for m in used if m > 0]
    average = sum(active_days) / len(active_days)
    limit = policy.weekday_limit_minutes
    over_days = sum(1 for m in used if m > limit)

    if limit >= 30 and average < limit * 0.5:
        new_limit = max(15, int(round(average * 1.2 / 5.0)) * 5)
        suggestions.append({
            "id": "lower_weekday_limit",
            "text": f"Con thường dùng ít hơn nhiều so với hạn mức. Có thể giảm hạn mức ngày thường còn {new_limit} phút.",
            "evidence": f"Trung bình {average:.0f} phút/ngày trong {len(active_days)} ngày có dùng máy, hạn mức hiện tại {limit} phút.",
            "patch": {"weekday_limit_minutes": new_limit},
        })
    if over_days >= 3 and policy.break_reminder_minutes == 0:
        suggestions.append({
            "id": "enable_break_reminder",
            "text": "Con hay dùng quá hạn mức. Bật nhắc nghỉ 5 phút sau mỗi 45 phút dùng liên tục.",
            "evidence": f"{over_days}/7 ngày gần nhất vượt hạn mức {limit} phút.",
            "patch": {"break_reminder_minutes": 45, "break_length_minutes": 5},
        })

    late_cutoff = 21
    week_start = now_ts - 7 * 86400
    late_sec = sum(
        duration
        for ts, duration in db.query(Event.ts, Event.duration_sec)
        .filter(Event.child_id == child.id, Event.type.in_(("app_start", "app_stop")), Event.ts >= week_start)
        .all()
        if datetime.datetime.fromtimestamp(ts).hour >= late_cutoff
    )
    if late_sec >= 30 * 60 and policy.curfew_start > f"{late_cutoff:02d}:00":
        suggestions.append({
            "id": "earlier_curfew",
            "text": f"Con dùng máy khá nhiều sau {late_cutoff}:00. Có thể bắt đầu giờ giới nghiêm lúc {late_cutoff}:00.",
            "evidence": f"{late_sec // 60} phút dùng máy sau {late_cutoff}:00 trong 7 ngày, giới nghiêm hiện bắt đầu {policy.curfew_start}.",
            "patch": {"curfew_start": f"{late_cutoff:02d}:00"},
        })

    blocked = Counter(
        subject
        for (subject,) in db.query(Event.subject)
        .filter(Event.child_id == child.id, Event.type == "blocked_domain", Event.ts >= week_start)
        .all()
    )
    if blocked:
        domain, count = blocked.most_common(1)[0]
        if count >= 5:
            suggestions.append({
                "id": "review_blocked_domain",
                "text": f"Trang {domain} bị chặn nhiều lần. Hãy hỏi con xem có phải trang học tập bị chặn nhầm không.",
                "evidence": f"{count} lần bị chặn trong 7 ngày.",
                "patch": None,
            })
    return {"items": suggestions[:5]}

