"""
Module: routers/auth.py
Mục đích: Xác thực Phụ huynh & Quản lý hồ sơ Gia đình (Mục F4, F5):
  - POST /api/v1/auth/register : Đăng ký tài khoản phụ huynh (mật khẩu >= 10 ký tự, băm Argon2id).
  - POST /api/v1/auth/login    : Đăng nhập, khóa tạm 15 phút sau 5 lần nhập sai mật khẩu (HTTP 429),
                                 cấp Session Cookie (HttpOnly, Secure, SameSite=Lax, 12h) + CSRF token.
  - POST /api/v1/auth/logout   : Hủy phiên phía máy chủ và xóa Cookie.
  - GET  /api/v1/auth/me       : Lấy thông tin phụ huynh kèm danh sách con (children) & thiết bị (devices).
  - POST /api/v1/auth/children : Thêm hồ sơ con mới (hỗ trợ mô hình 1 Phụ huynh : n Trẻ).
"""

import datetime
import secrets
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import get_db
from models import Child, User
from routers.policy import ensure_default_policy_for_child
from schemas import (
    ChildCreateRequest,
    ChildSummaryOut,
    DeviceSummaryOut,
    ParentLoginRequest,
    ParentProfileResponse,
    ParentRegisterRequest,
)
from security import (
    LOGIN_LOCKOUT_MINUTES,
    LOGIN_MAX_FAILED_ATTEMPTS,
    SESSION_EXPIRE_HOURS,
    bearer_scheme,
    create_session_token,
    encrypt_secret,
    get_current_parent,
    hash_password,
    revoke_session_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication & Parent Session (F5)"])


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_parent(payload: ParentRegisterRequest, db: Session = Depends(get_db)):
    """
    Đăng ký tài khoản Phụ huynh mới:
    - Kiểm tra mật khẩu >= 10 ký tự (Pydantic + Security).
    - Băm mật khẩu bằng Argon2id.
    - Khởi tạo sẵn 1 hồ sơ trẻ mặc định để phụ huynh có thể sử dụng ngay hoặc thêm con mới.
    """
    email_norm = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email_norm).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email này đã được đăng ký.",
        )

    totp_secret_plain: Optional[str] = None
    totp_secret_enc: Optional[str] = None
    if payload.enable_totp:
        totp_secret_plain = secrets.token_hex(10).upper()
        totp_secret_enc = encrypt_secret(totp_secret_plain)

    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="parent",
        failed_login_attempts=0,
        locked_until=None,
        totp_secret=totp_secret_enc,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Tự động tạo 1 hồ sơ trẻ mặc định (Bé An) kèm chính sách mặc định 6-11 tuổi
    default_child = Child(
        parent_id=user.id,
        child_name="Bé An",
        birth_year=2016,
        age_group="6-11",
        child_view_token=f"cv_{secrets.token_urlsafe(18)}",
    )
    db.add(default_child)
    db.commit()
    db.refresh(default_child)
    ensure_default_policy_for_child(db, default_child)

    result = {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "default_child_id": default_child.id,
        "child_view_token": default_child.child_view_token,
    }
    if totp_secret_plain:
        result["totp_secret"] = totp_secret_plain
    return result


@router.post("/login")
def login_parent(
    payload: ParentLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Đăng nhập Phụ huynh (Mục F5 BẮT BUỘC):
    - Nếu nhập sai mật khẩu 5 lần liên tiếp -> khóa tạm 15 phút (`locked_until`) và trả về HTTP 429.
    - Khi thành công -> xóa bộ đếm lỗi, cấp Session Cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, hạn 12h)
      kèm `csrf_token` và `access_token`.
    """
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác.",
        )

    now = _utcnow()
    if user.locked_until and user.locked_until > now:
        remaining_sec = int((user.locked_until - now).total_seconds())
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Tài khoản đang bị khóa tạm thời 15 phút do nhập sai mật khẩu 5 lần. Vui lòng thử lại sau {remaining_sec} giây.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= LOGIN_MAX_FAILED_ATTEMPTS:
            user.locked_until = now + datetime.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Bạn đã nhập sai mật khẩu 5 lần liên tiếp. Tài khoản bị khóa tạm thời 15 phút (F5).",
            )
        db.commit()
        remaining_tries = LOGIN_MAX_FAILED_ATTEMPTS - user.failed_login_attempts
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Email hoặc mật khẩu không chính xác (còn {remaining_tries} lần thử trước khi khóa 15 phút).",
        )

    # Đăng nhập thành công -> Reset bộ đếm sai mật khẩu
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()

    session_token, csrf_token = create_session_token(user.id, user.role)

    # Cấp Session Cookie chuẩn F5: HttpOnly, Secure, SameSite=Lax, Max-Age=12h
    response.set_cookie(
        key="ogk_session",
        value=session_token,
        max_age=SESSION_EXPIRE_HOURS * 3600,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )

    return {
        "message": "Đăng nhập thành công.",
        "access_token": session_token,
        "token_type": "bearer",
        "csrf_token": csrf_token,
        "expires_in": SESSION_EXPIRE_HOURS * 3600,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }


@router.post("/logout")
def logout_parent(
    response: Response,
    ogk_session: Optional[str] = Cookie(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    """Hủy phiên làm việc phía máy chủ và xóa Cookie phiên (F5)."""
    token = credentials.credentials if (credentials and credentials.credentials) else ogk_session
    if token:
        revoke_session_token(token)
    response.delete_cookie(key="ogk_session", path="/")
    return {"message": "Đã đăng xuất và hủy phiên làm việc thành công."}


@router.get("/me", response_model=ParentProfileResponse)
def get_current_parent_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Trả về hồ sơ Phụ huynh hiện tại cùng danh sách các con (`children`)
    và các thiết bị (`devices`) thuộc quyền quản lý.
    """
    children_out = []
    for child in current_user.children:
        devices_out = [
            DeviceSummaryOut(
                device_id=dev.id,
                device_name=dev.device_name,
                is_online=dev.is_online,
                is_revoked=dev.is_revoked,
                last_heartbeat_at=dev.last_heartbeat_at.isoformat() + "Z" if dev.last_heartbeat_at else None,
                policy_version_ack=dev.policy_version_ack,
                entertainment_used_sec=dev.entertainment_used_sec,
                study_used_sec=dev.study_used_sec,
            )
            for dev in child.devices
        ]
        children_out.append(
            ChildSummaryOut(
                id=child.id,
                child_name=child.child_name,
                birth_year=child.birth_year,
                age_group=child.age_group,
                child_view_token=child.child_view_token,
                devices=devices_out,
            )
        )

    return ParentProfileResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        children=children_out,
    )


@router.post("/children", response_model=ChildSummaryOut, status_code=status.HTTP_201_CREATED)
def create_child_profile(
    payload: ChildCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """Tạo thêm hồ sơ Trẻ em mới (hỗ trợ mô hình 1 Phụ huynh : n Trẻ - Mục F4)."""
    new_child = Child(
        parent_id=current_user.id,
        child_name=payload.child_name.strip(),
        birth_year=payload.birth_year,
        age_group=payload.age_group,
        child_view_token=f"cv_{secrets.token_urlsafe(18)}",
    )
    db.add(new_child)
    db.commit()
    db.refresh(new_child)

    ensure_default_policy_for_child(db, new_child)

    return ChildSummaryOut(
        id=new_child.id,
        child_name=new_child.child_name,
        birth_year=new_child.birth_year,
        age_group=new_child.age_group,
        child_view_token=new_child.child_view_token,
        devices=[],
    )
