"""
Module: local_cache/audit_store.py
Mục đích: Nhật ký thay đổi luật cho trẻ xem ngoại tuyến (NT5) và xóa dữ liệu quá 90 ngày / xóa toàn bộ (F3).
"""

import json
import time
from typing import Any, Dict, List, Optional, Tuple

from local_cache.constants import RETENTION_SECONDS


class AuditStoreMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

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
