"""
Module: schemas.py
Mục đích: Kiểm tra dữ liệu đầu vào/ra (Pydantic), ép chặt 7 trường sự kiện F3 (NT2),
          tự động cắt gọt URL về tên miền cấp 2 (Second-Level Domain),
          và kiểm tra ma trận lịch tuần 7x48 (độ phân giải 30 phút - F1).
"""

import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

# Danh sách đuôi tên miền cấp 2 phổ biến (đồng bộ với agent/dns_proxy/rules.py)
MULTI_PART_TLDS = {
    "edu.vn", "gov.vn", "com.vn", "org.vn", "net.vn", "int.vn", "ac.vn", "pro.vn", "info.vn", "health.vn",
    "co.uk", "org.uk", "ac.uk", "gov.uk", "co.jp", "ne.jp", "or.jp", "com.au", "edu.au", "gov.au",
    "com.sg", "edu.sg", "com.my", "co.kr", "com.br", "com.cn", "edu.cn",
}

# 9 loại sự kiện chuẩn theo đặc tả mục F3
VALID_F3_EVENT_TYPES = {
    "app_start",
    "app_stop",
    "domain_query",
    "blocked_app",
    "blocked_domain",
    "quota_warning",
    "locked",
    "unlock_request",
    "override_granted",
}

# Danh sách miễn chặn vĩnh viễn theo nguyên tắc NT6 (dùng cho chính sách gửi xuống Agent và kiểm tra BE-12).
# PHẢI trùng với PERMANENT_WHITELIST trong agent/dns_proxy/rules.py (kiểm bằng test): trước đây agent có thêm 8 mục mà
# server không biết, nên phụ huynh chặn vietjack.com thì server nhận nhưng agent lặng lẽ bỏ qua.
PERMANENT_WHITELIST_NT6 = [
    # Cứu hộ, bảo vệ trẻ em & dịch vụ công khẩn cấp
    "111.vn",
    "tongdai111.vn",
    "treem.gov.vn",
    "chinhphu.vn",
    "bocongan.gov.vn",
    "moh.gov.vn",
    "dichvucong.gov.vn",
    # Cổng giáo dục học đường
    "*.edu.vn",
    "*.moet.gov.vn",
    "*.hcmus.edu.vn",
    "*.vnuhcm.edu.vn",
    "*.vnu.edu.vn",
    "k12online.vn",
    "shub.edu.vn",
    "olm.vn",
    "vietjack.com",
    "violet.vn",
    "hocmai.vn",
    "vndoc.com",
    "loigiaihay.com",
    # Hạ tầng thiết yếu của hệ điều hành (đồng bộ giờ, Windows Update)
    "time.windows.com",
    "*.windowsupdate.com",
    "*.update.microsoft.com",
    "*.delivery.mp.microsoft.com",
]

# BE-12: giới hạn danh sách tên miền tùy chỉnh của Phụ huynh
MAX_CUSTOM_DOMAINS = 500
_DOMAIN_LABEL_RE = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def normalize_policy_domain(value: Any, allow_wildcard: bool = True) -> str:
    """
    BE-12: kiểm tra 1 tên miền trong custom_blacklist / custom_whitelist / yêu cầu UNBLOCK_DOMAIN.
    Agent khớp mẫu bằng `fnmatch` (agent/dns_proxy/rules.py), nên `*` trong whitelist sẽ mở TOÀN BỘ web.
    Chỉ chấp nhận:
      - tên miền hợp lệ (nhãn a-z 0-9 '-', tối đa 253 ký tự), có ít nhất 2 nhãn: `example.com`, không phải `com`;
      - nếu `allow_wildcard`: thêm tiền tố `*.` duy nhất ở đầu và vẫn còn >= 2 nhãn: `*.edu.vn`, không phải `*.com`.
    Mọi ký tự đại diện khác (`*`, `?`, `[`...) ở bất kỳ vị trí nào đều bị từ chối.
    """
    if not isinstance(value, str):
        raise ValueError("Tên miền phải là chuỗi.")
    domain = value.strip().lower().rstrip(".")
    if not domain or len(domain) > 253:
        raise ValueError("Tên miền trống hoặc dài quá 253 ký tự.")

    base = domain[2:] if allow_wildcard and domain.startswith("*.") else domain
    labels = base.split(".")
    if len(labels) < 2 or not all(_DOMAIN_LABEL_RE.match(label) for label in labels):
        raise ValueError(
            f"Tên miền '{value}' không hợp lệ: cần dạng 'example.com'"
            + (" hoặc '*.example.com'" if allow_wildcard else "")
            + ", không dùng ký tự đại diện khác."
        )
    return domain


def _domain_scope(pattern: str) -> str:
    """Phạm vi một mẫu tên miền áp lên: `*.edu.vn` và `edu.vn` đều phủ `edu.vn` cùng mọi tên miền con."""
    return pattern[2:] if pattern.startswith("*.") else pattern


def overlaps_permanent_whitelist(domain: str) -> bool:
    """
    True nếu chặn `domain` sẽ chặn trúng 1 tên miền miễn trừ NT6: `hcmus.edu.vn` nằm trong `*.edu.vn`,
    và ngược lại chặn `gov.vn` sẽ phủ cả `bocongan.gov.vn`.
    """
    scope = _domain_scope(domain)
    for rule in PERMANENT_WHITELIST_NT6:
        protected = _domain_scope(rule)
        if scope == protected or scope.endswith("." + protected) or protected.endswith("." + scope):
            return True
    return False


def validate_domain_list(values: List[Any], block_list: bool) -> List[str]:
    """Chuẩn hóa, bỏ trùng và giới hạn số lượng; danh sách chặn không được chạm vào miễn trừ NT6 (BE-12)."""
    if len(values) > MAX_CUSTOM_DOMAINS:
        raise ValueError(f"Mỗi danh sách tối đa {MAX_CUSTOM_DOMAINS} tên miền.")
    cleaned: List[str] = []
    for raw in values:
        domain = normalize_policy_domain(raw)
        if block_list and overlaps_permanent_whitelist(domain):
            raise ValueError(f"Không thể chặn '{domain}': thuộc danh sách miễn trừ vĩnh viễn NT6.")
        if domain not in cleaned:
            cleaned.append(domain)
    return cleaned


# 6 nhóm phân loại website chuẩn mục F2 (+ doh)
DEFAULT_WEB_CATEGORIES = {
    "education": False,
    "entertainment": False,
    "social": True,
    "games": True,
    "inappropriate": True,
    "doh": True,
}


def sanitize_f3_subject(subject: str, event_type: Optional[str] = None) -> str:
    """
    Chuẩn hóa trường `subject` theo đúng yêu cầu NT2 & F3:
    - Tuyệt đối không lưu URL đầy đủ hay đường dẫn hệ thống.
    - Nếu là tiến trình (.exe): cắt bỏ đường dẫn thư mục, chỉ giữ tên file thực thi (VD: 'valorant.exe').
    - Nếu là URL hoặc tên miền: cắt bỏ giao thức (http/https), port, query string, path
      và rút gọn về tên miền cấp 2 (VD: 'https://portal.fit.hcmus.edu.vn/login?u=1' -> 'hcmus.edu.vn',
      'www.sub.facebook.com' -> 'facebook.com').
    """
    if not subject or not subject.strip():
        raise ValueError("Trường subject không được để trống.")

    cleaned = subject.strip()

    # Trường hợp là đường dẫn file thực thi (.exe)
    if cleaned.lower().endswith(".exe") or event_type in ("app_start", "app_stop", "blocked_app"):
        # Cắt bỏ đường dẫn Windows/Unix nếu có, chỉ giữ tên file .exe
        cleaned_exe = cleaned.replace("\\", "/").split("/")[-1].strip().lower()
        return cleaned_exe

    # Trường hợp là các sự kiện hệ thống (quota_warning, locked, unlock_request, override_granted)
    if event_type in ("quota_warning", "locked", "unlock_request", "override_granted") and "://" not in cleaned and "/" not in cleaned and "." not in cleaned:
        return cleaned[:64]

    # Trường hợp là URL hoặc tên miền -> rút gọn về tên miền cấp 2 (Registrable domain)
    lower_val = cleaned.lower()
    if "://" in lower_val:
        lower_val = lower_val.split("://", 1)[1]
    lower_val = lower_val.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].split(":", 1)[0].rstrip(".")

    parts = [p for p in lower_val.split(".") if p]
    if len(parts) <= 1:
        return lower_val
    if len(parts) == 2:
        return ".".join(parts)

    last_two = ".".join(parts[-2:])
    if last_two in MULTI_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def validate_matrix_7x48(matrix: List[List[bool]]) -> List[List[bool]]:
    """
    Kiểm tra ma trận lịch tuần đúng 7 ngày (Thứ 2 -> Chủ Nhật) x 48 khung 30 phút (F1 BẮT BUỘC).
    """
    if not isinstance(matrix, list) or len(matrix) != 7:
        raise ValueError("Ma trận lịch tuần (weekly_schedule) bắt buộc phải có đúng 7 hàng (7 ngày trong tuần).")
    normalized: List[List[bool]] = []
    for day_idx, day_slots in enumerate(matrix):
        if not isinstance(day_slots, list) or len(day_slots) != 48:
            raise ValueError(
                f"Ngày thứ {day_idx + 1} trong weekly_schedule phải có đúng 48 khung 30 phút (nhận được {len(day_slots) if isinstance(day_slots, list) else 'invalid'})."
            )
        if not all(isinstance(slot, bool) for slot in day_slots):
            raise ValueError(f"Mọi phần tử trong weekly_schedule ngày {day_idx + 1} phải là kiểu boolean (true/false).")
        normalized.append([bool(slot) for slot in day_slots])
    return normalized


def build_default_7x48_schedule() -> List[List[bool]]:
    """Khởi tạo ma trận mặc định 7x48: Cho phép từ 06:00 (slot 12) đến 22:00 (slot 44)."""
    return [[12 <= slot < 44 for slot in range(48)] for _ in range(7)]


# ==============================================================================
# 1. SCHEMAS XÁC THỰC & HỒ SƠ GIA ĐÌNH (auth.py)
# ==============================================================================

class ParentRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=10, description="Mật khẩu tối thiểu 10 ký tự (F5)")
    full_name: str = Field(..., min_length=2, max_length=255)
    enable_totp: bool = Field(default=False, description="Tùy chọn bật xác thực 2 yếu tố TOTP (F5)")

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        if len(v) < 10:
            raise ValueError("Mật khẩu phải có ít nhất 10 ký tự theo tiêu chuẩn bảo mật F5.")
        return v


class PasswordForgotRequest(BaseModel):
    """Quên mật khẩu (NC-11a): chỉ cần email. Phản hồi luôn như nhau dù email có tồn tại hay không."""
    email: EmailStr


class PasswordResetRequest(BaseModel):
    """Đặt lại mật khẩu bằng token trong liên kết email. Tài khoản bật TOTP phải kèm `totp_code`."""
    token: str = Field(..., min_length=20, max_length=200)
    new_password: str = Field(..., min_length=10, max_length=256, description="Mật khẩu mới tối thiểu 10 ký tự (F5)")
    totp_code: Optional[str] = Field(default=None, pattern=r"^[0-9]{6}$")


class ParentLoginRequest(BaseModel):
    email: EmailStr
    password: str
    totp_code: Optional[str] = None


class TotpCodeRequest(BaseModel):
    """Mã 6 số từ app Authenticator (bật TOTP 2 lớp, F5)."""
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^[0-9]{6}$")


class TotpDisableRequest(BaseModel):
    """Tắt TOTP cần cả mật khẩu và mã hiện tại, để người mượn phiên đăng nhập không tắt được lớp bảo vệ."""
    password: str
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^[0-9]{6}$")


class ChildCreateRequest(BaseModel):
    child_name: str = Field(..., min_length=1, max_length=255)
    birth_year: int = Field(default=2016, ge=2005, le=2026)
    age_group: str = Field(default="6-11", pattern="^(6-11|12-15)$")


class DeviceSummaryOut(BaseModel):
    device_id: str
    device_name: str
    is_online: bool
    is_revoked: bool
    last_heartbeat_at: Optional[str] = None
    policy_version_ack: int
    entertainment_used_sec: int = 0
    study_used_sec: int = 0
    enforcing: bool = False


class ChildSummaryOut(BaseModel):
    id: int
    child_name: str
    birth_year: Optional[int] = None
    age_group: str
    child_view_token: str
    devices: List[DeviceSummaryOut] = []


class ParentProfileResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    children: List[ChildSummaryOut] = []
    totp_enabled: bool = False  # tài khoản đã bật xác thực 2 lớp (TOTP)
    # FE-04: web chỉ giữ phiên bằng Cookie HttpOnly, tải lại trang thì lấy lại CSRF token của phiên ở đây
    csrf_token: Optional[str] = None


# ==============================================================================
# 2. SCHEMAS GHÉP ĐÔI THIẾT BỊ (enroll.py)
# ==============================================================================

class GenerateEnrollmentCodeRequest(BaseModel):
    child_id: int
    consent_confirmed: bool = Field(
        ...,
        description="Xác nhận sự đồng ý của cha mẹ/người giám hộ theo Nghị định 13/2023/NĐ-CP",
    )

    @field_validator("consent_confirmed")
    @classmethod
    def must_confirm_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Phụ huynh bắt buộc phải xác nhận đồng ý (consent_confirmed=true) theo Nghị định 13/2023.")
        return v


class EnrollmentCodeResponse(BaseModel):
    code: str
    child_id: int
    consent_confirmed: bool
    expires_at: str
    expires_in_seconds: int = 600


class DevicePairRequest(BaseModel):
    code: str = Field(..., min_length=8, max_length=8, description="Mã ghép đôi 8 ký tự")
    device_name: str = Field(..., min_length=1, max_length=255)
    device_fingerprint: str = Field(..., min_length=4, max_length=255)


class DeviceRefreshRequest(BaseModel):
    device_id: str
    refresh_token: str


# ==============================================================================
# 3. SCHEMAS CHÍNH SÁCH KIỂM SOÁT (policy.py)
# ==============================================================================

class AppRuleItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    process_name: str = Field(..., min_length=1, max_length=255)
    # FE-06: để trống nếu phụ huynh chưa có mã băm thật -> agent chỉ khớp theo tên tiến trình.
    # Không tự sinh hash giả: hash phải tính từ chính file .exe thì mới chống được đổi tên file.
    sha256: str = Field(default="", max_length=64, description="Mã băm SHA-256 chống đổi tên file .exe (F2)")
    action: str = Field(default="BLOCK", pattern="^(ALLOW|BLOCK|TIME_LIMIT)$")
    category: str = Field(default="GAMES", pattern="^(STUDY|ENTERTAINMENT|SOCIAL|GAMES|INAPPROPRIATE|SYSTEM)$")
    app_name: str = Field(default="", max_length=255)
    reason: str = Field(default="", max_length=500)

    @field_validator("process_name")
    @classmethod
    def clean_process_name(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("sha256")
    @classmethod
    def validate_sha256_hex(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned and not re.fullmatch(r"[0-9a-f]{64}", cleaned):
            raise ValueError("Mã băm sha256 phải để trống hoặc gồm đúng 64 ký tự thập lục phân (hex).")
        return cleaned


class PolicyUpdateRequest(BaseModel):
    # Từ chối trường lạ (422): gửi sai tên trường (VD: daily_limit_weekday_min) từng trả 200, tăng version
    # mà không đổi gì, nên web tưởng đã lưu trong khi agent không bao giờ nhận được chính sách mới.
    model_config = ConfigDict(extra="forbid")

    weekday_limit_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    weekend_limit_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    curfew_enabled: Optional[bool] = None
    curfew_start: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    curfew_end: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    weekly_schedule: Optional[List[List[bool]]] = None
    app_budgets: Optional[Dict[str, Optional[int]]] = None
    app_rules: Optional[List[AppRuleItem]] = None
    web_categories: Optional[Dict[str, bool]] = None
    safesearch_enabled: Optional[bool] = None
    custom_blacklist: Optional[List[str]] = None
    custom_whitelist: Optional[List[str]] = None
    apply_age_preset: Optional[str] = Field(default=None, pattern="^(6-11|12-15)$")
    # Lời nhắn theo nhóm / tên miền; chuỗi rỗng = xóa lời nhắn đó
    block_reasons: Optional[Dict[str, Dict[str, str]]] = None
    # NC-1: mức an toàn khi mất kết nối; NC-4: nhắc nghỉ giải lao (0 = tắt)
    offline_weekday_limit_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    offline_weekend_limit_minutes: Optional[int] = Field(default=None, ge=0, le=1440)
    break_reminder_minutes: Optional[int] = Field(default=None, ge=0, le=180)
    break_length_minutes: Optional[int] = Field(default=None, ge=1, le=30)

    @field_validator("block_reasons")
    @classmethod
    def check_block_reasons(cls, v):
        if v is None:
            return v
        if set(v) - {"categories", "domains"}:
            raise ValueError("block_reasons chỉ gồm 'categories' và 'domains'.")
        for notes in v.values():
            if len(notes) > 500 or any(len(k) > 253 or len(n) > 300 for k, n in notes.items()):
                raise ValueError("Tối đa 500 lời nhắn, mỗi lời tối đa 300 ký tự.")
        return v

    @field_validator("weekly_schedule")
    @classmethod
    def check_matrix_7x48(cls, v: Optional[List[List[bool]]]) -> Optional[List[List[bool]]]:
        if v is not None:
            return validate_matrix_7x48(v)
        return v

    @field_validator("custom_blacklist")
    @classmethod
    def check_custom_blacklist(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return validate_domain_list(v, block_list=True) if v is not None else v

    @field_validator("custom_whitelist")
    @classmethod
    def check_custom_whitelist(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        return validate_domain_list(v, block_list=False) if v is not None else v


class PolicyResponse(BaseModel):
    policy_id: str
    child_id: int
    version: int
    weekday_limit_minutes: int
    weekend_limit_minutes: int
    curfew_enabled: bool
    curfew_start: str
    curfew_end: str
    weekly_schedule: List[List[bool]]
    app_budgets: Dict[str, Optional[int]]
    app_rules: List[Dict[str, Any]]
    active_categories: Dict[str, bool]
    safesearch_enabled: bool
    custom_blacklist: List[str]
    custom_whitelist: List[str]
    permanent_whitelist_nt6: List[str]
    offline_weekday_limit_minutes: int = 30
    offline_weekend_limit_minutes: int = 45
    break_reminder_minutes: int = 0
    break_length_minutes: int = 5
    block_reasons: Optional[Dict[str, Dict[str, str]]] = None
    hmac_signature: str
    updated_at: str


# ==============================================================================
# 4. SCHEMAS NHỊP TIM, LÔ SỰ KIỆN F3 & LỆNH KHẨN CẤP (telemetry.py)
# ==============================================================================

class HeartbeatRequest(BaseModel):
    device_id: str
    policy_version: int = Field(..., ge=0)
    entertainment_used_sec: int = Field(default=0, ge=0)
    study_used_sec: int = Field(default=0, ge=0)
    enforcing: bool = False


class HeartbeatResponse(BaseModel):
    server_time: int
    latest_policy_version: int
    sync_policy_required: bool
    pending_commands: List[Dict[str, Any]] = []
    # Lần gần nhất phụ huynh xóa toàn bộ dữ liệu: agent xóa mọi dữ liệu cục bộ cũ hơn mốc này (F3)
    data_wiped_ts: Optional[int] = None


class EventF3Item(BaseModel):
    """
    Lược đồ sự kiện chuẩn 7 trường mục F3 + idempotency_key chống trùng:
    Cấm tuyệt đối mọi trường ngoài luồng (window_title, full_url, keystrokes, screenshot) bằng extra='forbid'.
    Tự động gọt URL về tên miền cấp 2 trong trường `subject` (NT2).
    """
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(..., min_length=4, max_length=128)
    ts: int = Field(..., gt=0)
    device_id: str = Field(..., min_length=1, max_length=64)
    child_id: int = Field(..., gt=0)
    type: str
    subject: str = Field(..., min_length=1, max_length=512)
    duration_sec: int = Field(default=0, ge=0)
    policy_id: str = Field(..., min_length=1, max_length=64)

    @field_validator("type")
    @classmethod
    def check_f3_event_type(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in VALID_F3_EVENT_TYPES:
            raise ValueError(
                f"Loại sự kiện '{v}' không hợp lệ. Chỉ chấp nhận 9 giá trị chuẩn F3: {sorted(VALID_F3_EVENT_TYPES)}"
            )
        return cleaned

    @model_validator(mode="after")
    def sanitize_subject_field(self) -> "EventF3Item":
        self.subject = sanitize_f3_subject(self.subject, self.type)
        return self


ADD_TIME_MIN_MINUTES = 1
ADD_TIME_MAX_MINUTES = 240
URGENT_REASON_MAX_LENGTH = 200


class UrgentCommandRequest(BaseModel):
    type: str = Field(..., pattern="^(LOCK_NOW|UNLOCK|ADD_TIME|WIPE_LOCAL_CACHE|SYNC_POLICY|FOCUS_START|FOCUS_STOP)$")
    payload: Dict[str, Any] = Field(default_factory=dict)
    device_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_payload_for_command(self) -> "UrgentCommandRequest":
        """
        BE-04: kiểm tra payload theo từng loại lệnh thay vì để `int(payload["minutes"])` văng HTTP 500.
        - ADD_TIME: `minutes` là số nguyên 1..240 (mặc định 15).
        - LOCK_NOW / UNLOCK: `reason` (nếu có) là chuỗi tối đa 200 ký tự.
        """
        if self.type == "ADD_TIME":
            minutes = self.payload.get("minutes", 15)
            # bool là lớp con của int trong Python -> loại riêng để `true` không thành 1 phút
            if isinstance(minutes, bool) or not isinstance(minutes, int):
                raise ValueError("payload.minutes của ADD_TIME phải là số nguyên (phút).")
            if not ADD_TIME_MIN_MINUTES <= minutes <= ADD_TIME_MAX_MINUTES:
                raise ValueError(
                    f"payload.minutes của ADD_TIME phải trong khoảng {ADD_TIME_MIN_MINUTES}..{ADD_TIME_MAX_MINUTES}."
                )
            self.payload = {**self.payload, "minutes": minutes}
        if self.type == "FOCUS_START":
            # NC-6: giờ tập trung 5..240 phút, lý do (nếu có) tối đa 120 ký tự
            minutes = self.payload.get("minutes")
            if isinstance(minutes, bool) or not isinstance(minutes, int) or not 5 <= minutes <= 240:
                raise ValueError("payload.minutes của FOCUS_START phải là số nguyên 5..240.")
            reason = self.payload.get("reason", "")
            if not isinstance(reason, str) or len(reason) > 120:
                raise ValueError("payload.reason của FOCUS_START phải là chuỗi tối đa 120 ký tự.")
            self.payload = {"minutes": minutes, "reason": reason}
        if self.type == "FOCUS_STOP":
            self.payload = {}
        if self.type in ("LOCK_NOW", "UNLOCK") and "reason" in self.payload:
            reason = self.payload["reason"]
            if not isinstance(reason, str) or len(reason) > URGENT_REASON_MAX_LENGTH:
                raise ValueError(f"payload.reason phải là chuỗi tối đa {URGENT_REASON_MAX_LENGTH} ký tự.")
        return self


# ==============================================================================
# 5. SCHEMAS TIẾNG NÓI CỦA TRẺ (NT3) & BÁO CÁO MINH BẠCH (reports.py)
# ==============================================================================

class UnlockRequestCreate(BaseModel):
    device_id: str
    child_id: int
    request_type: str = Field(..., pattern="^(TIME_EXTENSION|UNBLOCK_DOMAIN)$")
    subject: str = Field(..., min_length=1, max_length=255)
    reason: str = Field(..., min_length=2, max_length=1000)
    # Thời điểm trẻ tạo yêu cầu trên máy (có thể trước lúc gửi nếu mất mạng): để không nhận lại yêu cầu đã bị xóa
    created_ts: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def clean_request_subject(self) -> "UnlockRequestCreate":
        if self.request_type == "UNBLOCK_DOMAIN":
            # BE-12: tên miền trẻ xin mở sẽ đi thẳng vào whitelist khi được duyệt -> phải là tên miền thật,
            # không có ký tự đại diện (`*` sẽ mở toàn bộ web)
            self.subject = normalize_policy_domain(
                sanitize_f3_subject(self.subject, "domain_query"), allow_wildcard=False
            )
        return self


class UnlockRequestNote(BaseModel):
    parent_response_note: str = Field(..., min_length=1, max_length=500)


class UnlockRequestReview(BaseModel):
    status: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    parent_response_note: Optional[str] = Field(default="", max_length=500)
    # Chỉ có nghĩa khi DUYỆT yêu cầu xin thêm giờ (khi đó phải từ 1 đến 240, kiểm tra ở review_unlock_request).
    # Từ chối hoặc duyệt yêu cầu mở web không dùng số phút nên cho phép 0 (trước đây ge=1 làm từ chối bị 422).
    extra_minutes: int = Field(default=15, ge=0, le=240)


class UnlockRequestOut(BaseModel):
    id: int
    device_id: str
    child_id: int
    request_type: str
    subject: str
    reason: str
    status: str
    parent_response_note: Optional[str] = None
    created_at: str
    reviewed_at: Optional[str] = None


# ==============================================================================
# 6. TÍNH NĂNG NÂNG CAO: NHẮC NHỞ (NC-4), NHIỆM VỤ (NC-7), QUÊN MẬT KHẨU (NC-11a)
# ==============================================================================

class ReminderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=60)
    due_in_minutes: int = Field(..., ge=1, le=1440)
    remind_before_minutes: List[int] = Field(default_factory=lambda: [10, 5, 1], max_length=5)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Tiêu đề nhắc nhở không được để trống.")
        return v.strip()

    @field_validator("remind_before_minutes")
    @classmethod
    def check_thresholds(cls, v: List[int]) -> List[int]:
        if any(not 1 <= m <= 1440 for m in v):
            raise ValueError("Mỗi mốc nhắc trước phải trong khoảng 1..1440 phút.")
        return sorted(set(v), reverse=True)


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=80)
    reward_minutes: int = Field(..., ge=1, le=120)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Tên nhiệm vụ không được để trống.")
        return v.strip()


class MessageCreate(BaseModel):
    """Lời nhắn khẩn của phụ huynh."""
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=300)

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if not cleaned:
            raise ValueError("Lời nhắn không được để trống.")
        return cleaned


class MessageAck(BaseModel):
    """Trẻ xác nhận đã đọc bằng một câu soạn sẵn (không có ô gõ tự do: tối thiểu dữ liệu)."""
    model_config = ConfigDict(extra="forbid")

    reply: str = Field(..., pattern="^(READ|ON_IT|NEED_TALK)$")


class TaskReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(..., pattern="^(APPROVED|REJECTED)$")
    note: str = Field(default="", max_length=500)


class TaskClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=200)
