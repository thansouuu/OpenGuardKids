"""
Module: local_cache/request_store.py
Mục đích: Hàng đợi yêu cầu của trẻ (NT3) và báo cáo cục bộ (NT5).
"""

import json
import time
import uuid
from typing import Any, Dict, List, Optional

from local_cache.constants import VALID_F3_EVENT_TYPES

try:
    from dns_proxy.rules import extract_registered_domain
except ImportError:
    def extract_registered_domain(domain: str) -> str:
        return domain.strip().lower().split("/")[0].split(":")[0]


class RequestStoreMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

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

    def skip_foreign_rows(self, device_id: str, child_id: int) -> int:
        """
        Sự kiện / yêu cầu ghi trước khi ghép đôi (dev_local) hoặc của lần ghép đôi cũ không bao giờ được server nhận
        (HTTP 403 cho cả lô). Đánh dấu đã xử lý để không kẹt hàng đợi; dữ liệu vẫn còn cho báo cáo trên máy.
        """
        skipped = 0
        with self._connect() as conn:
            for table in ("offline_events", "offline_requests"):
                skipped += conn.execute(
                    f"UPDATE {table} SET synced = 1 WHERE synced = 0 AND (device_id != ? OR child_id != ?);",
                    (str(device_id), int(child_id)),
                ).rowcount
            conn.commit()
        return skipped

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
