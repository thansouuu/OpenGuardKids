"""
Module: notify.py
Mục đích: Sinh thông báo cho phụ huynh (NC-5) từ các điểm trong backend và quét thiết bị mất kết nối.

Chống lặp: tối đa 1 thông báo cho mỗi (thiết bị hoặc trẻ, loại) trong 1 giờ. Mỗi thông báo mới cũng được gửi thư
qua `app/services/mailer.py` (lab: chỉ ghi ra backend/outbox/).
"""

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.services.mailer import send_mail_background as send_mail  # gửi nền: SMTP chậm không được làm treo yêu cầu HTTP
from app.models import Child, Device, Notification, User

DEDUPE_WINDOW = datetime.timedelta(hours=1)
OFFLINE_AFTER = datetime.timedelta(minutes=10)

# subject của sự kiện quota_warning do agent gửi -> loại thông báo
EVENT_SUBJECT_KINDS = {
    "clock_tamper_detected": ("CLOCK_TAMPER", "Máy của {child} vừa bị chỉnh lùi đồng hồ hệ thống."),
    "timezone_change_detected": ("CLOCK_TAMPER", "Múi giờ trên máy của {child} vừa bị đổi. OpenGuard Kids vẫn tính giờ theo múi giờ lúc ghép đôi."),
    "agent_stopping": ("AGENT_STOPPED", "Phần mềm trên máy của {child} vừa bị dừng."),
    # NC-9: agent phát hiện trẻ lách luật chặn (mã nằm trong subject: bypass_<vpn|proxy|dns>)
    "bypass_vpn": ("BYPASS_VPN", "Máy của {child} đang bật VPN hoặc công cụ vượt chặn. Bộ lọc của OpenGuard Kids có thể bị vô hiệu."),
    "bypass_proxy": ("BYPASS_PROXY", "Máy của {child} vừa bật proxy hệ thống. Bộ lọc của OpenGuard Kids có thể bị vô hiệu."),
    "bypass_dns": ("BYPASS_DNS", "Máy của {child} vừa đổi máy chủ DNS ra khỏi bộ lọc của OpenGuard Kids."),
    "bypass_admin": ("CHILD_IS_ADMIN", "Tài khoản đang dùng trên máy của {child} có quyền quản trị (Administrators). Hãy chuyển sang tài khoản thường, nếu không trẻ có thể gỡ hoặc tắt OpenGuard Kids."),
    "offline_expired": ("POLICY_EXPIRED", "Máy của {child} mất kết nối quá lâu, đang dùng mức an toàn khi mất kết nối."),
}


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def create_notification(
    db: Session, child: Child, kind: str, message: str, device_id: Optional[str] = None
) -> Optional[Notification]:
    """Thêm thông báo cho phụ huynh của `child` (chưa commit). Trả None nếu trùng trong 1 giờ."""
    since = _utcnow() - DEDUPE_WINDOW
    query = db.query(Notification).filter(
        Notification.child_id == child.id, Notification.kind == kind, Notification.created_at >= since
    )
    query = query.filter(Notification.device_id == device_id) if device_id else query.filter(Notification.device_id.is_(None))
    if query.first():
        return None

    note = Notification(parent_id=child.parent_id, child_id=child.id, device_id=device_id, kind=kind, message=message[:300])
    db.add(note)
    # Phiên CSDL tắt autoflush: nếu không flush, câu kiểm tra trùng ở trên không thấy thông báo vừa thêm, nên một lô có
    # hai sự kiện cùng loại sinh hai thông báo và hai thư.
    db.flush()
    parent = db.query(User).filter(User.id == child.parent_id).first()
    if parent:
        send_mail(parent.email, "OpenGuard Kids: thông báo mới", message)
    return note


def notify_from_event(db: Session, device: Device, event_type: str, subject: str) -> None:
    """Sự kiện đặc biệt agent gửi trong lô (`quota_warning`) -> thông báo cho phụ huynh."""
    if event_type != "quota_warning" or subject not in EVENT_SUBJECT_KINDS:
        return
    kind, template = EVENT_SUBJECT_KINDS[subject]
    create_notification(db, device.child, kind, template.format(child=device.child.child_name), device_id=device.id)


def scan_offline_devices(db: Session) -> int:
    """Thiết bị từng trực tuyến mà không có heartbeat quá 10 phút -> đánh dấu ngoại tuyến + thông báo DEVICE_OFFLINE."""
    cutoff = _utcnow() - OFFLINE_AFTER
    stale = (
        db.query(Device)
        .filter(Device.is_online == True, Device.is_revoked == False, Device.last_heartbeat_at < cutoff)  # noqa: E712
        .all()
    )
    for device in stale:
        device.is_online = False
        create_notification(
            db,
            device.child,
            "DEVICE_OFFLINE",
            f"Máy {device.device_name} của {device.child.child_name} đã mất kết nối hơn 10 phút.",
            device_id=device.id,
        )
    db.commit()
    return len(stale)
