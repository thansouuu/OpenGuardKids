"""
Module: security.py
Mục đích: Tầng Bảo mật & Mật mã học theo tiêu chuẩn F4 & F5:
  - Băm và kiểm tra mật khẩu bằng Argon2id (tối thiểu 10 ký tự, chống vét cạn).
  - Mã hóa đối xứng xác thực AES-GCM (256-bit) cho khóa bí mật thiết bị (shared_hmac_secret) và TOTP.
  - Ký chữ ký toàn vẹn chính sách HMAC-SHA256 tương thích 100% với Agent (agent/dns_proxy/rules.py).
  - Quản lý Session Token 12 giờ (HttpOnly, Secure, SameSite=Lax) + CSRF Token cho Phụ huynh.
  - Quản lý cặp Access Token ngắn hạn (15 phút) và Refresh Token cho Agent.
  - Kiểm tra quyền sở hữu Hồ sơ Trẻ (verify_child_ownership) chống lỗ hổng IDOR (F5).
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, Optional, Tuple

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import config
from app.core.database import get_db
from app.models import Child, Device, User

# ------------------------------------------------------------------------------
# 1. CẤU HÌNH KHÓA BÍ MẬT TỪ BIẾN MÔI TRƯỜNG (KHÔNG HARDCODE TRONG LOGIC)
# ------------------------------------------------------------------------------
JWT_SECRET_KEY = config.JWT_SECRET  # BE-09: chỉ đọc từ biến môi trường / backend/.env, không có giá trị mặc định
JWT_ALGORITHM = "HS256"

SESSION_EXPIRE_HOURS = 12
DEVICE_ACCESS_TOKEN_EXPIRE_SECONDS = 900  # 15 phút (F5 BẮT BUỘC)
LOGIN_MAX_FAILED_ATTEMPTS = 5             # Sai 5 lần khóa 15 phút (F5 BẮT BUỘC)
LOGIN_LOCKOUT_MINUTES = 15

_RAW_MASTER_KEY = config.MASTER_AES_KEY
MASTER_AES_KEY_BYTES = hashlib.sha256(_RAW_MASTER_KEY.encode("utf-8")).digest()  # Chuẩn 32 bytes (256-bit)

# Bộ băm Argon2id chuẩn mật mã học hiện đại (F5 BẮT BUỘC)
_ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

# Kho quản lý các phiên đăng nhập đang hoạt động (cho phép hủy phiên tức thì khi Logout - F5)
ACTIVE_SESSIONS: Dict[str, Dict[str, Any]] = {}

bearer_scheme = HTTPBearer(auto_error=False)

# BE-07: các phương thức chỉ đọc không cần CSRF token
CSRF_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


# ------------------------------------------------------------------------------
# 2. BĂM MẬT KHẨU ARGON2ID (F5)
# ------------------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Băm mật khẩu phụ huynh bằng thuật toán Argon2id."""
    if len(password) < 10:
        raise ValueError("Mật khẩu phải có độ dài tối thiểu 10 ký tự.")
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Kiểm tra mật khẩu khớp với bản băm Argon2id."""
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


# ------------------------------------------------------------------------------
# 3. MÃ HÓA ĐỐI XỨNG AES-GCM CHO KHÓA THIẾT BỊ & TOTP (F5)
# ------------------------------------------------------------------------------
def encrypt_secret(plaintext: str) -> str:
    """
    Mã hóa chuỗi bí mật (HMAC secret của thiết bị / TOTP secret) bằng AES-256-GCM.
    Đầu ra: chuỗi base64 chứa (nonce 12 bytes + ciphertext + tag).
    """
    aesgcm = AESGCM(MASTER_AES_KEY_BYTES)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(ciphertext_b64: str) -> str:
    """Giải mã chuỗi bí mật đã mã hóa bằng AES-256-GCM."""
    aesgcm = AESGCM(MASTER_AES_KEY_BYTES)
    raw = base64.urlsafe_b64decode(ciphertext_b64.encode("ascii"))
    nonce, ciphertext = raw[:12], raw[12:]
    plaintext_bytes = aesgcm.decrypt(nonce, ciphertext, None)
    return plaintext_bytes.decode("utf-8")


# ------------------------------------------------------------------------------
# 4. KÝ & KIỂM TRA CHỮ KÝ TOÀN VẸN CHÍNH SÁCH HMAC-SHA256 (F4)
# ------------------------------------------------------------------------------
def compute_policy_hmac(policy_payload: Dict[str, Any], secret_key: str) -> str:
    """
    Tính chữ ký HMAC-SHA256 chuẩn hóa cho gói chính sách (F4).
    Khớp tuyệt đối với `PolicyRuleEngine.compute_policy_hmac` trong `agent/dns_proxy/rules.py`:
      json.dumps(policy_payload, sort_keys=True, separators=(",", ":"))
    """
    canonical_bytes = json.dumps(policy_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(secret_key.encode("utf-8"), canonical_bytes, hashlib.sha256).hexdigest()


def verify_policy_hmac(policy_payload: Dict[str, Any], signature: str, secret_key: str) -> bool:
    """Xác thực chữ ký HMAC-SHA256 chống chỉnh sửa trái phép."""
    expected = compute_policy_hmac(policy_payload, secret_key)
    return hmac.compare_digest(expected, signature)


# ------------------------------------------------------------------------------
# 5. QUẢN LÝ PHIÊN LÀM VIỆC PHỤ HUYNH (12 GIỜ + CSRF) & TOKEN AGENT (15 PHÚT)
# ------------------------------------------------------------------------------
def _purge_expired_sessions(now: int) -> None:
    """
    BE-16: ACTIVE_SESSIONS nằm trong RAM; phiên hết hạn trước đây không bao giờ bị xóa nên bộ nhớ tăng mãi.
    Dọn mỗi lần tạo phiên mới. (Restart server sẽ đăng xuất mọi phụ huynh — chấp nhận được, đã ghi chú.)
    """
    for jti in [jti for jti, info in ACTIVE_SESSIONS.items() if info["exp"] <= now]:
        ACTIVE_SESSIONS.pop(jti, None)


def create_session_token(user_id: int, role: str = "parent") -> Tuple[str, str]:
    """
    Tạo Session Token (JWT có hạn 12 giờ) cho Phụ huynh kèm CSRF Token.
    Lưu jti vào ACTIVE_SESSIONS để hỗ trợ hủy phiên phía máy chủ khi đăng xuất (F5).
    """
    now = int(time.time())
    exp = now + SESSION_EXPIRE_HOURS * 3600
    jti = secrets.token_hex(16)
    csrf_token = secrets.token_hex(24)

    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "parent_session",
        "jti": jti,
        "csrf": csrf_token,
        "iat": now,
        "exp": exp,
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    _purge_expired_sessions(now)
    ACTIVE_SESSIONS[jti] = {
        "user_id": user_id,
        "role": role,
        "csrf": csrf_token,
        "exp": exp,
    }
    return token, csrf_token


def revoke_user_sessions(user_id: int) -> int:
    """Hủy MỌI phiên đăng nhập của một phụ huynh (sau khi đặt lại mật khẩu). Trả số phiên đã hủy."""
    jtis = [jti for jti, info in ACTIVE_SESSIONS.items() if info.get("user_id") == user_id]
    for jti in jtis:
        ACTIVE_SESSIONS.pop(jti, None)
    return len(jtis)


def revoke_session_token(token: str) -> None:
    """Hủy phiên làm việc phía máy chủ khi Phụ huynh đăng xuất (F5)."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        jti = payload.get("jti")
        if jti and jti in ACTIVE_SESSIONS:
            del ACTIVE_SESSIONS[jti]
    except jwt.PyJWTError:
        pass


# ------------------------------------------------------------------------------
# TOTP 2 LỚP (RFC 6238) CHO PHỤ HUYNH (BE-13, F5) — cài trực tiếp bằng thư viện chuẩn, không cần pyotp
# ------------------------------------------------------------------------------
TOTP_DIGITS = 6
TOTP_PERIOD_SECONDS = 30
TOTP_ALLOWED_DRIFT_STEPS = 1  # chấp nhận lệch đồng hồ ±30 giây
TOTP_ISSUER = "OpenGuardKids"


def generate_totp_secret() -> str:
    """Khóa TOTP 160 bit mã hóa Base32 (định dạng Google Authenticator / Microsoft Authenticator đọc được)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_provisioning_uri(secret: str, account_email: str) -> str:
    """URI `otpauth://` để tạo mã QR cho app Authenticator."""
    from urllib.parse import quote

    label = quote(f"{TOTP_ISSUER}:{account_email}")
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={quote(TOTP_ISSUER)}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"
    )


def _totp_code_at(secret: str, time_step: int) -> str:
    padded = secret.upper() + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded)
    digest = hmac.new(key, time_step.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return str(value % (10 ** TOTP_DIGITS)).zfill(TOTP_DIGITS)


def totp_now(secret: str, at: Optional[float] = None) -> str:
    return _totp_code_at(secret, int((time.time() if at is None else at) // TOTP_PERIOD_SECONDS))


def verify_totp(secret: str, code: Optional[str], at: Optional[float] = None) -> Optional[int]:
    """
    Kiểm tra mã TOTP 6 số trong khoảng lệch cho phép. Trả về time-step khớp (để chống dùng lại mã),
    hoặc None nếu sai. Khóa hỏng (VD: khóa hex kiểu cũ trước BE-13) được coi là sai.
    """
    if not code or not code.isdigit() or len(code) != TOTP_DIGITS:
        return None
    current = int((time.time() if at is None else at) // TOTP_PERIOD_SECONDS)
    try:
        for step in range(current - TOTP_ALLOWED_DRIFT_STEPS, current + TOTP_ALLOWED_DRIFT_STEPS + 1):
            if hmac.compare_digest(_totp_code_at(secret, step), code):
                return step
    except (ValueError, base64.binascii.Error):
        return None
    return None


def hash_refresh_token(refresh_token: str) -> str:
    """Băm Refresh Token bằng SHA-256 trước khi lưu vào bảng devices (F5: không lưu plaintext)."""
    return hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()


def create_device_tokens(device_id: str, child_id: int) -> Dict[str, Any]:
    """
    Sinh cặp Access Token ngắn hạn (15 phút = 900s) và Refresh Token dài hạn cho OGK-Agent (F5).
    """
    now = int(time.time())
    exp = now + DEVICE_ACCESS_TOKEN_EXPIRE_SECONDS
    access_payload = {
        "sub": device_id,
        "child_id": child_id,
        "role": "device",
        "type": "device_access",
        "iat": now,
        "exp": exp,
    }
    access_token = jwt.encode(access_payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    refresh_token = "rt_" + secrets.token_urlsafe(32)
    return {
        "access_token": access_token,
        "expires_in": DEVICE_ACCESS_TOKEN_EXPIRE_SECONDS,
        "refresh_token": refresh_token,
        "refresh_token_hash": hash_refresh_token(refresh_token),
    }


# ------------------------------------------------------------------------------
# 6. DEPENDENCIES XÁC THỰC & CHỐNG LỖ HỔNG IDOR (F5)
# ------------------------------------------------------------------------------
def _extract_token(
    request: Request,
    ogk_session: Optional[str] = Cookie(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> str:
    if credentials and credentials.credentials:
        return credentials.credentials
    if ogk_session:
        return ogk_session
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Chưa đăng nhập hoặc thiếu thông tin xác thực.",
    )


def get_current_parent(
    request: Request,
    db: Session = Depends(get_db),
    ogk_session: Optional[str] = Cookie(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_csrf_token: Optional[str] = Header(default=None, alias="X-CSRF-Token"),
) -> User:
    """
    Lấy tài khoản Phụ huynh hiện hành từ Session Cookie hoặc Authorization Bearer Header.

    BE-07 (CSRF, F5): trình duyệt tự gắn Cookie vào cả request do trang web khác kích hoạt, nên mọi phương thức
    ghi (POST/PUT/PATCH/DELETE) xác thực bằng Cookie BẮT BUỘC có header `X-CSRF-Token` khớp với phiên.
    Request dùng `Authorization: Bearer` không bị CSRF (trang lạ không tự gắn được header này), nhưng nếu
    client vẫn gửi `X-CSRF-Token` thì cũng phải khớp.
    """
    uses_cookie = not (credentials and credentials.credentials)
    token = _extract_token(request, ogk_session, credentials)
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên đăng nhập đã hết hạn (quá 12 giờ).")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token xác thực không hợp lệ.")

    if payload.get("type") != "parent_session":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token này không dành cho Phụ huynh.")

    jti = payload.get("jti")
    if jti not in ACTIVE_SESSIONS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên làm việc đã bị hủy hoặc đăng xuất.")

    expected_csrf = str(payload.get("csrf", ""))
    if uses_cookie and request.method not in CSRF_SAFE_METHODS and x_csrf_token is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Thiếu mã bảo vệ CSRF (X-CSRF-Token) cho thao tác ghi bằng Cookie phiên.",
        )
    if x_csrf_token is not None and not hmac.compare_digest(x_csrf_token, expected_csrf):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Mã bảo vệ CSRF (X-CSRF-Token) không hợp lệ.")

    user_id = int(payload.get("sub", 0))
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không tồn tại.")
    return user


def authenticate_device_token(db: Session, token: Optional[str]) -> Device:
    """
    Kiểm tra Access Token (15 phút) của OGK-Agent và trả về thiết bị chưa bị thu hồi (BE-01, BE-02).
    Dùng chung cho HTTP (`get_current_device`) và WebSocket (`?token=`), vì WebSocket không đi qua `HTTPBearer`.
    `device_id` / `child_id` luôn lấy từ token này, không tin giá trị client tự khai trong body.
    """
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Thiếu Access Token của thiết bị.")
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access Token của thiết bị đã hết hạn (15 phút).")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access Token của thiết bị không hợp lệ.")

    if payload.get("type") != "device_access":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Yêu cầu token định danh thiết bị (device_access).")

    device_id = str(payload.get("sub", ""))
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device or device.is_revoked:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Thiết bị không tồn tại hoặc đã bị thu hồi quyền truy cập.")
    return device


def get_session_csrf_token(
    ogk_session: Optional[str] = Cookie(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    """
    FE-04: CSRF token của phiên hiện tại. Cookie phiên là HttpOnly nên JavaScript không đọc được; web giữ CSRF
    token trong bộ nhớ và lấy lại qua `GET /auth/me` khi tải lại trang. Trang lạ không đọc được phản hồi này (CORS).
    """
    token = credentials.credentials if (credentials and credentials.credentials) else ogk_session
    if not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM]).get("csrf")
    except jwt.PyJWTError:
        return None


def get_current_device(
    db: Session = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Device:
    """Xác thực OGK-Agent qua header `Authorization: Bearer <access_token>` và kiểm tra chưa bị thu hồi."""
    token = credentials.credentials if credentials else None
    return authenticate_device_token(db, token)


def require_admin(current_user: User = Depends(get_current_parent)) -> User:
    """
    Vai trò `admin` (F5): chỉ quản trị HỆ THỐNG (số liệu tổng hợp, mở khóa tài khoản bị khóa tạm). Theo nguyên tắc
    quyền tối thiểu, admin KHÔNG được bỏ qua kiểm tra quyền sở hữu nên không đọc được dữ liệu của trẻ nhà khác.
    Vai trò chỉ gán được bằng `python scripts/set_role.py` ngay trên máy chủ, không có API tự nâng quyền.
    Vai trò được đọc từ CSDL ở mỗi yêu cầu, nên hạ quyền có hiệu lực ngay.
    """
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ tài khoản quản trị hệ thống được dùng chức năng này.")
    return current_user


def ensure_device_matches(device: Device, device_id: Optional[str] = None, child_id: Optional[int] = None) -> None:
    """
    Đối chiếu `device_id` / `child_id` client gửi trong body với thiết bị lấy từ token (BE-01, BE-03).
    Giữ nguyên hình dạng JSON của API nhưng không lặng lẽ sửa: lệch là lỗi agent hoặc giả mạo -> 403.
    """
    if device_id is not None and str(device_id) != device.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="device_id trong yêu cầu không khớp với Access Token của thiết bị.",
        )
    if child_id is not None and int(child_id) != device.child_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="child_id trong yêu cầu không khớp với hồ sơ trẻ của thiết bị.",
        )


def verify_child_ownership(db: Session, child_id: int, current_user: User) -> Child:
    """
    Kiểm tra chặt chẽ `child.parent_id == current_user.id` để chống lỗ hổng IDOR (Mục F5 BẮT BUỘC).
    Phụ huynh A tuyệt đối không thể xem hoặc sửa dữ liệu của con Phụ huynh B.
    """
    child = db.query(Child).filter(Child.id == child_id).first()
    if not child:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy hồ sơ trẻ (child_id={child_id}).")
    if child.parent_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Truy cập bị từ chối (IDOR Protection): Hồ sơ trẻ không thuộc quyền quản lý của bạn.",
        )
    return child


def verify_child_view_or_parent_access(
    child_id: int,
    request: Request,
    db: Session = Depends(get_db),
    ogk_session: Optional[str] = Cookie(default=None),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_child_view_token: Optional[str] = Header(default=None, alias="X-Child-View-Token"),
) -> Child:
    """
    Cho phép truy cập dữ liệu minh bạch (Báo cáo F3, Nhật ký Audit NT5, Chính sách hiện hành):
    1. Bởi Phụ huynh sở hữu hồ sơ trẻ (`child.parent_id == current_user.id`).
    2. Hoặc bởi Thiết bị (Agent) thuộc về `child_id` đó.
    3. Hoặc bởi chính Trẻ thông qua `child_view_token` chỉ đọc (vai trò `child-view` - NT5).
    """
    child = db.query(Child).filter(Child.id == child_id).first()
    if not child:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy hồ sơ trẻ (child_id={child_id}).")

    # Cách 1: Kiểm tra child_view_token qua query param hoặc header (Vai trò child-view chỉ đọc - NT5)
    query_child_token = request.query_params.get("child_view_token") or x_child_view_token
    if query_child_token and hmac.compare_digest(query_child_token, child.child_view_token):
        return child

    # Cách 2: Kiểm tra JWT (Parent Session hoặc Device Access Token)
    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif ogk_session:
        token = ogk_session

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cần đăng nhập Phụ huynh, Token Thiết bị hoặc Child-View Token.")

    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token xác thực không hợp lệ hoặc đã hết hạn.")

    token_type = payload.get("type")
    if token_type == "parent_session":
        jti = payload.get("jti")
        if jti not in ACTIVE_SESSIONS:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên đăng nhập đã bị hủy.")
        user_id = int(payload.get("sub", 0))
        if child.parent_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Truy cập bị từ chối (IDOR Protection): Hồ sơ trẻ không thuộc quyền quản lý của bạn.",
            )
        return child

    if token_type == "device_access":
        device_id = str(payload.get("sub", ""))
        device = db.query(Device).filter(Device.id == device_id, Device.is_revoked == False).first()
        if not device or device.child_id != child.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Thiết bị không có quyền truy cập hồ sơ của trẻ khác.",
            )
        return child

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Loại token không được phép truy cập.")
