"""
Module: app/workers.py
Mục đích: Các tác vụ nền của OGK-Server (chạy trong vòng đời `lifespan` của ứng dụng):
  - Dọn dữ liệu quá hạn 90 ngày (Mục F3 BẮT BUỘC): sự kiện, thông báo, token đặt lại mật khẩu hết hạn.
  - Quét thiết bị mất kết nối (NC-5): không có heartbeat quá 10 phút -> ngoại tuyến + thông báo phụ huynh.
Mỗi tác vụ tách thành hàm "chạy một lượt" (dễ kiểm thử) và vòng lặp asyncio mỏng bọc bên ngoài.
"""

import asyncio
import datetime
import logging
import time
from typing import Optional

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models import Event, Notification, ParentMessage, PasswordReset
from app.services.notify import scan_offline_devices

logger = logging.getLogger("ogk.server")

RETENTION_DAYS = 90
RETENTION_SECONDS = RETENTION_DAYS * 86400
RETENTION_INTERVAL_SECONDS = 6 * 3600
OFFLINE_SCAN_INTERVAL_SECONDS = 60


def purge_expired_events_90d(db: Optional[Session] = None) -> int:
    """
    Tự động xóa các bản ghi trong bảng `events` có `ts < now - 90 ngày` (Mục F3 BẮT BUỘC).
    Trả về số lượng bản ghi đã được dọn dẹp.
    """
    own_session = False
    if db is None:
        db = SessionLocal()
        own_session = True
    try:
        cutoff_ts = int(time.time()) - RETENTION_SECONDS
        deleted_count = (
            db.query(Event)
            .filter(Event.ts < cutoff_ts)
            .delete(synchronize_session=False)
        )
        # Thông báo (NC-5) giữ cùng thời hạn 90 ngày; token đặt lại mật khẩu đã hết hạn thì xóa luôn (NC-11a)
        cutoff_dt = datetime.datetime.fromtimestamp(cutoff_ts, datetime.timezone.utc).replace(tzinfo=None)
        db.query(Notification).filter(Notification.created_at < cutoff_dt).delete(synchronize_session=False)
        db.query(ParentMessage).filter(ParentMessage.created_at < cutoff_dt).delete(synchronize_session=False)
        now_dt = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        db.query(PasswordReset).filter(PasswordReset.expires_at < now_dt).delete(synchronize_session=False)
        db.commit()
        return deleted_count
    finally:
        if own_session:
            db.close()


def run_retention_once() -> bool:
    """
    Chạy 1 lượt dọn dữ liệu 90 ngày. BE-17: trước đây lỗi bị nuốt bằng `except: pass`, dữ liệu quá hạn có thể
    nằm lại mãi (vi phạm F3) mà không ai biết; nay ghi log lỗi kèm stack trace và trả về False.
    """
    try:
        deleted = purge_expired_events_90d()
        if deleted:
            logger.info("Đã xóa %d sự kiện quá %d ngày", deleted, RETENTION_DAYS)
        return True
    except Exception:
        logger.exception("Dọn dữ liệu quá %d ngày thất bại, sẽ thử lại sau", RETENTION_DAYS)
        return False


def run_offline_scan_once() -> int:
    """NC-5: thiết bị không có heartbeat quá 10 phút -> ngoại tuyến + thông báo cho phụ huynh."""
    db = SessionLocal()
    try:
        return scan_offline_devices(db)
    except Exception:
        logger.exception("Quét thiết bị mất kết nối thất bại, sẽ thử lại sau")
        return 0
    finally:
        db.close()


async def offline_device_worker() -> None:
    while True:
        await asyncio.sleep(OFFLINE_SCAN_INTERVAL_SECONDS)
        run_offline_scan_once()


async def background_retention_worker() -> None:
    """Tác vụ nền định kỳ chạy mỗi 6 giờ để xóa dữ liệu sự kiện cũ hơn 90 ngày."""
    while True:
        run_retention_once()
        await asyncio.sleep(RETENTION_INTERVAL_SECONDS)
