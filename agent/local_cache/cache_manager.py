"""
Module: local_cache/cache_manager.py
Mục đích: LocalAgentCache, kho đệm cục bộ SQLite (WAL) của OGK-Agent: kết nối, lược đồ bảng, định danh và token thiết bị mã hóa.
Các nhóm chức năng khác nằm ở policy_store, event_store, request_store, feature_store, audit_store (mixin).
"""

import contextlib
import os
import sqlite3
from typing import Iterator, Optional

from local_cache.secret_store import LocalSecretProtector
from local_cache.constants import AGENT_ROOT
from local_cache.policy_store import PolicyStoreMixin
from local_cache.event_store import EventStoreMixin
from local_cache.request_store import RequestStoreMixin
from local_cache.feature_store import FeatureStoreMixin
from local_cache.audit_store import AuditStoreMixin
from local_cache.constants import RETENTION_DAYS, RETENTION_SECONDS, VALID_F3_EVENT_TYPES  # noqa: F401  (re-export)


class LocalAgentCache(PolicyStoreMixin, EventStoreMixin, RequestStoreMixin, FeatureStoreMixin, AuditStoreMixin):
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
                os.path.join(AGENT_ROOT, "data"),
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

                CREATE TABLE IF NOT EXISTS parent_messages (
                    remote_id INTEGER PRIMARY KEY,
                    sender TEXT NOT NULL DEFAULT '',
                    text TEXT NOT NULL,
                    created_ts INTEGER NOT NULL DEFAULT 0,
                    reply_code TEXT NOT NULL DEFAULT ''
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
