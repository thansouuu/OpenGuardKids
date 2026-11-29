"""
Module: services/wipe.py
Mục đích: Mốc lần gần nhất phụ huynh bấm "Xóa toàn bộ dữ liệu của con tôi" (F3).

Lệnh WIPE_LOCAL_CACHE gửi tới máy đang ngoại tuyến nằm trong hàng chờ ở RAM, mất khi máy chủ khởi động lại. Mốc xóa
lấy từ nhật ký kiểm toán (lưu trong CSDL, không bị xóa theo dữ liệu), nên máy nào kết nối lại cũng biết phải xóa gì,
và máy chủ không nhận lại dữ liệu cũ.
"""

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import AuditLog


def last_wipe_timestamp(db: Session, child_id: int) -> Optional[int]:
    """Unix timestamp của lần xóa gần nhất, hoặc None nếu chưa từng xóa."""
    row = (
        db.query(AuditLog.timestamp)
        .filter(AuditLog.child_id == child_id, AuditLog.action == "WIPE_CHILD_DATA")
        .order_by(AuditLog.timestamp.desc())
        .first()
    )
    if not row:
        return None
    return int(row[0].replace(tzinfo=datetime.timezone.utc).timestamp())
