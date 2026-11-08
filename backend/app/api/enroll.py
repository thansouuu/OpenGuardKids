"""
Module: routers/enroll.py
Mục đích: Ghép đôi Thiết bị & Quản lý Định danh Agent (Mục 2.3 & F5):
  - POST /api/v1/enroll/generate-code : Phụ huynh sinh mã ghép đôi 8 ký tự (hạn 10 phút, xác nhận NĐ 13/2023).
  - POST /api/v1/enroll/pair          : Agent đổi mã 8 ký tự lấy Access Token (15p), Refresh Token,
                                        khóa bí mật HMAC và gói Policy khởi tạo có chữ ký HMAC-SHA256.
  - POST /api/v1/enroll/refresh       : Agent làm mới Access Token mỗi 15 phút (từ chối nếu đã thu hồi).
  - POST /api/v1/enroll/revoke/{id}   : Phụ huynh thu hồi quyền truy cập của một thiết bị.
"""

import datetime
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Device, EnrollmentCode, User
from app.api.policy import (
    build_signable_policy_payload,
    ensure_default_policy_for_child,
    get_child_hmac_secret,
    serialize_policy_response,
)
from app.schemas import (
    DevicePairRequest,
    DeviceRefreshRequest,
    EnrollmentCodeResponse,
    GenerateEnrollmentCodeRequest,
)
from app.core.security import (
    compute_policy_hmac,
    create_device_tokens,
    encrypt_secret,
    get_current_parent,
    hash_refresh_token,
    verify_child_ownership,
)
from app.core.rate_limit import PAIR_LIMIT, REFRESH_LIMIT, rate_limit
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1/enroll", tags=["Device Enrollment & Pairing (2.3, F5)"])

ENROLL_CODE_TTL_MINUTES = 10
ALPHABET_8 = string.ascii_uppercase + string.digits


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _generate_unique_8char_code(db: Session) -> str:
    """
    Sinh mã ghép đôi đúng 8 ký tự chữ-số ngẫu nhiên (VD: 'K7Q2M9XA').
    BE-08: trước đây tiền tố cố định 'OGK' chỉ còn 5 ký tự ngẫu nhiên (36^5 ≈ 60 triệu khả năng);
    nay cả 8 ký tự đều ngẫu nhiên (36^8 ≈ 2.8 nghìn tỷ), kết hợp giới hạn tần suất /enroll/pair.
    """
    for _ in range(20):
        candidate = "".join(secrets.choice(ALPHABET_8) for _ in range(8))
        exists = db.query(EnrollmentCode).filter(EnrollmentCode.code == candidate).first()
        if not exists:
            return candidate
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Không sinh được mã ghép đôi duy nhất, vui lòng thử lại.",
    )


def _generate_unique_device_id(db: Session) -> str:
    """
    BE-14: `device_id` là khóa chính và xuất hiện trong URL WebSocket. Trước đây chỉ 32 bit (`token_hex(4)`):
    dễ đoán và trùng sẽ làm INSERT lỗi HTTP 500. Nay dùng 96 bit ngẫu nhiên (`token_urlsafe(12)`, 16 ký tự)
    và kiểm tra trùng trước khi ghi.
    """
    for _ in range(5):
        candidate = f"dev_{secrets.token_urlsafe(12)}"
        if not db.query(Device.id).filter(Device.id == candidate).first():
            return candidate
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Không sinh được mã thiết bị duy nhất, vui lòng thử ghép đôi lại.",
    )


@router.post("/generate-code", response_model=EnrollmentCodeResponse, status_code=status.HTTP_201_CREATED)
def generate_enrollment_code(
    payload: GenerateEnrollmentCodeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Phụ huynh tạo mã ghép đôi 8 ký tự trên Dashboard (Mục 2.3):
    - Kiểm tra chống IDOR (`child.parent_id == current_user.id`).
    - Bắt buộc `consent_confirmed == True` (Nghị định 13/2023/NĐ-CP).
    - Mã có hiệu lực đúng 10 phút (600 giây) và chỉ dùng 1 lần.
    """
    child = verify_child_ownership(db, payload.child_id, current_user)
    code_str = _generate_unique_8char_code(db)
    expires_at = _utcnow() + datetime.timedelta(minutes=ENROLL_CODE_TTL_MINUTES)

    enroll_record = EnrollmentCode(
        child_id=child.id,
        code=code_str,
        consent_confirmed=payload.consent_confirmed,
        expires_at=expires_at,
        is_used=False,
    )
    db.add(enroll_record)
    db.commit()
    db.refresh(enroll_record)

    return EnrollmentCodeResponse(
        code=enroll_record.code,
        child_id=child.id,
        consent_confirmed=enroll_record.consent_confirmed,
        expires_at=enroll_record.expires_at.isoformat() + "Z",
        expires_in_seconds=ENROLL_CODE_TTL_MINUTES * 60,
    )


@router.post("/pair", dependencies=[Depends(rate_limit("pair", PAIR_LIMIT))])  # BE-08: chống dò mã ghép đôi
def pair_device(payload: DevicePairRequest, db: Session = Depends(get_db)):
    """
    OGK-Agent gọi khi cài đặt trên máy con để ghép đôi bằng mã 8 ký tự (Mục 2.3 & F5):
    - Kiểm tra mã tồn tại, chưa sử dụng (`is_used == False`) và chưa hết hạn 10 phút.
    - Tạo bản ghi `Device` với khóa bí mật HMAC được mã hóa AES-GCM và `refresh_token_hash`.
    - Trả về `device_id`, `child_id`, `access_token` (15 phút), `refresh_token`, `hmac_secret`, và `policy`.
    """
    clean_code = payload.code.strip().upper()
    enroll_record = db.query(EnrollmentCode).filter(EnrollmentCode.code == clean_code).first()
    if not enroll_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mã ghép đôi 8 ký tự không tồn tại.",
        )

    if enroll_record.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mã ghép đôi này đã được sử dụng.",
        )

    now = _utcnow()
    if enroll_record.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mã ghép đôi đã hết hạn (quá 10 phút). Vui lòng tạo mã mới trên Dashboard.",
        )

    # Đánh dấu mã đã sử dụng (One-Time Code)
    enroll_record.is_used = True
    child = enroll_record.child

    # Đồng bộ khóa bí mật HMAC cho các thiết bị của cùng child_id để chữ ký Policy luôn nhất quán
    existing_device = (
        db.query(Device)
        .filter(Device.child_id == child.id, Device.is_revoked == False)
        .order_by(Device.id.asc())
        .first()
    )
    if existing_device:
        hmac_secret_plain = get_child_hmac_secret(db, child.id)
    else:
        hmac_secret_plain = "hmac_" + secrets.token_hex(24)

    device_id = _generate_unique_device_id(db)
    tokens = create_device_tokens(device_id=device_id, child_id=child.id)

    new_device = Device(
        id=device_id,
        child_id=child.id,
        device_name=payload.device_name.strip(),
        device_fingerprint=payload.device_fingerprint.strip(),
        refresh_token_hash=tokens["refresh_token_hash"],
        shared_hmac_secret_enc=encrypt_secret(hmac_secret_plain),
        is_revoked=False,
        is_online=True,
        last_heartbeat_at=now,
        policy_version_ack=1,
    )
    db.add(new_device)
    db.commit()
    db.refresh(new_device)

    policy = ensure_default_policy_for_child(db, child)
    signable = build_signable_policy_payload(policy)
    policy.hmac_signature = compute_policy_hmac(signable, hmac_secret_plain)
    db.commit()

    policy_dict = serialize_policy_response(policy, hmac_secret_plain)

    return {
        "device_id": new_device.id,
        "child_id": child.id,
        "child_view_token": child.child_view_token,
        "access_token": tokens["access_token"],
        "expires_in": tokens["expires_in"],
        "refresh_token": tokens["refresh_token"],
        "hmac_secret": hmac_secret_plain,
        "policy": policy_dict,
    }


@router.post("/refresh", dependencies=[Depends(rate_limit("refresh", REFRESH_LIMIT))])  # BE-08
def refresh_device_token(payload: DeviceRefreshRequest, db: Session = Depends(get_db)):
    """
    Agent gọi định kỳ mỗi 15 phút để làm mới Access Token bằng Refresh Token (Mục F5):
    - Kiểm tra thiết bị chưa bị thu hồi (`is_revoked == False`).
    - Đối chiếu bản băm SHA-256 của Refresh Token (`refresh_token_hash`).
    - Cấp Access Token mới (hạn 15 phút = 900s) và xoay vòng Refresh Token.
    """
    device = db.query(Device).filter(Device.id == payload.device_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thiết bị.")

    if device.is_revoked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Thiết bị đã bị Phụ huynh thu hồi quyền truy cập (revoked).",
        )

    incoming_hash = hash_refresh_token(payload.refresh_token)
    if not secrets.compare_digest(incoming_hash, device.refresh_token_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh Token không hợp lệ hoặc đã được thay thế.",
        )

    new_tokens = create_device_tokens(device_id=device.id, child_id=device.child_id)
    device.refresh_token_hash = new_tokens["refresh_token_hash"]
    db.commit()

    return {
        "device_id": device.id,
        "child_id": device.child_id,
        "access_token": new_tokens["access_token"],
        "expires_in": new_tokens["expires_in"],
        "refresh_token": new_tokens["refresh_token"],
    }


@router.post("/revoke/{device_id}")
async def revoke_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Phụ huynh thu hồi (gỡ bỏ) một thiết bị của con (Mục F5).
    WebSocket chỉ kiểm tra token lúc kết nối (BE-02), nên phải chủ động đóng kết nối đang mở của thiết bị này,
    nếu không máy đã bị thu hồi vẫn tiếp tục nhận lệnh trên kết nối cũ.
    """
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thiết bị.")

    verify_child_ownership(db, device.child_id, current_user)
    device.is_revoked = True
    device.is_online = False
    db.commit()
    ws_closed = await ws_manager.close_device(device_id, reason="DEVICE_REVOKED")
    return {
        "message": f"Đã thu hồi thiết bị {device_id} thành công.",
        "device_id": device_id,
        "is_revoked": True,
        "ws_closed": ws_closed,
    }
