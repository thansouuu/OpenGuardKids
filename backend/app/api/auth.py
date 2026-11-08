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
import hashlib
import html as html_lib
import logging
import os
import secrets
import time
from typing import Dict, Optional, Tuple

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.services import mailer
from app.core.database import SessionLocal, get_db
from app.models import Child, PasswordReset, User
from app.core.rate_limit import FORGOT_LIMIT, LOGIN_LIMIT, REGISTER_LIMIT, RESET_LIMIT, rate_limit
from app.api.policy import ensure_default_policy_for_child
from app.schemas import (
    ChildCreateRequest,
    ChildSummaryOut,
    DeviceSummaryOut,
    ParentLoginRequest,
    ParentProfileResponse,
    ParentRegisterRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    TotpCodeRequest,
    TotpDisableRequest,
)
from app.core.security import (
    LOGIN_LOCKOUT_MINUTES,
    LOGIN_MAX_FAILED_ATTEMPTS,
    SESSION_EXPIRE_HOURS,
    bearer_scheme,
    create_session_token,
    decrypt_secret,
    encrypt_secret,
    generate_totp_secret,
    get_current_parent,
    get_session_csrf_token,
    hash_password,
    revoke_session_token,
    revoke_user_sessions,
    totp_provisioning_uri,
    verify_password,
    verify_totp,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication & Parent Session (F5)"])
logger = logging.getLogger("ogk.auth")


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _cookie_secure(request: Request) -> bool:
    """
    BE-06: cờ `Secure` khiến trình duyệt chỉ gửi Cookie qua HTTPS. Trước đây luôn bật trong khi server chạy HTTP
    nên đăng nhập bằng Cookie luôn hỏng (401) và web phải giữ JWT trong localStorage.
    Nay bật khi kết nối là HTTPS (BE-10), hoặc ép bật bằng OGK_COOKIE_SECURE=1 khi chạy sau proxy giải mã TLS.
    """
    return request.url.scheme == "https" or os.getenv("OGK_COOKIE_SECURE", "").strip() == "1"


# BE-13: TOTP 2 lớp. Chỉ trả các thông báo này SAU KHI mật khẩu đã đúng, nên không lộ email (BE-11)
TOTP_REQUIRED_MESSAGE = "Tài khoản đã bật xác thực 2 lớp: vui lòng nhập mã TOTP 6 số (totp_code)."
TOTP_INVALID_MESSAGE = "Mã xác thực 2 lớp (TOTP) không đúng hoặc đã được dùng."
# Time-step TOTP đã dùng gần nhất của mỗi tài khoản -> không dùng lại cùng 1 mã (lưu RAM, xem BE-16)
_LAST_TOTP_STEP: Dict[int, int] = {}


# BE-11: chống dò email khi đăng nhập
LOGIN_FAILED_MESSAGE = "Email hoặc mật khẩu không chính xác."
LOGIN_LOCKED_MESSAGE = (
    "Đăng nhập sai quá 5 lần liên tiếp. Tài khoản tạm khóa 15 phút, vui lòng thử lại sau (F5)."
)
# Băm 1 mật khẩu ngẫu nhiên để email không tồn tại cũng tốn đúng thời gian kiểm tra Argon2id
_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))
# Đếm lần sai của email không tồn tại để cũng bị "khóa 15 phút" như tài khoản thật (giới hạn kích thước bộ nhớ)
_UNKNOWN_EMAIL_FAILURES: Dict[str, Tuple[int, Optional[datetime.datetime]]] = {}
_UNKNOWN_EMAIL_FAILURES_MAX = 10000


def _remember_unknown_email_failure(
    email: str, failures: int, locked_until: Optional[datetime.datetime]
) -> None:
    if email not in _UNKNOWN_EMAIL_FAILURES and len(_UNKNOWN_EMAIL_FAILURES) >= _UNKNOWN_EMAIL_FAILURES_MAX:
        _UNKNOWN_EMAIL_FAILURES.pop(next(iter(_UNKNOWN_EMAIL_FAILURES)))
    _UNKNOWN_EMAIL_FAILURES[email] = (failures, locked_until)


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("register", REGISTER_LIMIT))],  # BE-08
)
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
        # BE-13: khóa Base32 160 bit (trước đây token_hex nên app Authenticator không đọc được)
        totp_secret_plain = generate_totp_secret()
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
        result["totp_uri"] = totp_provisioning_uri(totp_secret_plain, user.email)
    return result


@router.post("/login", dependencies=[Depends(rate_limit("login", LOGIN_LIMIT))])  # BE-08
def login_parent(
    payload: ParentLoginRequest,
    request: Request,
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
    now = _utcnow()

    # BE-11: email không tồn tại phải trông y hệt sai mật khẩu (cùng thông báo, cùng thời gian, cùng khóa 15 phút)
    if not user:
        verify_password(payload.password, _DUMMY_PASSWORD_HASH)  # tốn thời gian Argon2 như tài khoản thật
        failures, locked_until = _UNKNOWN_EMAIL_FAILURES.get(email_norm, (0, None))
        if locked_until and locked_until > now:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=LOGIN_LOCKED_MESSAGE)
        # Giữ nguyên bộ đếm như tài khoản thật: hết hạn khóa mà sai tiếp thì khóa lại ngay
        failures += 1
        if failures >= LOGIN_MAX_FAILED_ATTEMPTS:
            locked = now + datetime.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
            _remember_unknown_email_failure(email_norm, failures, locked)
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=LOGIN_LOCKED_MESSAGE)
        _remember_unknown_email_failure(email_norm, failures, None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=LOGIN_FAILED_MESSAGE)

    if user.locked_until and user.locked_until > now:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=LOGIN_LOCKED_MESSAGE)

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= LOGIN_MAX_FAILED_ATTEMPTS:
            user.locked_until = now + datetime.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
            db.commit()
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=LOGIN_LOCKED_MESSAGE)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=LOGIN_FAILED_MESSAGE)

    # BE-13: tài khoản đã bật TOTP phải nhập đúng mã 6 số (trước đây `totp_code` bị bỏ qua hoàn toàn)
    if user.totp_secret:
        if not payload.totp_code:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=TOTP_REQUIRED_MESSAGE)
        try:
            totp_secret_plain = decrypt_secret(user.totp_secret)
        except Exception:
            totp_secret_plain = ""
        matched_step = verify_totp(totp_secret_plain, payload.totp_code.strip())
        if matched_step is None or matched_step <= _LAST_TOTP_STEP.get(user.id, -1):
            # Sai mã (hoặc dùng lại mã vừa dùng) cũng tính 1 lần sai -> chống dò 6 chữ số
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= LOGIN_MAX_FAILED_ATTEMPTS:
                user.locked_until = now + datetime.timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
                db.commit()
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=LOGIN_LOCKED_MESSAGE)
            db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=TOTP_INVALID_MESSAGE)
        _LAST_TOTP_STEP[user.id] = matched_step

    # Đăng nhập thành công -> Reset bộ đếm sai mật khẩu
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()

    session_token, csrf_token = create_session_token(user.id, user.role)

    # Cấp Session Cookie chuẩn F5: HttpOnly, Secure (khi chạy HTTPS - BE-06), SameSite=Lax, Max-Age=12h
    response.set_cookie(
        key="ogk_session",
        value=session_token,
        max_age=SESSION_EXPIRE_HOURS * 3600,
        httponly=True,
        secure=_cookie_secure(request),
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


# ----------------------------------------------------------------------------------------------
# NC-11a: QUÊN MẬT KHẨU qua liên kết gửi về email
# ----------------------------------------------------------------------------------------------
RESET_TOKEN_TTL_MINUTES = 30
def _resend_cooldown_seconds() -> int:
    """Cùng một tài khoản: không tạo/gửi thư mới trong khoảng này (mặc định 60 giây, chống làm phiền). Demo: OGK_RESET_COOLDOWN_SECONDS=10."""
    try:
        return max(0, int(os.getenv("OGK_RESET_COOLDOWN_SECONDS", "60")))
    except ValueError:
        return 60


RESET_MAX_FAILED_ATTEMPTS = 5           # nhập sai TOTP quá 5 lần với một token thì hủy token đó
RESET_INVALID_MESSAGE = "Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn. Hãy yêu cầu liên kết mới."
FORGOT_ACCEPTED_MESSAGE = (
    "Nếu email này đã đăng ký, chúng tôi đã gửi liên kết đặt lại mật khẩu (có hiệu lực 30 phút). "
    "Hãy kiểm tra hộp thư, kể cả mục thư rác."
)


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _send_password_reset_mail(email_norm: str, request_ip: str, scheme: str = "http") -> None:
    """
    Chạy ở tác vụ nền SAU KHI đã trả lời người dùng, nên thời gian phản hồi không khác nhau giữa email có / không có tài khoản.
    Token gốc chỉ tồn tại trong nội dung thư; CSDL chỉ giữ băm SHA-256.
    """
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email_norm).first()
        if not user or user.role != "parent":
            return
        now = _utcnow()
        recent = (
            db.query(PasswordReset)
            .filter(PasswordReset.user_id == user.id, PasswordReset.created_at > now - datetime.timedelta(seconds=_resend_cooldown_seconds()))
            .first()
        )
        if recent:
            return
        # Chỉ token mới nhất có hiệu lực: các token còn sống trước đó bị hủy
        db.query(PasswordReset).filter(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None)).update(
            {PasswordReset.used_at: now}, synchronize_session=False
        )
        token = secrets.token_urlsafe(32)
        db.add(
            PasswordReset(
                user_id=user.id,
                token_hash=_hash_reset_token(token),
                expires_at=now + datetime.timedelta(minutes=RESET_TOKEN_TTL_MINUTES),
                requested_ip=request_ip[:64],
            )
        )
        db.commit()
        link = f"{mailer.public_web_url(scheme)}/?reset={token}"
        text_body = (
            f"Chào {user.full_name},\n\n"
            "Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản Phụ huynh OpenGuard Kids của bạn.\n"
            f"Bấm vào liên kết dưới đây để đặt mật khẩu mới (có hiệu lực {RESET_TOKEN_TTL_MINUTES} phút, chỉ dùng được một lần):\n\n"
            f"{link}\n\n"
            "Nếu bạn không yêu cầu, hãy bỏ qua thư này: mật khẩu hiện tại vẫn an toàn và không bị thay đổi.\n"
            "Không chia sẻ liên kết này với bất kỳ ai."
        )
        # Bản HTML: mọi giá trị đưa vào đều được thoát ký tự (tên người dùng là văn bản tự do)
        safe_name = html_lib.escape(user.full_name)
        safe_link = html_lib.escape(link, quote=True)
        html_body = (
            '<div style="font-family:Segoe UI,Arial,sans-serif;max-width:480px;margin:0 auto;color:#0f172a;line-height:1.55">'
            '<h2 style="color:#0f766e;margin:0 0 12px">OpenGuard Kids</h2>'
            f"<p>Chào <b>{safe_name}</b>,</p>"
            "<p>Chúng tôi nhận được yêu cầu đặt lại mật khẩu cho tài khoản Phụ huynh của bạn.</p>"
            f'<p style="text-align:center;margin:26px 0"><a href="{safe_link}" '
            'style="background:#2563eb;color:#ffffff;padding:12px 24px;border-radius:10px;text-decoration:none;font-weight:bold;display:inline-block">'
            "Đặt lại mật khẩu</a></p>"
            f'<p style="font-size:13px;color:#475569">Liên kết có hiệu lực {RESET_TOKEN_TTL_MINUTES} phút và chỉ dùng được một lần. '
            f"Nếu nút không bấm được, hãy dán địa chỉ này vào trình duyệt:<br><span style=\"word-break:break-all\">{safe_link}</span></p>"
            '<p style="font-size:12px;color:#64748b">Nếu bạn không yêu cầu, hãy bỏ qua thư này: mật khẩu hiện tại vẫn an toàn. '
            "Không chia sẻ liên kết này với bất kỳ ai.</p></div>"
        )
        mailer.send_mail(user.email, "OpenGuard Kids: đặt lại mật khẩu", text_body, html=html_body)
    except Exception:
        db.rollback()
        logger.exception("Không xử lý được yêu cầu quên mật khẩu")
    finally:
        db.close()


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("forgot", FORGOT_LIMIT))],
)
def forgot_password(payload: PasswordForgotRequest, request: Request, background: BackgroundTasks):
    """
    Quên mật khẩu: luôn trả 202 với CÙNG một thông báo (không lộ email có tài khoản hay không, BE-11). Nếu email có tài
    khoản, liên kết đặt lại được gửi nền tới đúng email đó (qua SMTP, hoặc tệp trong backend/outbox ở chế độ lab).
    """
    scheme = "https" if _cookie_secure(request) else "http"  # chỉ dựa vào kết nối thật, không tin header do client gửi
    background.add_task(
        _send_password_reset_mail, payload.email.strip().lower(), request.client.host if request.client else "unknown", scheme
    )
    return {"message": FORGOT_ACCEPTED_MESSAGE}


def _find_valid_reset(db: Session, token: str) -> Optional[PasswordReset]:
    row = db.query(PasswordReset).filter(PasswordReset.token_hash == _hash_reset_token(token.strip())).first()
    if not row or row.used_at is not None or row.expires_at <= _utcnow():
        return None
    return row


@router.get("/password/reset/check", dependencies=[Depends(rate_limit("reset", RESET_LIMIT))])
def check_password_reset_token(token: str, db: Session = Depends(get_db)):
    """Giao diện hỏi trước khi hiện form: token còn dùng được không, và có cần mã TOTP không."""
    row = _find_valid_reset(db, token) if len(token) >= 20 else None
    if not row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=RESET_INVALID_MESSAGE)
    user = db.query(User).filter(User.id == row.user_id).first()
    return {"valid": True, "requires_totp": bool(user and user.totp_secret)}


@router.post("/password/reset", dependencies=[Depends(rate_limit("reset", RESET_LIMIT))])
def reset_password(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    """
    Đặt mật khẩu mới bằng token trong email:
    - Token sai / hết hạn / đã dùng -> 400 (cùng một thông báo).
    - Tài khoản đã bật TOTP phải kèm mã TOTP đúng, nếu không việc đặt lại sẽ vượt được xác thực 2 lớp.
      Nhập sai mã quá 5 lần thì token bị hủy.
    - Thành công: đổi mật khẩu (Argon2id), mở khóa tạm, hủy MỌI phiên đăng nhập cũ và mọi token khác của tài khoản.
    """
    row = _find_valid_reset(db, payload.token)
    if not row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=RESET_INVALID_MESSAGE)
    user = db.query(User).filter(User.id == row.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=RESET_INVALID_MESSAGE)
    now = _utcnow()

    if user.totp_secret:
        matched_step = None
        if payload.totp_code:
            try:
                matched_step = verify_totp(decrypt_secret(user.totp_secret), payload.totp_code)
            except Exception:
                matched_step = None
        if matched_step is None or matched_step <= _LAST_TOTP_STEP.get(user.id, -1):
            row.failed_attempts += 1
            if row.failed_attempts >= RESET_MAX_FAILED_ATTEMPTS:
                row.used_at = now
                db.commit()
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=RESET_INVALID_MESSAGE)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=TOTP_REQUIRED_MESSAGE if not payload.totp_code else TOTP_INVALID_MESSAGE,
            )
        _LAST_TOTP_STEP[user.id] = matched_step

    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.query(PasswordReset).filter(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None)).update(
        {PasswordReset.used_at: now}, synchronize_session=False
    )
    db.commit()
    revoked = revoke_user_sessions(user.id)
    logger.info("Đặt lại mật khẩu thành công cho user_id=%s (đã hủy %d phiên)", user.id, revoked)
    return {"message": "Đã đặt lại mật khẩu. Hãy đăng nhập bằng mật khẩu mới.", "sessions_revoked": revoked}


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
    csrf_token: Optional[str] = Depends(get_session_csrf_token),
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
                enforcing=bool(dev.enforcing),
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
        csrf_token=csrf_token,
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        children=children_out,
        totp_enabled=bool(current_user.totp_secret),
    )


# ------------------------------------------------------------------------------
# TOTP 2 lớp cho tài khoản ĐÃ có (F5, điểm cộng): thiết lập -> xác nhận mã đầu tiên -> bật; tắt cần mật khẩu + mã
# ------------------------------------------------------------------------------
_TOTP_SETUP_TTL_SECONDS = 600
_PENDING_TOTP: Dict[int, Tuple[str, float]] = {}  # user_id -> (khóa chưa kích hoạt, hạn). RAM, mất khi restart (chấp nhận được)


@router.post("/totp/setup", dependencies=[Depends(rate_limit("totp", LOGIN_LIMIT))])
def totp_setup(current_user: User = Depends(get_current_parent)):
    """Sinh khóa TOTP mới (CHƯA bật) và trả URI `otpauth://` để quét mã QR. Chỉ bật sau khi xác nhận mã đầu tiên."""
    if current_user.totp_secret:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tài khoản đã bật xác thực 2 lớp.")
    secret = generate_totp_secret()
    _PENDING_TOTP[current_user.id] = (secret, time.time() + _TOTP_SETUP_TTL_SECONDS)
    return {
        "totp_secret": secret,
        "totp_uri": totp_provisioning_uri(secret, current_user.email),
        "expires_in_seconds": _TOTP_SETUP_TTL_SECONDS,
    }


@router.post("/totp/enable", dependencies=[Depends(rate_limit("totp", LOGIN_LIMIT))])
def totp_enable(
    payload: TotpCodeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """Xác nhận mã 6 số đầu tiên từ app Authenticator rồi mới lưu khóa (mã hóa AES-GCM) và bật TOTP."""
    pending = _PENDING_TOTP.get(current_user.id)
    if not pending or pending[1] < time.time():
        _PENDING_TOTP.pop(current_user.id, None)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hãy bấm thiết lập TOTP trước (khóa chỉ có hiệu lực 10 phút).")
    step = verify_totp(pending[0], payload.code)
    if step is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=TOTP_INVALID_MESSAGE)
    current_user.totp_secret = encrypt_secret(pending[0])
    _LAST_TOTP_STEP[current_user.id] = step  # mã vừa dùng để xác nhận không được dùng lại khi đăng nhập
    db.commit()
    _PENDING_TOTP.pop(current_user.id, None)
    return {"totp_enabled": True}


@router.post("/totp/disable", dependencies=[Depends(rate_limit("totp", LOGIN_LIMIT))])
def totp_disable(
    payload: TotpDisableRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """Tắt TOTP: bắt buộc nhập lại mật khẩu và mã hiện tại."""
    if not current_user.totp_secret:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tài khoản chưa bật xác thực 2 lớp.")
    if not verify_password(payload.password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Mật khẩu không đúng.")
    try:
        secret_plain = decrypt_secret(current_user.totp_secret)
    except Exception:
        secret_plain = ""
    step = verify_totp(secret_plain, payload.code)
    if step is None or step <= _LAST_TOTP_STEP.get(current_user.id, -1):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=TOTP_INVALID_MESSAGE)
    current_user.totp_secret = None
    db.commit()
    _LAST_TOTP_STEP.pop(current_user.id, None)
    return {"totp_enabled": False}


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
