"""
Module: routers/admin.py
Mục đích: API của vai trò `admin` (F5, ba vai trò parent / child-view / admin). Chỉ quản trị hệ thống:
  - GET  /api/v1/admin/overview               : số liệu TỔNG HỢP và danh sách tài khoản đang bị khóa tạm.
  - POST /api/v1/admin/users/{user_id}/unlock : mở khóa tài khoản bị khóa tạm do nhập sai mật khẩu.
Không có endpoint nào trả dữ liệu hoạt động, chính sách hay hồ sơ của trẻ (NT2, quyền tối thiểu).
"""

import datetime
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin
from app.models import Child, Device, User

logger = logging.getLogger("ogk.server")

router = APIRouter(prefix="/api/v1/admin", tags=["Quản trị hệ thống (vai trò admin)"])


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


@router.get("/overview")
def system_overview(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    now = _utcnow()
    locked = db.query(User).filter(User.locked_until.isnot(None), User.locked_until > now).all()
    return {
        "users_count": db.query(User).count(),
        "children_count": db.query(Child).count(),
        "devices_count": db.query(Device).filter(Device.is_revoked == False).count(),  # noqa: E712
        "devices_online_count": db.query(Device)
        .filter(Device.is_revoked == False, Device.is_online == True)  # noqa: E712
        .count(),
        "locked_accounts": [
            {"user_id": u.id, "email": u.email, "locked_until": u.locked_until.isoformat() + "Z"} for u in locked
        ],
    }


@router.post("/users/{user_id}/unlock")
def unlock_account(user_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài khoản.")
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    # Nhật ký kiểm toán trong CSDL gắn với hồ sơ trẻ, nên thao tác cấp hệ thống được ghi vào nhật ký máy chủ
    ip = request.client.host if request.client else "?"
    logger.warning("ADMIN id=%s mở khóa tài khoản id=%s từ IP %s", admin.id, user.id, ip)
    return {"ok": True, "user_id": user.id}
