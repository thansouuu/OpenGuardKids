"""
Module: routers/policy.py
Mục đích: Quản lý Chính sách kiểm soát (F1, F2, F4):
  - GET /api/v1/policy/{child_id} : Lấy gói chính sách kèm version & chữ ký toàn vẹn HMAC-SHA256.
  - PUT /api/v1/policy/{child_id} : Cập nhật chính sách, kiểm tra chống IDOR, tăng version += 1,
                                    ký lại HMAC-SHA256, ghi Audit Log (kèm IP, old_value, new_value)
                                    và bắn thông báo qua WebSocket xuống Agent (< 5 giây).
"""

import datetime
import hashlib
import hmac
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core import config
from app.core.database import get_db
from app.models import AuditLog, Child, Device, Policy, User
from app.schemas import (
    DEFAULT_WEB_CATEGORIES,
    PERMANENT_WHITELIST_NT6,
    PolicyResponse,
    PolicyUpdateRequest,
    build_default_7x48_schedule,
)
from app.core.security import (
    compute_policy_hmac,
    decrypt_secret,
    get_current_parent,
    verify_child_ownership,
    verify_child_view_or_parent_access,
)
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1/policy", tags=["Policy & HMAC Integrity (F1, F2, F4)"])

def _server_policy_secret_for_child(child_id: int) -> str:
    """
    BE-09: khóa ký chính sách khi trẻ chưa có thiết bị nào. Trước đây là chuỗi đoán được
    `"<khóa mặc định>_child_<id>"`; nay suy ra bằng HMAC từ khóa máy chủ (chỉ có trong biến môi trường).
    """
    return hmac.new(
        config.DEFAULT_POLICY_HMAC_SECRET.encode("utf-8"),
        f"policy-child:{child_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_child_hmac_secret(db: Session, child_id: int) -> str:
    """
    Lấy khóa bí mật HMAC của thiết bị thuộc `child_id` (đã giải mã AES-GCM).
    Nếu trẻ chưa ghép đôi thiết bị nào, dùng khóa mặc định của máy chủ.
    """
    device = (
        db.query(Device)
        .filter(Device.child_id == child_id, Device.is_revoked == False)
        .order_by(Device.id.asc())
        .first()
    )
    if device and device.shared_hmac_secret_enc:
        try:
            return decrypt_secret(device.shared_hmac_secret_enc)
        except Exception:
            pass
    return _server_policy_secret_for_child(child_id)


def policy_version_label(policy: Policy) -> str:
    """
    BE-15: nhãn `policy_id` theo phiên bản (VD: `pol_child3_v5`) dùng trong API, chữ ký HMAC và cột `events.policy_id`.
    Trước đây chính khóa chính `policies.id` bị đổi tên mỗi lần cập nhật nên khóa chính không ổn định;
    nay khóa chính cố định (`pol_child3`), phiên bản nằm ở cột `version`, nhãn được tính từ 2 giá trị đó.
    """
    return f"pol_child{policy.child_id}_v{policy.version}"


def build_signable_policy_payload(policy: Policy) -> Dict[str, Any]:
    """
    Tạo gói dữ liệu chính sách chuẩn hóa để tính chữ ký HMAC-SHA256 (F4).
    Khớp trực tiếp với `PolicyRuleEngine.compute_policy_hmac` và `verify_and_update_policy` của Agent.
    """
    payload = {
        "policy_id": policy_version_label(policy),
        "child_id": policy.child_id,
        "version": policy.version,
        "weekday_limit_minutes": policy.weekday_limit_minutes,
        "weekend_limit_minutes": policy.weekend_limit_minutes,
        "curfew_enabled": policy.curfew_enabled,
        "curfew_start": policy.curfew_start,
        "curfew_end": policy.curfew_end,
        "weekly_schedule": json.loads(policy.weekly_schedule_json),
        "app_budgets": json.loads(policy.app_budgets_json),
        "app_rules": json.loads(policy.app_rules_json),
        "active_categories": json.loads(policy.web_categories_json),
        "safesearch_enabled": policy.safesearch_enabled,
        "custom_blacklist": json.loads(policy.custom_blacklist_json),
        "custom_whitelist": json.loads(policy.custom_whitelist_json),
        "permanent_whitelist_nt6": PERMANENT_WHITELIST_NT6,
        # NC-1, NC-4: nằm trong phần ký HMAC; agent ký các khóa này khi gói chính sách có chúng
        "offline_weekday_limit_minutes": policy.offline_weekday_limit_minutes,
        "offline_weekend_limit_minutes": policy.offline_weekend_limit_minutes,
        "break_reminder_minutes": policy.break_reminder_minutes,
        "break_length_minutes": policy.break_length_minutes,
    }
    # Chỉ đưa vào phần ký khi có nội dung: agent đời cũ không biết khóa này vẫn xác thực được chữ ký
    reasons = json.loads(policy.block_reasons_json or "{}")
    if reasons:
        payload["block_reasons"] = reasons
    return payload


def serialize_policy_response(policy: Policy, secret_key: str) -> Dict[str, Any]:
    """Đóng gói Policy trả về cho API kèm chữ ký `hmac_signature`."""
    signable = build_signable_policy_payload(policy)
    signature = compute_policy_hmac(signable, secret_key)
    updated_str = (
        policy.updated_at.isoformat() + "Z"
        if isinstance(policy.updated_at, datetime.datetime)
        else str(policy.updated_at)
    )
    return {
        **signable,
        "hmac_signature": signature,
        "updated_at": updated_str,
    }


def _categories_for_age_group(age_group: str) -> Dict[str, bool]:
    """Chính sách lọc web mặc định theo độ tuổi (F2 BẮT BUỘC: 6-11 tuổi vs 12-15 tuổi)."""
    if age_group == "6-11":
        return {
            "education": False,
            "entertainment": False,
            "social": True,
            "games": True,
            "inappropriate": True,
            "doh": True,
        }
    return {
        "education": False,
        "entertainment": False,
        "social": False,
        "games": False,
        "inappropriate": True,
        "doh": True,
    }


def ensure_default_policy_for_child(db: Session, child: Child) -> Policy:
    """Khởi tạo chính sách mặc định (version 1, ký HMAC-SHA256) cho trẻ nếu chưa có."""
    existing = db.query(Policy).filter(Policy.child_id == child.id).first()
    if existing:
        return existing

    default_schedule = build_default_7x48_schedule()
    default_budgets = {"STUDY": None, "ENTERTAINMENT": 60, "GAMES": 45}
    # Chưa có mã băm thật của file .exe nên để trống: agent khớp theo tên tiến trình (FE-06)
    default_app_rules = [
        {
            "process_name": "code.exe",
            "sha256": "",
            "action": "ALLOW",
            "category": "STUDY",
        },
        {
            "process_name": "valorant.exe",
            "sha256": "",
            "action": "TIME_LIMIT",
            "category": "GAMES",
        },
        {
            "process_name": "restricted-game-sim.exe",
            "sha256": "",
            "action": "BLOCK",
            "category": "INAPPROPRIATE",
        },
    ]
    default_categories = _categories_for_age_group(child.age_group or "6-11")

    policy = Policy(
        id=f"pol_child{child.id}",  # BE-15: khóa chính cố định, không đổi theo phiên bản
        child_id=child.id,
        version=1,
        weekday_limit_minutes=60 if (child.age_group or "6-11") == "6-11" else 90,
        weekend_limit_minutes=120 if (child.age_group or "6-11") == "6-11" else 180,
        curfew_enabled=True,
        curfew_start="22:00",
        curfew_end="06:00",
        weekly_schedule_json=json.dumps(default_schedule),
        app_budgets_json=json.dumps(default_budgets),
        app_rules_json=json.dumps(default_app_rules),
        web_categories_json=json.dumps(default_categories),
        safesearch_enabled=True,
        # Q11: để trống. Các tên miền mô phỏng vốn đã thuộc nhóm "không phù hợp lứa tuổi"; đặt sẵn chúng ở đây khiến phụ
        # huynh tắt nhóm đó mà chúng vẫn bị chặn (danh sách chặn riêng được xét trước nhóm phân loại).
        custom_blacklist_json=json.dumps([]),
        custom_whitelist_json=json.dumps(["hcmus.edu.vn", "scratch.mit.edu"]),
        hmac_signature="",
    )
    secret_key = get_child_hmac_secret(db, child.id)
    signable = build_signable_policy_payload(policy)
    policy.hmac_signature = compute_policy_hmac(signable, secret_key)

    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy


@router.get("/{child_id}", response_model=PolicyResponse, response_model_exclude_none=True)
def get_policy(
    child_id: int,
    db: Session = Depends(get_db),
    child: Child = Depends(verify_child_view_or_parent_access),
):
    """
    Lấy gói chính sách hiện hành của `child_id` kèm số phiên bản (`version`)
    và chữ ký toàn vẹn `hmac_signature` (HMAC-SHA256 - Mục F4).
    """
    policy = ensure_default_policy_for_child(db, child)
    secret_key = get_child_hmac_secret(db, child.id)
    response_data = serialize_policy_response(policy, secret_key)
    if policy.hmac_signature != response_data["hmac_signature"]:
        policy.hmac_signature = response_data["hmac_signature"]
        db.commit()
    return response_data


@router.put("/{child_id}", response_model=PolicyResponse, response_model_exclude_none=True)
async def update_policy(
    child_id: int,
    payload: PolicyUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_parent),
):
    """
    Phụ huynh cập nhật chính sách kiểm soát cho con:
    1. Kiểm tra chống IDOR (`child.parent_id == current_user.id`).
    2. Tăng `version += 1` (nhãn `policy_id` = `pol_child<id>_v<version>`, khóa chính giữ nguyên - BE-15).
    3. Ký lại chữ ký toàn vẹn `hmac_signature` (HMAC-SHA256).
    4. Ghi nhận vào bảng `audit_logs` (ai, lúc nào, từ IP nào, giá trị cũ, giá trị mới - F4 & NT5).
    5. Bắn thông báo đồng bộ chính sách qua WebSocket xuống các thiết bị của trẻ (< 5 giây).
    """
    child = verify_child_ownership(db, child_id, current_user)
    policy = ensure_default_policy_for_child(db, child)

    old_snapshot = build_signable_policy_payload(policy)

    if payload.apply_age_preset:
        child.age_group = payload.apply_age_preset
        preset_cats = _categories_for_age_group(payload.apply_age_preset)
        policy.web_categories_json = json.dumps(preset_cats)
        policy.safesearch_enabled = True

    if payload.weekday_limit_minutes is not None:
        policy.weekday_limit_minutes = payload.weekday_limit_minutes
    if payload.weekend_limit_minutes is not None:
        policy.weekend_limit_minutes = payload.weekend_limit_minutes
    if payload.curfew_enabled is not None:
        policy.curfew_enabled = payload.curfew_enabled
    if payload.curfew_start is not None:
        policy.curfew_start = payload.curfew_start
    if payload.curfew_end is not None:
        policy.curfew_end = payload.curfew_end
    if payload.weekly_schedule is not None:
        policy.weekly_schedule_json = json.dumps(payload.weekly_schedule)
    if payload.app_budgets is not None:
        policy.app_budgets_json = json.dumps(payload.app_budgets)
    if payload.app_rules is not None:
        policy.app_rules_json = json.dumps([item.model_dump() for item in payload.app_rules])
    if payload.web_categories is not None:
        current_cats = json.loads(policy.web_categories_json)
        current_cats.update(payload.web_categories)
        policy.web_categories_json = json.dumps(current_cats)
    if payload.safesearch_enabled is not None:
        policy.safesearch_enabled = payload.safesearch_enabled
    if payload.custom_blacklist is not None:
        policy.custom_blacklist_json = json.dumps(payload.custom_blacklist)
    if payload.custom_whitelist is not None:
        policy.custom_whitelist_json = json.dumps(payload.custom_whitelist)
    if payload.block_reasons is not None:
        reasons = json.loads(policy.block_reasons_json or "{}")
        for kind, notes in payload.block_reasons.items():
            merged = {**reasons.get(kind, {}), **notes}
            reasons[kind] = {key: note.strip() for key, note in merged.items() if note.strip()}
        policy.block_reasons_json = json.dumps({k: v for k, v in reasons.items() if v}, ensure_ascii=False)
    for field in (
        "offline_weekday_limit_minutes",
        "offline_weekend_limit_minutes",
        "break_reminder_minutes",
        "break_length_minutes",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(policy, field, value)

    # Tăng version +1 và tính lại chữ ký HMAC-SHA256 (F4 BẮT BUỘC); khóa chính giữ nguyên (BE-15)
    policy.version += 1
    policy.updated_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)

    secret_key = get_child_hmac_secret(db, child.id)
    new_snapshot = build_signable_policy_payload(policy)
    policy.hmac_signature = compute_policy_hmac(new_snapshot, secret_key)

    # Ghi Audit Log minh bạch 2 chiều (F4 & NT5 BẮT BUỘC)
    client_ip = request.client.host if request.client else "127.0.0.1"
    audit_entry = AuditLog(
        child_id=child.id,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        ip_address=client_ip,
        action="UPDATE_POLICY",
        old_value_json=json.dumps(old_snapshot, ensure_ascii=False),
        new_value_json=json.dumps(new_snapshot, ensure_ascii=False),
    )
    db.add(audit_entry)
    db.commit()
    db.refresh(policy)

    response_data = serialize_policy_response(policy, secret_key)

    # Đẩy lệnh cập nhật chính sách tức thì qua WebSocket xuống toàn bộ thiết bị của trẻ (< 5s)
    devices = db.query(Device).filter(Device.child_id == child.id, Device.is_revoked == False).all()
    for dev in devices:
        await ws_manager.send_urgent_to_device(
            device_id=dev.id,
            command_type="SYNC_POLICY",
            payload={
                "policy_version": policy.version,
                "policy": response_data,
            },
        )

    return response_data
