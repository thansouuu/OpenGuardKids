"""
Module: local_cache/feature_store.py
Mục đích: Kho khóa-giá trị nhỏ, nhắc nhở (NC-4) và nhiệm vụ thưởng giờ (NC-7).
"""

import json
import time
from typing import Any, Dict, List, Optional

try:
    from dns_proxy.rules import extract_registered_domain
except ImportError:
    def extract_registered_domain(domain: str) -> str:
        return domain.strip().lower().split("/")[0].split(":")[0]


class FeatureStoreMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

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

    def update_request_note(self, server_id: int, note: str) -> None:
        """Cập nhật lời nhắn của yêu cầu đã có kết quả (không đổi trạng thái)."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE offline_requests SET parent_note = ? WHERE server_id = ? AND status != 'PENDING';",
                (str(note).strip()[:500], int(server_id)),
            )
            conn.commit()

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
