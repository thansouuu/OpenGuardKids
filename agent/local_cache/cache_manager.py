"""
Module: agent/local_cache.py
Mục đích: Kho dữ liệu đệm cục bộ (SQLite WAL mode) của OGK-Agent trên máy của trẻ.
Tuân thủ nghiêm ngặt đặc tả đồ án (Mục 2.2, 2.3, F3, F4, F5, NT2, NT5):
1. Lưu bản sao chính sách gần nhất (kèm version & chữ ký toàn vẹn HMAC-SHA256) để áp dụng khi mất mạng.
2. Lưu hàng đợi sự kiện ngoại tuyến (Offline Event Queue) chuẩn 7 trường mục F3:
   (ts, device_id, child_id, type, subject, duration_sec, policy_id) + idempotency_key chống đếm trùng.
3. Mã hóa trường nhạy cảm (access_token, refresh_token, hmac_secret) bằng Windows DPAPI hoặc AES-256-GCM (Mục F5).
4. Thiết lập quyền truy cập thư mục cấu hình (ACL) chỉ cho phép SYSTEM và Administrators ghi (Mục 2.2 & F5).
5. Hỗ trợ xóa toàn bộ dữ liệu hoạt động cục bộ khi nhận lệnh 'WIPE_LOCAL_CACHE' từ phụ huynh
   và tự động dọn dẹp dữ liệu quá 90 ngày (Mục F3 BẮT BUỘC).
6. Xử lý chính sách hết hạn sau N ngày mất kết nối máy chủ (Fail-Safe Giáo dục / Fail-Open / Fail-Closed - Mục 2.3).
"""

import base64
import contextlib
import logging
import ctypes
import ctypes.wintypes
import hashlib
import hmac
import json
import os
import sqlite3
import subprocess
import sys
import time
import uuid
from typing import Any, Dict, Iterator, List, Optional, Tuple

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_AESGCM = True
except ImportError:
    HAS_AESGCM = False

_AGENT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _AGENT_ROOT not in sys.path:
    sys.path.insert(0, _AGENT_ROOT)

try:
    from ..dns_proxy.rules import extract_registered_domain
except ImportError:
    try:
        from dns_proxy.rules import extract_registered_domain
    except ImportError:
        def extract_registered_domain(domain: str) -> str:
            return domain.strip().lower().split("/")[0].split(":")[0]

# 9 loại sự kiện hợp lệ duy nhất theo mục F3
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

logger = logging.getLogger("ogk.agent.cache")

RETENTION_DAYS = 90
RETENTION_SECONDS = RETENTION_DAYS * 86400


# ==============================================================================
# 1. MÃ HÓA DỮ LIỆU NHẠY CẢM CỤC BỘ (DPAPI / AES-256-GCM - MỤC F5 BẮT BUỘC)
# ==============================================================================

class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _blob(raw: bytes):
    buf = ctypes.create_string_buffer(raw, len(raw))
    return DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _dpapi_protect(raw: bytes, machine_scope: bool = False) -> Optional[bytes]:
    """Windows DPAPI CryptProtectData. machine_scope=True: gắn với MÁY (CRYPTPROTECT_LOCAL_MACHINE), mọi tài khoản trên máy giải mã được."""
    if sys.platform != "win32":
        return None
    try:
        in_blob, _keep = _blob(raw)
        out_blob = DATA_BLOB()
        flags = 0x4 if machine_scope else 0
        if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(in_blob), None, None, None, None, flags, ctypes.byref(out_blob)):
            data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            ctypes.windll.kernel32.LocalFree(out_blob.pbData)
            return data
    except Exception:
        logger.exception("DPAPI CryptProtectData thất bại")
    return None


def _dpapi_unprotect(raw: bytes) -> Optional[bytes]:
    if sys.platform != "win32":
        return None
    try:
        in_blob, _keep = _blob(raw)
        out_blob = DATA_BLOB()
        if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
            data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            ctypes.windll.kernel32.LocalFree(out_blob.pbData)
            return data
    except Exception:
        logger.exception("DPAPI CryptUnprotectData thất bại")
    return None


class LocalSecretProtector:
    """
    Bảo vệ các trường nhạy cảm (refresh_token, hmac_secret, access_token) trên đĩa theo mục F5.

    Khóa AES-256-GCM (thứ tự ưu tiên):
      1. Biến môi trường `OGK_AGENT_STORAGE_KEY` (hoặc tham số `env_key`) - dùng cho vận hành/kiểm thử.
      2. Khóa NGẪU NHIÊN 32 byte sinh một lần và lưu trong `key_path`, được bọc bằng Windows DPAPI phạm vi MÁY
         (`ogk_storage.key`): sao chép tệp CSDL sang máy khác thì không giải mã được. Đây thay cho khóa suy ra từ
         COMPUTERNAME mà ai trên máy cũng tính ra (AG-17).
      3. (chỉ khi không có `key_path`) khóa suy ra cũ - giữ để đọc dữ liệu đã lưu trước đây.

    Dữ liệu mã hóa bằng khóa suy ra cũ vẫn đọc được (tự dùng khóa cũ khi khóa mới không giải mã được) và sẽ được
    mã hóa lại bằng khóa mới ở lần ghi kế tiếp. Không còn nhánh mã hóa "XOR stream" tự chế: thiếu thư viện
    `cryptography` thì dùng DPAPI, và nếu cũng không có thì báo lỗi rõ ràng.
    """

    KEY_FILE_HEADER = b"OGKKEY1:"

    def __init__(self, env_key: Optional[str] = None, key_path: Optional[str] = None):
        machine_id = os.getenv("COMPUTERNAME", "OGK-WIN-NODE") + "|" + os.getenv("PROCESSOR_IDENTIFIER", "x64")
        self._legacy_key = hashlib.sha256(f"ogk-dpapi-derived-{machine_id}".encode("utf-8")).digest()

        explicit = env_key or os.getenv("OGK_AGENT_STORAGE_KEY", "")
        if explicit:
            self._aes_key = hashlib.sha256(explicit.encode("utf-8")).digest()
        elif key_path:
            self._aes_key = self._load_or_create_key(key_path)
        else:
            self._aes_key = self._legacy_key

    # ------------------------------------------------------------------
    def _load_or_create_key(self, key_path: str) -> bytes:
        try:
            with open(key_path, "rb") as fh:
                blob = fh.read().strip()
            if blob.startswith(self.KEY_FILE_HEADER + b"dpapi:"):
                raw = _dpapi_unprotect(base64.b64decode(blob[len(self.KEY_FILE_HEADER + b"dpapi:"):]))
                if raw and len(raw) == 32:
                    return raw
                logger.error("Không giải mã được khóa lưu trữ bằng DPAPI (%s); dùng khóa cũ để đọc dữ liệu hiện có.", key_path)
                return self._legacy_key
            if blob.startswith(self.KEY_FILE_HEADER + b"plain:"):
                raw = bytes.fromhex(blob[len(self.KEY_FILE_HEADER + b"plain:"):].decode("ascii"))
                if len(raw) == 32:
                    return raw
        except FileNotFoundError:
            pass
        except Exception:
            logger.exception("Không đọc được tệp khóa %s", key_path)
            return self._legacy_key

        key = os.urandom(32)
        protected = _dpapi_protect(key, machine_scope=True)
        if protected is not None:
            payload = self.KEY_FILE_HEADER + b"dpapi:" + base64.b64encode(protected)
        else:
            logger.warning("DPAPI không khả dụng: lưu khóa ở dạng thường (chỉ nên xảy ra ngoài Windows).")
            payload = self.KEY_FILE_HEADER + b"plain:" + key.hex().encode("ascii")
        try:
            os.makedirs(os.path.dirname(os.path.abspath(key_path)), exist_ok=True)
            with open(key_path, "wb") as fh:
                fh.write(payload)
            try:
                os.chmod(key_path, 0o600)
            except OSError:
                pass
        except OSError:
            logger.exception("Không ghi được tệp khóa %s; khóa chỉ tồn tại trong RAM phiên này.", key_path)
        return key

    # ------------------------------------------------------------------
    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        if HAS_AESGCM:
            aesgcm = AESGCM(self._aes_key)
            nonce = os.urandom(12)
            ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
            return "aesgcm:" + base64.urlsafe_b64encode(nonce + ct).decode("ascii")

        protected = _dpapi_protect(plaintext.encode("utf-8"), machine_scope=False)
        if protected is not None:
            return "dpapi:" + base64.urlsafe_b64encode(protected).decode("ascii")
        raise RuntimeError(
            "Không thể mã hóa dữ liệu nhạy cảm: thiếu thư viện 'cryptography' và DPAPI không khả dụng "
            "(pip install cryptography)."
        )

    def decrypt(self, token: str) -> str:
        if not token:
            return ""
        if token.startswith("aesgcm:") and HAS_AESGCM:
            raw = base64.urlsafe_b64decode(token[len("aesgcm:"):].encode("ascii"))
            nonce, ct = raw[:12], raw[12:]
            try:
                return AESGCM(self._aes_key).decrypt(nonce, ct, None).decode("utf-8")
            except Exception:
                if self._aes_key == self._legacy_key:
                    raise
                # Dữ liệu cũ mã hóa bằng khóa suy ra: đọc được, sẽ được mã hóa lại bằng khóa mới ở lần ghi sau
                return AESGCM(self._legacy_key).decrypt(nonce, ct, None).decode("utf-8")

        if token.startswith("dpapi:") and sys.platform == "win32":
            raw = base64.urlsafe_b64decode(token[len("dpapi:"):].encode("ascii"))
            data = _dpapi_unprotect(raw)
            if data is None:
                raise ValueError("Không thể giải mã DPAPI blob.")
            return data.decode("utf-8")

        if token.startswith("hmacstream:"):
            # Định dạng CŨ (chỉ đọc để di chuyển dữ liệu): không còn được sinh ra nữa.
            raw = base64.urlsafe_b64decode(token[len("hmacstream:"):].encode("ascii"))
            nonce, mac, xored = raw[:12], raw[12:28], raw[28:]
            expected_mac = hmac.new(self._legacy_key, nonce + xored, hashlib.sha256).digest()[:16]
            if not hmac.compare_digest(mac, expected_mac):
                raise ValueError("Dữ liệu lưu trữ bị sửa đổi trái phép (MAC mismatch).")
            keystream = hashlib.pbkdf2_hmac("sha256", self._legacy_key, nonce, 1000, dklen=len(xored))
            return bytes(a ^ b for a, b in zip(xored, keystream)).decode("utf-8")

        return token


# ==============================================================================
# 2. THIẾT LẬP ĐẶC QUYỀN CỤC BỘ ACL TRÊN WINDOWS (MỤC 2.2 & F5 BẮT BUỘC)
# ==============================================================================

def enforce_directory_acl_windows(dir_path: str, strict: bool = False, public_subdir: Optional[str] = None) -> bool:
    """
    Mục 2.2 & F5: 'Thư mục cấu hình của agent đặt ACL chỉ SYSTEM và Administrators được ghi.'

    - strict=False (mặc định, an toàn cho dev/test): chỉ CẤP quyền đầy đủ cho SYSTEM và Administrators, KHÔNG gỡ
      quyền kế thừa (người dùng hiện tại vẫn truy cập được thư mục tạm).
    - strict=True (service): gỡ kế thừa (/inheritance:r) và đệ quy (/T) để nhóm Users KHÔNG còn quyền ghi, rồi
      chỉ cấp Full cho SYSTEM + Administrators. `public_subdir` (nếu có) được cấp thêm Users:ReadExecute để tiến
      trình tray của trẻ đọc `ipc.json`, còn CSDL và khóa mã hóa nằm ngoài tầm đọc/ghi của trẻ (AG-18).

    Dùng SID (*S-1-5-18 SYSTEM, *S-1-5-32-544 Administrators, *S-1-5-32-545 Users) thay vì tên nhóm để chạy đúng
    trên Windows đã Việt hóa/bản địa hóa.
    """
    os.makedirs(dir_path, exist_ok=True)
    if public_subdir:
        os.makedirs(public_subdir, exist_ok=True)
    if sys.platform != "win32":
        return True
    commands = [
        ["icacls", dir_path]
        + (["/inheritance:r", "/T"] if strict else [])
        + ["/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"]
    ]
    if strict and public_subdir:
        commands.append(["icacls", public_subdir, "/grant:r", "*S-1-5-32-545:(OI)(CI)RX"])
    ok = True
    for cmd in commands:
        try:
            # errors="replace": icacls in đường dẫn theo bảng mã ANSI (VD "giáo trình"); với PYTHONUTF8=1 sẽ lỗi giải mã
            res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=15)
            ok = ok and res.returncode == 0
        except Exception:
            logger.exception("icacls thất bại: %s", cmd)
            ok = False
    return ok


# ==============================================================================
# 3. KHO DỮ LIỆU CỤC BỘ SQLITE WAL MODE (MỤC 2.2, 2.3, F3, F4, F5)
# ==============================================================================

class LocalAgentCache:
    """
    Quản lý cơ sở dữ liệu SQLite cục bộ của OGK-Agent:
    - Bảng `device_state`        : Lưu định danh thiết bị & token (mã hóa AES-GCM / DPAPI).
    - Bảng `cached_policy`       : Lưu bản sao chính sách gần nhất (kèm version, hmac_signature, last_synced_ts).
    - Bảng `offline_events`      : Hàng đợi sự kiện chuẩn 7 trường F3 + idempotency_key chống trùng.
    - Bảng `offline_requests`    : Hàng đợi yêu cầu xin thêm giờ / mở web khi mất mạng (NT3).
    - Bảng `local_audit_history` : Bản sao nhật ký thay đổi luật để trẻ xem ngoại tuyến (NT5).
    """

    def __init__(
        self,
        db_path: Optional[str] = None,
        secret_key: Optional[str] = None,
        offline_expiry_days: float = 7,
        expiry_mode: str = "SAFE_EDUCATIONAL",  # "SAFE_EDUCATIONAL", "FAIL_OPEN", "FAIL_CLOSED"
    ):
        if db_path is None:
            base_dir = os.getenv(
                "OGK_AGENT_DATA_DIR",
                os.path.join(_AGENT_ROOT, "data"),
            )
            os.makedirs(base_dir, exist_ok=True)
            db_path = os.path.join(base_dir, "ogk_agent_cache.db")
        else:
            parent_dir = os.path.dirname(os.path.abspath(db_path))
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)

        self.db_path = db_path
        self.protector = LocalSecretProtector(
            secret_key,
            key_path=os.path.join(os.path.dirname(os.path.abspath(db_path)), "ogk_storage.key"),
        )
        self.offline_expiry_days = offline_expiry_days
        self.expiry_mode = expiry_mode
        self._init_db()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS device_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    device_id TEXT NOT NULL,
                    child_id INTEGER NOT NULL,
                    device_name TEXT NOT NULL,
                    access_token_enc TEXT NOT NULL,
                    refresh_token_enc TEXT NOT NULL,
                    hmac_secret_enc TEXT NOT NULL,
                    child_view_token_enc TEXT DEFAULT '',
                    token_expires_at INTEGER DEFAULT 0,
                    updated_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cached_policy (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    policy_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    policy_json TEXT NOT NULL,
                    hmac_signature TEXT NOT NULL,
                    last_synced_ts INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS offline_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    ts INTEGER NOT NULL,
                    device_id TEXT NOT NULL,
                    child_id INTEGER NOT NULL,
                    type TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    duration_sec INTEGER NOT NULL DEFAULT 0,
                    policy_id TEXT NOT NULL,
                    synced INTEGER NOT NULL DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_offline_events_synced ON offline_events(synced, ts);

                CREATE TABLE IF NOT EXISTS offline_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT NOT NULL,
                    child_id INTEGER NOT NULL,
                    request_type TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_ts INTEGER NOT NULL,
                    synced INTEGER NOT NULL DEFAULT 0,
                    server_id INTEGER,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    parent_note TEXT NOT NULL DEFAULT '',
                    resolved_ts INTEGER
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    remote_id INTEGER,
                    title TEXT NOT NULL,
                    due_ts INTEGER NOT NULL,
                    thresholds_json TEXT NOT NULL DEFAULT '[10,5,1]',
                    fired_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_ts INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    remote_id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    reward_minutes INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'ASSIGNED',
                    parent_note TEXT NOT NULL DEFAULT '',
                    claim_note TEXT NOT NULL DEFAULT '',
                    claim_pending INTEGER NOT NULL DEFAULT 0,
                    updated_ts INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS kv_store (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS usage_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    state_json TEXT NOT NULL,
                    saved_ts INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS local_audit_history (
                    id INTEGER PRIMARY KEY,
                    actor_name TEXT NOT NULL,
                    ip_address TEXT NOT NULL,
                    action TEXT NOT NULL,
                    old_value_json TEXT NOT NULL,
                    new_value_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );
                """
            )
            # Nâng cấp CSDL cũ (tạo trước khi có phản hồi của phụ huynh - NT3): thêm cột còn thiếu
            existing = {row[1] for row in conn.execute("PRAGMA table_info(offline_requests);").fetchall()}
            for col, ddl in (
                ("server_id", "INTEGER"),
                ("status", "TEXT NOT NULL DEFAULT 'PENDING'"),
                ("parent_note", "TEXT NOT NULL DEFAULT ''"),
                ("resolved_ts", "INTEGER"),
            ):
                if col not in existing:
                    conn.execute(f"ALTER TABLE offline_requests ADD COLUMN {col} {ddl};")
            conn.commit()

    # --------------------------------------------------------------------------
    # A. QUẢN LÝ ĐỊNH DANH THIẾT BỊ & TOKEN (MÃ HÓA AES-GCM / DPAPI - F5)
    # --------------------------------------------------------------------------
    def save_device_credentials(
        self,
        device_id: str,
        child_id: int,
        device_name: str,
        access_token: str,
        refresh_token: str,
        hmac_secret: str,
        expires_in: int = 900,
        child_view_token: str = "",
    ) -> None:
        now_ts = int(time.time())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO device_state (
                    id, device_id, child_id, device_name,
                    access_token_enc, refresh_token_enc, hmac_secret_enc,
                    child_view_token_enc, token_expires_at, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    device_id = excluded.device_id,
                    child_id = excluded.child_id,
                    device_name = excluded.device_name,
                    access_token_enc = excluded.access_token_enc,
                    refresh_token_enc = excluded.refresh_token_enc,
                    hmac_secret_enc = excluded.hmac_secret_enc,
                    child_view_token_enc = excluded.child_view_token_enc,
                    token_expires_at = excluded.token_expires_at,
                    updated_at = excluded.updated_at;
                """,
                (
                    device_id,
                    int(child_id),
                    device_name,
                    self.protector.encrypt(access_token),
                    self.protector.encrypt(refresh_token),
                    self.protector.encrypt(hmac_secret),
                    self.protector.encrypt(child_view_token),
                    now_ts + int(expires_in),
                    now_ts,
                ),
            )
            conn.commit()

    def load_device_credentials(self) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM device_state WHERE id = 1;").fetchone()
            if not row:
                return None
            return {
                "device_id": row["device_id"],
                "child_id": row["child_id"],
                "device_name": row["device_name"],
                "access_token": self.protector.decrypt(row["access_token_enc"]),
                "refresh_token": self.protector.decrypt(row["refresh_token_enc"]),
                "hmac_secret": self.protector.decrypt(row["hmac_secret_enc"]),
                "child_view_token": self.protector.decrypt(row["child_view_token_enc"] or ""),
                "token_expires_at": row["token_expires_at"],
                "updated_at": row["updated_at"],
            }

    # --------------------------------------------------------------------------
    # B. LƯU ĐỆM CHÍNH SÁCH & XỬ LÝ CHÍNH SÁCH HẾT HẠN SAU N NGÀY (MỤC 2.3 & F4)
    # --------------------------------------------------------------------------
    def save_cached_policy(
        self,
        policy_payload: Dict[str, Any],
        hmac_signature: str,
        synced_ts: Optional[int] = None,
    ) -> None:
        now_ts = synced_ts if synced_ts is not None else int(time.time())
        policy_id = str(policy_payload.get("policy_id", "pol_default"))
        version = int(policy_payload.get("version", 1))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cached_policy (id, policy_id, version, policy_json, hmac_signature, last_synced_ts)
                VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    policy_id = excluded.policy_id,
                    version = excluded.version,
                    policy_json = excluded.policy_json,
                    hmac_signature = excluded.hmac_signature,
                    last_synced_ts = excluded.last_synced_ts;
                """,
                (
                    policy_id,
                    version,
                    json.dumps(policy_payload, ensure_ascii=False, sort_keys=True),
                    hmac_signature,
                    now_ts,
                ),
            )
            conn.commit()

    DEFAULT_OFFLINE_WEEKDAY_MINUTES = 30
    DEFAULT_OFFLINE_WEEKEND_MINUTES = 45

    @staticmethod
    def _num(value: Any, default: int) -> int:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return int(default)
        return int(value)

    @classmethod
    def offline_limits_from_policy(cls, policy_data: Optional[Dict[str, Any]]) -> Tuple[int, int]:
        """(ngày thường, cuối tuần) phút giải trí khi mất kết nối quá hạn, do phụ huynh đặt (NC-1); thiếu thì 30/45."""
        policy_data = policy_data or {}
        wk = cls._num(policy_data.get("offline_weekday_limit_minutes"), cls.DEFAULT_OFFLINE_WEEKDAY_MINUTES)
        we = cls._num(policy_data.get("offline_weekend_limit_minutes"), cls.DEFAULT_OFFLINE_WEEKEND_MINUTES)
        return max(0, min(wk, 1440)), max(0, min(we, 1440))

    def load_cached_policy(self, now_ts: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """
        Đọc chính sách từ bộ đệm SQLite và kiểm tra thời hạn mất kết nối (Mục 2.3 BẮT BUỘC):
        'Chính sách hết hạn: nhóm phải tự quyết định fail-open hay fail-closed sau N ngày mất kết nối
         và bảo vệ lựa chọn đó khi vấn đáp.'
        - Nếu thời gian mất kết nối vượt quá `offline_expiry_days` (mặc định 7 ngày):
          + Chế độ 'SAFE_EDUCATIONAL' (Khuyên dùng): Giữ nguyên bộ lọc an toàn (SafeSearch, chặn web độc hại,
            miễn trừ NT6), cho phép các ứng dụng Học tập hoạt động bình thường nhưng giới hạn giải trí ở mức an toàn (30 phút).
          + Chế độ 'FAIL_OPEN': Mở hạn mức giải trí để không cản trở việc sử dụng máy khi server ngừng hoạt động.
          + Chế độ 'FAIL_CLOSED': Khóa toàn bộ thời gian giải trí (0 phút) cho tới khi kết nối lại với phụ huynh.
        """
        current_ts = now_ts if now_ts is not None else int(time.time())
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM cached_policy WHERE id = 1;").fetchone()
            if not row:
                return None

            policy_data = json.loads(row["policy_json"])
            last_synced = int(row["last_synced_ts"])
            offline_seconds = max(0, current_ts - last_synced)
            is_expired = offline_seconds > (self.offline_expiry_days * 86400)

            if is_expired:
                policy_data["is_offline_expired"] = True
                policy_data["expiry_mode_applied"] = self.expiry_mode
                if self.expiry_mode == "FAIL_CLOSED":
                    policy_data["weekday_limit_minutes"] = 0
                    policy_data["weekend_limit_minutes"] = 0
                elif self.expiry_mode == "FAIL_OPEN":
                    policy_data["weekday_limit_minutes"] = 1440
                    policy_data["weekend_limit_minutes"] = 1440
                    policy_data["curfew_enabled"] = False
                    policy_data["app_budgets"] = {}   # mở hoàn toàn: bỏ cả ngân sách theo nhóm (AG-23)
                else:
                    # SAFE_EDUCATIONAL (NC-1): giữ lọc web an toàn & học tập; giải trí giới hạn ở mức PHỤ HUYNH đặt trước
                    # (`offline_*_limit_minutes`, mặc định 30/45), và không bao giờ vượt hạn mức thường ngày.
                    wk_off, we_off = self.offline_limits_from_policy(policy_data)
                    policy_data["weekday_limit_minutes"] = min(wk_off, self._num(policy_data.get("weekday_limit_minutes"), wk_off))
                    policy_data["weekend_limit_minutes"] = min(we_off, self._num(policy_data.get("weekend_limit_minutes"), we_off))
                    policy_data["safesearch_enabled"] = True
            else:
                policy_data["is_offline_expired"] = False

            policy_data["hmac_signature"] = row["hmac_signature"]
            policy_data["last_synced_ts"] = last_synced
            return policy_data

    # --------------------------------------------------------------------------
    # C. HÀNG ĐỢI SỰ KIỆN NGOẠI TUYẾN CHUẨN 7 TRƯỜNG F3 + IDEMPOTENCY KEY (MỤC 2.3 & F3)
    # --------------------------------------------------------------------------
    @staticmethod
    def sanitize_subject(subject: str, event_type: str) -> str:
        """
        Đảm bảo tuyệt đối nguyên tắc NT2 & mục F3 trước khi ghi xuống đĩa SQLite:
        - Nếu là sự kiện tên miền: chỉ giữ tên miền cấp hai (Second-Level Domain), cắt bỏ URL đầy đủ.
        - Nếu là sự kiện ứng dụng: chỉ giữ tên file thực thi (.exe), cắt bỏ đường dẫn thư mục.
        """
        cleaned = (subject or "").strip()
        if event_type in ("domain_query", "blocked_domain"):
            return extract_registered_domain(cleaned)
        if event_type in ("app_start", "app_stop", "blocked_app") or cleaned.lower().endswith(".exe"):
            return cleaned.replace("\\", "/").split("/")[-1].strip().lower()
        # quota_warning / locked / unlock_request / override_granted: chỉ nhận mã ngắn ("remaining_5m", "+15m"),
        # tên miền cấp hai hoặc tên .exe. Nếu lỡ nhận URL/đường dẫn thì rút về tên miền cấp hai (NT2).
        if "://" in cleaned or "/" in cleaned or "?" in cleaned:
            return extract_registered_domain(cleaned)[:64]
        return cleaned[:64]

    def enqueue_f3_event(
        self,
        event_type: str,
        subject: str,
        duration_sec: int = 0,
        policy_id: str = "policy_default_v1",
        device_id: Optional[str] = None,
        child_id: Optional[int] = None,
        ts: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Thêm 1 sự kiện vào hàng đợi SQLite cục bộ theo đúng lược đồ 7 trường bắt buộc của mục F3:
        (ts, device_id, child_id, type, subject, duration_sec, policy_id) + idempotency_key.
        """
        etype = event_type.strip().lower()
        if etype not in VALID_F3_EVENT_TYPES:
            raise ValueError(f"Loại sự kiện '{etype}' không thuộc 9 giá trị chuẩn mục F3.")

        creds = self.load_device_credentials()
        resolved_device_id = device_id or (creds["device_id"] if creds else "dev_local")
        resolved_child_id = int(child_id if child_id is not None else (creds["child_id"] if creds else 1))
        resolved_ts = int(ts if ts is not None else time.time())
        resolved_key = idempotency_key or str(uuid.uuid4())
        clean_subject = self.sanitize_subject(subject, etype)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO offline_events (
                    idempotency_key, ts, device_id, child_id, type, subject, duration_sec, policy_id, synced
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0);
                """,
                (
                    resolved_key,
                    resolved_ts,
                    resolved_device_id,
                    resolved_child_id,
                    etype,
                    clean_subject,
                    int(max(0, round(duration_sec))),
                    policy_id,
                ),
            )
            conn.commit()

        return {
            "idempotency_key": resolved_key,
            "ts": resolved_ts,
            "device_id": resolved_device_id,
            "child_id": resolved_child_id,
            "type": etype,
            "subject": clean_subject,
            "duration_sec": int(max(0, round(duration_sec))),
            "policy_id": policy_id,
        }

    def enqueue_f3_events_batch(
        self,
        events: List[Dict[str, Any]],
        default_device_id: Optional[str] = None,
        default_child_id: Optional[int] = None,
    ) -> int:
        """
        Ghi NHIỀU sự kiện F3 trong MỘT kết nối / MỘT giao dịch (nhanh hơn rất nhiều so với `enqueue_f3_event`
        từng cái một, vì không mở lại SQLite và không giải mã token cho mỗi sự kiện). Mỗi phần tử gồm:
        event_type, subject, duration_sec, policy_id, ts (tùy chọn), idempotency_key (tùy chọn).
        Sự kiện không hợp lệ bị bỏ qua. Trả về số sự kiện đã ghi.
        """
        if not events:
            return 0
        device_id = default_device_id
        child_id = default_child_id
        if device_id is None or child_id is None:
            creds = self.load_device_credentials()
            if device_id is None:
                device_id = creds["device_id"] if creds else "dev_local"
            if child_id is None:
                child_id = int(creds["child_id"]) if creds else 1

        rows = []
        for ev in events:
            etype = str(ev.get("event_type", "")).strip().lower()
            if etype not in VALID_F3_EVENT_TYPES:
                continue
            rows.append(
                (
                    ev.get("idempotency_key") or str(uuid.uuid4()),
                    int(ev.get("ts") if ev.get("ts") is not None else time.time()),
                    str(ev.get("device_id") or device_id),
                    int(ev.get("child_id") if ev.get("child_id") is not None else child_id),
                    etype,
                    self.sanitize_subject(str(ev.get("subject", "")), etype),
                    int(max(0, round(ev.get("duration_sec", 0) or 0))),
                    str(ev.get("policy_id") or "policy_default_v1"),
                )
            )
        if not rows:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR IGNORE INTO offline_events (
                    idempotency_key, ts, device_id, child_id, type, subject, duration_sec, policy_id, synced
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0);
                """,
                rows,
            )
            conn.commit()
        return len(rows)

    def save_usage_state(self, state: Dict[str, Any]) -> None:
        """Lưu bộ đếm giờ trong ngày (AG-11) để không mất quota khi restart agent."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO usage_state (id, state_json, saved_ts) VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET state_json = excluded.state_json, saved_ts = excluded.saved_ts;
                """,
                (json.dumps(state, ensure_ascii=False, sort_keys=True), int(time.time())),
            )
            conn.commit()

    def load_usage_state(self) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT state_json FROM usage_state WHERE id = 1;").fetchone()
        if not row:
            return None
        try:
            return json.loads(row["state_json"])
        except (TypeError, ValueError):
            return None

    def touch_last_synced(self, ts: Optional[int] = None) -> None:
        """Ghi nhận lần liên lạc thành công gần nhất với server (heartbeat OK) để tính thời hạn mất kết nối (AG-12)."""
        now_ts = int(ts if ts is not None else time.time())
        with self._connect() as conn:
            conn.execute("UPDATE cached_policy SET last_synced_ts = ? WHERE id = 1;", (now_ts,))
            conn.commit()

    def get_unsynced_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Lấy lô sự kiện chưa đồng bộ để gửi lên `/api/v1/events/batch`."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT idempotency_key, ts, device_id, child_id, type, subject, duration_sec, policy_id
                FROM offline_events
                WHERE synced = 0
                ORDER BY ts ASC, id ASC
                LIMIT ?;
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_events_synced(self, idempotency_keys: List[str]) -> int:
        """Đánh dấu các sự kiện đã được Server tiếp nhận thành công."""
        if not idempotency_keys:
            return 0
        placeholders = ",".join("?" for _ in idempotency_keys)
        with self._connect() as conn:
            cur = conn.execute(
                f"UPDATE offline_events SET synced = 1 WHERE idempotency_key IN ({placeholders});",
                idempotency_keys,
            )
            conn.commit()
            return cur.rowcount

    # --------------------------------------------------------------------------
    # D. HÀNG ĐỢI YÊU CẦU CỦA TRẺ (NT3) & BÁO CÁO CỤC BỘ (NT5)
    # --------------------------------------------------------------------------
    def enqueue_unlock_request(
        self,
        request_type: str,
        subject: str,
        reason: str,
        device_id: Optional[str] = None,
        child_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        creds = self.load_device_credentials()
        resolved_device_id = device_id or (creds["device_id"] if creds else "dev_local")
        resolved_child_id = int(child_id if child_id is not None else (creds["child_id"] if creds else 1))
        now_ts = int(time.time())
        clean_subj = (
            extract_registered_domain(subject)
            if request_type == "UNBLOCK_DOMAIN"
            else subject.strip()
        )
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO offline_requests (device_id, child_id, request_type, subject, reason, created_ts, synced)
                VALUES (?, ?, ?, ?, ?, ?, 0);
                """,
                (resolved_device_id, resolved_child_id, request_type, clean_subj, reason.strip(), now_ts),
            )
            conn.commit()
            req_id = cur.lastrowid
        return {
            "local_id": req_id,
            "device_id": resolved_device_id,
            "child_id": resolved_child_id,
            "request_type": request_type,
            "subject": clean_subj,
            "reason": reason.strip(),
        }

    def get_unsynced_requests(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM offline_requests WHERE synced = 0 ORDER BY created_ts ASC;"
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_request_synced(self, local_id: int, server_id: Optional[int] = None) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE offline_requests SET synced = 1, server_id = COALESCE(?, server_id) WHERE id = ?;",
                (server_id, local_id),
            )
            conn.commit()

    def resolve_request(
        self,
        status: str,
        note: str = "",
        server_id: Optional[int] = None,
        request_type: Optional[str] = None,
        subject: Optional[str] = None,
    ) -> bool:
        """
        Ghi phản hồi của phụ huynh (NT3) vào yêu cầu của trẻ. status: APPROVED | REJECTED.
        Khớp theo `server_id` (id server trả khi gửi); nếu server không kèm id (duyệt mở web gửi SYNC_POLICY)
        thì khớp yêu cầu ĐANG CHỜ cũ nhất cùng `request_type` + `subject`.
        """
        if status not in ("APPROVED", "REJECTED"):
            return False
        now_ts = int(time.time())
        with self._connect() as conn:
            row = None
            if server_id is not None:
                row = conn.execute(
                    "SELECT id FROM offline_requests WHERE server_id = ? AND status = 'PENDING';",
                    (int(server_id),),
                ).fetchone()
            if row is None and request_type and subject:
                clean_subj = extract_registered_domain(subject) if request_type == "UNBLOCK_DOMAIN" else str(subject).strip()
                row = conn.execute(
                    "SELECT id FROM offline_requests WHERE status = 'PENDING' AND request_type = ? AND subject = ? "
                    "ORDER BY created_ts ASC LIMIT 1;",
                    (request_type, clean_subj),
                ).fetchone()
            if row is None:
                return False
            conn.execute(
                "UPDATE offline_requests SET status = ?, parent_note = ?, resolved_ts = ? WHERE id = ?;",
                (status, str(note or "").strip()[:500], now_ts, row["id"]),
            )
            conn.commit()
            return True

    def list_requests(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Lịch sử yêu cầu của trẻ kèm trạng thái và lời nhắn của phụ huynh (mới nhất trước)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, server_id, request_type, subject, reason, created_ts, synced, status, parent_note, resolved_ts "
                "FROM offline_requests ORDER BY created_ts DESC, id DESC LIMIT ?;",
                (max(1, min(int(limit), 200)),),
            ).fetchall()
            return [dict(r) for r in rows]

    # --------------------------------------------------------------------------
    # KV nhỏ (trạng thái phiên tập trung...)
    # --------------------------------------------------------------------------
    def kv_get(self, key: str) -> Any:
        with self._connect() as conn:
            row = conn.execute("SELECT value_json FROM kv_store WHERE key = ?;", (key,)).fetchone()
        if not row:
            return None
        try:
            return json.loads(row["value_json"])
        except (TypeError, ValueError):
            return None

    def kv_set(self, key: str, value: Any) -> None:
        with self._connect() as conn:
            if value is None:
                conn.execute("DELETE FROM kv_store WHERE key = ?;", (key,))
            else:
                conn.execute(
                    "INSERT INTO kv_store (key, value_json) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json;",
                    (key, json.dumps(value, ensure_ascii=False)),
                )
            conn.commit()

    # --------------------------------------------------------------------------
    # NHẮC NHỞ (NC-4)
    # --------------------------------------------------------------------------
    @staticmethod
    def _reminder_row(row: Any) -> Dict[str, Any]:
        d = dict(row)
        d["thresholds"] = [int(x) for x in json.loads(d.pop("thresholds_json") or "[]")]
        d["fired"] = [int(x) for x in json.loads(d.pop("fired_json") or "[]")]
        return d

    def add_reminder(
        self, source: str, title: str, due_ts: int, thresholds: List[int], remote_id: Optional[int] = None
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (source, remote_id, title, due_ts, thresholds_json, fired_json, status, created_ts) "
                "VALUES (?, ?, ?, ?, ?, '[]', 'ACTIVE', ?);",
                (source, remote_id, title, int(due_ts), json.dumps(list(thresholds)), int(time.time())),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_reminder(self, reminder_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM reminders WHERE id = ?;", (int(reminder_id),)).fetchone()
        return self._reminder_row(row) if row else None

    def list_reminders(self, only_open: bool = False, limit: int = 100) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM reminders"
        if only_open:
            sql += " WHERE status IN ('ACTIVE', 'DUE')"
        else:
            sql += " WHERE status != 'CANCELLED'"
        sql += " ORDER BY due_ts ASC, id ASC LIMIT ?;"
        with self._connect() as conn:
            rows = conn.execute(sql, (max(1, min(int(limit), 500)),)).fetchall()
        return [self._reminder_row(r) for r in rows]

    def update_reminder(self, reminder_id: int, status: Optional[str] = None, fired: Optional[List[int]] = None) -> None:
        with self._connect() as conn:
            if status is not None:
                conn.execute("UPDATE reminders SET status = ? WHERE id = ?;", (status, int(reminder_id)))
            if fired is not None:
                conn.execute("UPDATE reminders SET fired_json = ? WHERE id = ?;", (json.dumps(list(fired)), int(reminder_id)))
            conn.commit()

    def sync_parent_reminders(self, items: List[Dict[str, Any]]) -> int:
        """
        Đồng bộ nhắc nhở của PHỤ HUYNH từ server. Mục nào server không còn liệt kê (phụ huynh đã xóa) thì hủy.
        Mục trẻ đã đánh dấu xong (DONE) không bị kích hoạt lại. Nhắc nhở tự đặt của trẻ (CHILD) không bị đụng tới.
        """
        seen: set = set()
        count = 0
        now = int(time.time())
        with self._connect() as conn:
            for item in items or []:
                try:
                    remote_id = int(item["id"])
                    title = " ".join(str(item.get("title", "")).split())[:60]
                    due_ts = self._parse_due(item)
                except (KeyError, TypeError, ValueError):
                    continue
                if not title or due_ts is None:
                    continue
                raw_th = item.get("remind_before_minutes")
                thresholds = sorted(
                    {int(x) for x in raw_th if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0}
                    if isinstance(raw_th, list) else {10, 5, 1},
                    reverse=True,
                )
                seen.add(remote_id)
                row = conn.execute(
                    "SELECT id, due_ts, status FROM reminders WHERE source = 'PARENT' AND remote_id = ?;", (remote_id,)
                ).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT INTO reminders (source, remote_id, title, due_ts, thresholds_json, fired_json, status, created_ts) "
                        "VALUES ('PARENT', ?, ?, ?, ?, '[]', 'ACTIVE', ?);",
                        (remote_id, title, due_ts, json.dumps(thresholds), now),
                    )
                    count += 1
                else:
                    due_changed = int(row["due_ts"]) != due_ts
                    conn.execute(
                        "UPDATE reminders SET title = ?, due_ts = ?, thresholds_json = ? WHERE id = ?;",
                        (title, due_ts, json.dumps(thresholds), row["id"]),
                    )
                    if due_changed and row["status"] in ("DUE", "ACTIVE"):
                        conn.execute("UPDATE reminders SET fired_json = '[]', status = 'ACTIVE' WHERE id = ?;", (row["id"],))
            for row in conn.execute(
                "SELECT id, remote_id FROM reminders WHERE source = 'PARENT' AND status IN ('ACTIVE', 'DUE');"
            ).fetchall():
                if row["remote_id"] not in seen:
                    conn.execute("UPDATE reminders SET status = 'CANCELLED' WHERE id = ?;", (row["id"],))
            conn.commit()
        return count

    @staticmethod
    def _parse_due(item: Dict[str, Any]) -> Optional[int]:
        """Hạn nhắc nhở: `due_ts` (epoch giây) hoặc `due_at` (ISO 8601, mặc định UTC nếu không có múi giờ)."""
        if isinstance(item.get("due_ts"), (int, float)) and not isinstance(item.get("due_ts"), bool):
            return int(item["due_ts"])
        raw = item.get("due_at")
        if isinstance(raw, str) and raw:
            import datetime as _dt

            try:
                dt = _dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                return None
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=_dt.timezone.utc)
            return int(dt.timestamp())
        return None

    # --------------------------------------------------------------------------
    # NHIỆM VỤ + THƯỞNG GIỜ (NC-7)
    # --------------------------------------------------------------------------
    def replace_tasks(self, items: List[Dict[str, Any]]) -> int:
        """
        Cập nhật danh sách nhiệm vụ từ server (nguồn chuẩn cho trạng thái). Riêng yêu cầu 'đã xong' trẻ vừa bấm mà
        chưa gửi được (claim_pending) thì giữ nguyên CLAIMED để giao diện không quay về 'chưa xong'.
        """
        now = int(time.time())
        seen: set = set()
        with self._connect() as conn:
            for item in items or []:
                try:
                    tid = int(item["id"])
                    title = " ".join(str(item.get("title", "")).split())[:80]
                    reward = int(item.get("reward_minutes", 0))
                except (KeyError, TypeError, ValueError):
                    continue
                if not title:
                    continue
                status = str(item.get("status", "ASSIGNED")).upper()
                if status not in ("ASSIGNED", "CLAIMED", "APPROVED", "REJECTED"):
                    status = "ASSIGNED"
                note = str(item.get("parent_note") or "")[:500]
                seen.add(tid)
                row = conn.execute("SELECT claim_pending FROM tasks WHERE remote_id = ?;", (tid,)).fetchone()
                pending = bool(row["claim_pending"]) if row else False
                if pending and status == "ASSIGNED":
                    status = "CLAIMED"
                elif status != "ASSIGNED":
                    pending = False
                conn.execute(
                    "INSERT INTO tasks (remote_id, title, reward_minutes, status, parent_note, claim_pending, updated_ts) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(remote_id) DO UPDATE SET title = excluded.title, reward_minutes = excluded.reward_minutes, "
                    "status = excluded.status, parent_note = excluded.parent_note, "
                    "claim_pending = excluded.claim_pending, updated_ts = excluded.updated_ts;",
                    (tid, title, reward, status, note, 1 if pending else 0, now),
                )
            for row in conn.execute("SELECT remote_id, claim_pending FROM tasks;").fetchall():
                if row["remote_id"] not in seen and not row["claim_pending"]:
                    conn.execute("DELETE FROM tasks WHERE remote_id = ?;", (row["remote_id"],))
            conn.commit()
        return len(seen)

    def list_tasks(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT remote_id AS id, title, reward_minutes, status, parent_note, claim_pending "
                "FROM tasks ORDER BY CASE status WHEN 'ASSIGNED' THEN 0 WHEN 'CLAIMED' THEN 1 ELSE 2 END, remote_id DESC;"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT remote_id AS id, title, reward_minutes, status, parent_note, claim_pending FROM tasks WHERE remote_id = ?;",
                (int(task_id),),
            ).fetchone()
        return dict(row) if row else None

    def mark_task_claimed(self, task_id: int, note: str = "") -> bool:
        """Trẻ báo 'Con đã xong': chỉ nhiệm vụ đang ASSIGNED mới nhận được; chờ gửi lên server."""
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE tasks SET status = 'CLAIMED', claim_pending = 1, claim_note = ?, updated_ts = ? "
                "WHERE remote_id = ? AND status = 'ASSIGNED';",
                (str(note or "").strip()[:300], int(time.time()), int(task_id)),
            )
            conn.commit()
            return cur.rowcount == 1

    def get_pending_task_claims(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT remote_id AS id, claim_note AS note FROM tasks WHERE claim_pending = 1 ORDER BY remote_id;"
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_task_claim_synced(self, task_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE tasks SET claim_pending = 0 WHERE remote_id = ?;", (int(task_id),))
            conn.commit()

    def resolve_task(self, task_id: int, status: str, note: str = "") -> bool:
        if status not in ("APPROVED", "REJECTED"):
            return False
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE tasks SET status = ?, parent_note = ?, claim_pending = 0, updated_ts = ? WHERE remote_id = ?;",
                (status, str(note or "").strip()[:500], int(time.time()), int(task_id)),
            )
            conn.commit()
            return cur.rowcount == 1

    def save_audit_logs_snapshot(self, audit_items: List[Dict[str, Any]]) -> None:
        """Lưu bản sao nhật ký thay đổi luật của phụ huynh để trẻ xem minh bạch (NT5)."""
        with self._connect() as conn:
            for item in audit_items:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO local_audit_history (
                        id, actor_name, ip_address, action, old_value_json, new_value_json, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        int(item.get("id", int(time.time()))),
                        str(item.get("actor_name", "Phụ huynh")),
                        str(item.get("ip_address", "127.0.0.1")),
                        str(item.get("action", "UPDATE_POLICY")),
                        json.dumps(item.get("old_value", {}), ensure_ascii=False),
                        json.dumps(item.get("new_value", {}), ensure_ascii=False),
                        str(item.get("timestamp", "")),
                    ),
                )
            conn.commit()

    def get_local_child_summary(self) -> Dict[str, Any]:
        """
        Tổng hợp dữ liệu 'Hôm nay em đã dùng gì' trực tiếp từ bộ đệm SQLite cục bộ
        để hiển thị trên màn hình minh bạch của trẻ ngay cả khi mất mạng (NT5 & F3).
        """
        start_of_day = int(time.time()) - 86400
        with self._connect() as conn:
            app_rows = conn.execute(
                """
                SELECT subject, SUM(duration_sec) AS total_sec
                FROM offline_events
                WHERE type IN ('app_stop', 'app_start') AND ts >= ?
                GROUP BY subject
                ORDER BY total_sec DESC
                LIMIT 10;
                """,
                (start_of_day,),
            ).fetchall()

            domain_rows = conn.execute(
                """
                SELECT subject, COUNT(*) AS queries,
                       SUM(CASE WHEN type = 'blocked_domain' THEN 1 ELSE 0 END) AS blocked_count
                FROM offline_events
                WHERE type IN ('domain_query', 'blocked_domain') AND ts >= ?
                GROUP BY subject
                ORDER BY queries DESC
                LIMIT 10;
                """,
                (start_of_day,),
            ).fetchall()

            audit_rows = conn.execute(
                "SELECT * FROM local_audit_history ORDER BY id DESC LIMIT 20;"
            ).fetchall()

            return {
                "top_apps": [{"subject": r["subject"], "duration_sec": int(r["total_sec"] or 0)} for r in app_rows],
                "top_domains": [
                    {
                        "subject": r["subject"],
                        "queries": int(r["queries"] or 0),
                        "blocked_count": int(r["blocked_count"] or 0),
                    }
                    for r in domain_rows
                ],
                "audit_logs": [dict(r) for r in audit_rows],
            }

    # --------------------------------------------------------------------------
    # E. XÓA DỮ LIỆU 90 NGÀY & NÚT "XÓA TOÀN BỘ DỮ LIỆU CỦA CON TÔI" (MỤC F3 BẮT BUỘC)
    # --------------------------------------------------------------------------
    def purge_expired_events_90d(self, now_ts: Optional[int] = None) -> int:
        """Tự động xóa các sự kiện lưu đệm cũ hơn 90 ngày (Mục F3 BẮT BUỘC)."""
        cutoff = (now_ts if now_ts is not None else int(time.time())) - RETENTION_SECONDS
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM offline_events WHERE ts < ?;", (cutoff,))
            conn.commit()
            return cur.rowcount

    def wipe_all_activity_data(self) -> Tuple[int, int]:
        """
        Thực thi lệnh 'WIPE_LOCAL_CACHE' từ Server khi phụ huynh bấm nút
        'Xóa toàn bộ dữ liệu của con tôi' (Mục F3 BẮT BUỘC):
        Xóa sạch bảng `offline_events` và `offline_requests` trong bộ đệm của Agent.
        """
        with self._connect() as conn:
            c1 = conn.execute("DELETE FROM offline_events;").rowcount
            c2 = conn.execute("DELETE FROM offline_requests;").rowcount
            # Dữ liệu cá nhân khác của trẻ trên máy: nhắc nhở tự đặt, nhiệm vụ, phiên tập trung
            conn.execute("DELETE FROM reminders;")
            conn.execute("DELETE FROM tasks;")
            conn.execute("DELETE FROM kv_store WHERE key = 'focus_session';")
            conn.commit()
            return (c1, c2)
