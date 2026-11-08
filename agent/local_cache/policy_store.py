"""
Module: local_cache/policy_store.py
Mục đích: Lưu đệm chính sách (kèm HMAC) và xử lý chính sách hết hạn sau N ngày mất kết nối (Mục 2.3 và F4).
"""

import time
from typing import Any, Dict, Optional


class PolicyStoreMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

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
