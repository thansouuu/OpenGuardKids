"""
Module: models.py
Mục đích: Khai báo 8 bảng CSDL theo đặc tả F1-F5 và nguyên tắc đạo đức NT1-NT6:
  1. users            : Tài khoản Phụ huynh / Quản trị (Argon2id, khóa 15p sau 5 lần sai, TOTP)
  2. children         : Hồ sơ Trẻ em (1 Phụ huynh : n Trẻ, chống IDOR, child_view_token)
  3. devices          : Thiết bị của Trẻ (n Trẻ : m Thiết bị, khóa HMAC mã hóa AES-GCM)
  4. enrollment_codes : Mã ghép đôi 8 ký tự (hết hạn sau 10 phút, ghi nhận đồng ý NĐ 13/2023)
  5. policies         : Chính sách kiểm soát có đánh số phiên bản & chữ ký HMAC-SHA256
  6. events           : Lược đồ sự kiện đúng 7 trường chuẩn F3 + idempotency_key chống trùng
  7. unlock_requests  : Yêu cầu xin thêm giờ / mở web bị chặn nhầm của trẻ (NT3)
  8. audit_logs       : Nhật ký kiểm toán minh bạch 2 chiều (F4 & NT5)
"""

import datetime
from typing import Dict, Any
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class User(Base):
    """Bảng 2.1: Tài khoản Phụ huynh / Quản trị (Mục F4, F5)."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(512), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(32), default="parent", nullable=False)  # "parent", "child-view", "admin"
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    totp_secret = Column(String(512), nullable=True)  # Mã hóa AES-GCM khi lưu
    created_at = Column(DateTime, default=_utcnow, nullable=False)

    children = relationship("Child", back_populates="parent", cascade="all, delete-orphan")


class Child(Base):
    """Bảng 2.2: Hồ sơ Trẻ em (Mô hình 1 Phụ huynh : n Trẻ - Mục F4)."""
    __tablename__ = "children"

    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    child_name = Column(String(255), nullable=False)
    birth_year = Column(Integer, nullable=True)
    age_group = Column(String(16), default="6-11", nullable=False)  # "6-11" hoặc "12-15"
    child_view_token = Column(String(128), unique=True, nullable=False, index=True)

    parent = relationship("User", back_populates="children")
    devices = relationship("Device", back_populates="child", cascade="all, delete-orphan")
    enrollment_codes = relationship("EnrollmentCode", back_populates="child", cascade="all, delete-orphan")
    policy = relationship("Policy", back_populates="child", uselist=False, cascade="all, delete-orphan")
    events = relationship("Event", back_populates="child", cascade="all, delete-orphan")
    unlock_requests = relationship("UnlockRequest", back_populates="child", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="child", cascade="all, delete-orphan")


class Device(Base):
    """Bảng 2.3: Thiết bị của Trẻ (Mô hình n Trẻ : m Thiết bị - Mục 2.3, F4, F5)."""
    __tablename__ = "devices"

    id = Column(String(64), primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name = Column(String(255), nullable=False)
    device_fingerprint = Column(String(255), nullable=False)
    refresh_token_hash = Column(String(255), nullable=False)
    shared_hmac_secret_enc = Column(String(512), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    is_online = Column(Boolean, default=False, nullable=False)
    last_heartbeat_at = Column(DateTime, nullable=True)
    policy_version_ack = Column(Integer, default=0, nullable=False)
    entertainment_used_sec = Column(Integer, default=0, nullable=False)
    study_used_sec = Column(Integer, default=0, nullable=False)
    # Agent có đang ở chế độ THỰC THI (--enforce: khóa máy, kết thúc ứng dụng) hay chế độ an toàn/thử (chỉ thông báo)
    enforcing = Column(Boolean, default=False, nullable=False)

    child = relationship("Child", back_populates="devices")
    events = relationship("Event", back_populates="device", cascade="all, delete-orphan")
    unlock_requests = relationship("UnlockRequest", back_populates="device", cascade="all, delete-orphan")


class EnrollmentCode(Base):
    """Bảng 2.4: Mã ghép đôi 8 ký tự (Hạn 10 phút - Mục 2.3)."""
    __tablename__ = "enrollment_codes"

    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(8), unique=True, nullable=False, index=True)
    consent_confirmed = Column(Boolean, default=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)

    child = relationship("Child", back_populates="enrollment_codes")


class Policy(Base):
    """Bảng 2.5: Chính sách kiểm soát có đánh số phiên bản & ký HMAC (Mục F1, F2, F4)."""
    __tablename__ = "policies"

    id = Column(String(64), primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    version = Column(Integer, default=1, nullable=False)
    weekday_limit_minutes = Column(Integer, default=60, nullable=False)
    weekend_limit_minutes = Column(Integer, default=120, nullable=False)
    curfew_enabled = Column(Boolean, default=True, nullable=False)
    curfew_start = Column(String(8), default="22:00", nullable=False)
    curfew_end = Column(String(8), default="06:00", nullable=False)
    weekly_schedule_json = Column(Text, nullable=False)
    app_budgets_json = Column(Text, nullable=False)
    app_rules_json = Column(Text, nullable=False)
    web_categories_json = Column(Text, nullable=False)
    safesearch_enabled = Column(Boolean, default=True, nullable=False)
    custom_blacklist_json = Column(Text, nullable=False)
    custom_whitelist_json = Column(Text, nullable=False)
    # NC-1: giải trí tối đa khi máy mất kết nối quá hạn; NC-4: nhắc nghỉ giải lao (0 = tắt)
    offline_weekday_limit_minutes = Column(Integer, default=30, nullable=False)
    offline_weekend_limit_minutes = Column(Integer, default=45, nullable=False)
    break_reminder_minutes = Column(Integer, default=0, nullable=False)
    break_length_minutes = Column(Integer, default=5, nullable=False)
    # NT4: lời phụ huynh tự viết, hiện cho trẻ khi bị chặn: {"categories": {...}, "domains": {...}}
    block_reasons_json = Column(Text, default="{}", nullable=False)
    hmac_signature = Column(String(128), nullable=False)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)

    child = relationship("Child", back_populates="policy")


class Event(Base):
    """
    Bảng 2.6: Lược đồ sự kiện 7 trường BẮT BUỘC (Mục F3 & NT2).
    Chỉ lưu đúng 7 trường dữ liệu nghiệp vụ: ts, device_id, child_id, type, subject, duration_sec, policy_id
    (+ id nội bộ và idempotency_key để chống ghi trùng khi đồng bộ offline theo lô).
    TUYỆT ĐỐI KHÔNG có cột window_title, full_url, keystroke, screenshot.
    """
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)
    ts = Column(Integer, nullable=False, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(32), nullable=False, index=True)
    subject = Column(String(255), nullable=False)
    duration_sec = Column(Integer, default=0, nullable=False)
    policy_id = Column(String(64), nullable=False)

    device = relationship("Device", back_populates="events")
    child = relationship("Child", back_populates="events")

    def to_f3_dict(self) -> Dict[str, Any]:
        """Xuất đúng 7 trường sự kiện chuẩn F3."""
        return {
            "ts": self.ts,
            "device_id": self.device_id,
            "child_id": self.child_id,
            "type": self.type,
            "subject": self.subject,
            "duration_sec": self.duration_sec,
            "policy_id": self.policy_id,
        }


class UnlockRequest(Base):
    """Bảng 2.7: Yêu cầu xin thêm giờ / mở web bị chặn nhầm của trẻ (NT3 & F3)."""
    __tablename__ = "unlock_requests"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    request_type = Column(String(32), nullable=False)  # "TIME_EXTENSION" hoặc "UNBLOCK_DOMAIN"
    subject = Column(String(255), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(String(32), default="PENDING", nullable=False)  # "PENDING", "APPROVED", "REJECTED"
    parent_response_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)

    device = relationship("Device", back_populates="unlock_requests")
    child = relationship("Child", back_populates="unlock_requests")


class AuditLog(Base):
    """Bảng 2.8: Nhật ký kiểm toán minh bạch 2 chiều (Mục F4 & NT5)."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name = Column(String(255), nullable=False)
    ip_address = Column(String(64), nullable=False)
    action = Column(String(128), nullable=False)
    old_value_json = Column(Text, nullable=False)
    new_value_json = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=_utcnow, nullable=False, index=True)

    child = relationship("Child", back_populates="audit_logs")


# ==============================================================================
# TÍNH NĂNG NÂNG CAO (NC-4, NC-5, NC-7, NC-11a)
# ==============================================================================
class Reminder(Base):
    """NC-4: nhắc nhở do phụ huynh đặt cho trẻ ("còn N phút cho việc ___"). Nhắc nhở trẻ tự đặt chỉ nằm trên máy trẻ."""
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(60), nullable=False)
    due_at = Column(DateTime, nullable=False)
    remind_before_json = Column(Text, nullable=False)  # danh sách phút nhắc trước, VD [10, 5, 1]
    created_at = Column(DateTime, default=_utcnow, nullable=False)


class Task(Base):
    """NC-7: nhiệm vụ phụ huynh giao; trẻ báo xong, phụ huynh duyệt thì thưởng thêm phút."""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(80), nullable=False)
    reward_minutes = Column(Integer, nullable=False)
    status = Column(String(16), default="ASSIGNED", nullable=False)  # ASSIGNED, CLAIMED, APPROVED, REJECTED
    child_note = Column(String(200), nullable=True)
    parent_note = Column(String(500), nullable=True)
    claimed_device_id = Column(String(64), ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    claimed_at = Column(DateTime, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)


class ParentMessage(Base):
    """
    Lời nhắn khẩn một chiều của phụ huynh gửi tới máy con (chỉ chữ, không âm thanh / hình ảnh). Trẻ trả lời bằng một
    trong vài câu soạn sẵn. Nội dung chịu thời hạn 90 ngày và nút xóa dữ liệu; nhật ký kiểm toán chỉ ghi mã tin.
    """
    __tablename__ = "parent_messages"

    id = Column(Integer, primary_key=True, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_name = Column(String(255), nullable=False)
    text = Column(String(300), nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)
    delivered_at = Column(DateTime, nullable=True)  # lần đầu một máy con tải được tin
    read_at = Column(DateTime, nullable=True)
    reply_code = Column(String(16), nullable=True)  # READ, ON_IT, NEED_TALK
    read_device_id = Column(String(64), ForeignKey("devices.id", ondelete="SET NULL"), nullable=True)


class Notification(Base):
    """NC-5: thông báo cho phụ huynh (yêu cầu của trẻ, nhiệm vụ đã xong, thiết bị mất kết nối, can thiệp đồng hồ...)."""
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    parent_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id = Column(String(64), nullable=True)  # chỉ để chống lặp 1 giờ / (thiết bị, loại)
    kind = Column(String(32), nullable=False)
    message = Column(String(300), nullable=False)
    created_at = Column(DateTime, default=_utcnow, nullable=False, index=True)
    read_at = Column(DateTime, nullable=True)


class PendingCommand(Base):
    """
    D3: lệnh khẩn (LOCK_NOW, UNLOCK, ADD_TIME, WIPE_LOCAL_CACHE, SYNC_POLICY...) chưa tới được máy con vì WebSocket đang ngắt.
    Lưu trong CSDL (trước đây nằm trong RAM) để máy chủ khởi động lại không làm mất lệnh; trả về ở heartbeat kế tiếp
    hoặc đẩy ngay khi máy con kết nối lại. `device_id` không đặt khóa ngoại: xóa/thu hồi thiết bị thì
    `ws_manager.close_device` tự dọn, và hàng chờ không được làm hỏng luồng gửi lệnh vì một ràng buộc.
    """
    __tablename__ = "pending_commands"

    id = Column(Integer, primary_key=True, autoincrement=True)  # thứ tự gửi = thứ tự xếp hàng
    device_id = Column(String(64), nullable=False, index=True)
    command_id = Column(String(32), nullable=False)
    command_type = Column(String(32), nullable=False)
    payload_json = Column(Text, nullable=False, default="{}")
    issued_at = Column(Integer, nullable=False)  # epoch giây, như trong phong bì lệnh gửi agent


class PasswordReset(Base):
    """
    Token đặt lại mật khẩu (NC-11a "Quên mật khẩu"). CHỈ lưu băm SHA-256 của token (không lưu token gốc);
    sống 30 phút, dùng một lần. `failed_attempts` đếm lần nhập sai mã TOTP với token này (quá 5 lần thì hủy token).
    """
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    failed_attempts = Column(Integer, default=0, nullable=False)
    requested_ip = Column(String(64), nullable=True)
