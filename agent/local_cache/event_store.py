"""
Module: local_cache/event_store.py
Mục đích: Hàng đợi sự kiện ngoại tuyến chuẩn 7 trường F3 kèm idempotency_key.
"""

import json
import time
from typing import Any, Dict, Optional, Tuple


class EventStoreMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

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
