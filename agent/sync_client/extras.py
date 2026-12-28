"""
Module: sync_client/extras.py
Mục đích: Đồng bộ nhắc nhở của phụ huynh và nhiệm vụ thưởng giờ (NC-4, NC-7), nhận lại kết quả duyệt yêu cầu.
"""

import logging
import threading
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ogk.agent.sync")


class ExtrasMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # NC-4 / NC-7: nhắc nhở của phụ huynh + nhiệm vụ thưởng giờ
    # --------------------------------------------------------------------------
    @staticmethod
    def _extract_items(data: Any) -> Optional[List[Dict[str, Any]]]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data["items"]
        return None

    def fetch_and_cache_reminders(self) -> bool:
        """GET /api/v1/device/reminders -> bộ đệm. Server cũ chưa có endpoint (404) thì bỏ qua êm."""
        if not self.cache.load_device_credentials():
            return False
        status_code, data = self._request_json("GET", "/api/v1/device/reminders", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        if items is None:
            return False
        self.cache.sync_parent_reminders(items)
        return True

    def fetch_and_apply_request_decisions(self) -> int:
        """
        GET /api/v1/device/requests: Phụ huynh duyệt/từ chối khi máy ĐANG NGOẠI TUYẾN thì lệnh qua WebSocket bị lỡ (hàng đợi
        lệnh nằm trong RAM của server). Mỗi heartbeat agent hỏi lại để trẻ vẫn thấy kết quả + lời nhắn (NT3).
        Chỉ cập nhật yêu cầu còn ĐANG CHỜ ở máy; yêu cầu đã có kết quả thì bỏ qua (idempotent).
        """
        if not self.cache.load_device_credentials():
            return 0
        status_code, data = self._request_json("GET", "/api/v1/device/requests", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        applied = 0
        for item in items or []:
            status = str(item.get("status", "")).upper()
            req_id = item.get("id")
            if status in ("APPROVED", "REJECTED") and isinstance(req_id, int) and not isinstance(req_id, bool):
                note = str(item.get("parent_note") or "")
                if self.cache.resolve_request(status, note, server_id=req_id):
                    applied += 1
                elif note:
                    self.cache.update_request_note(req_id, note)  # phụ huynh sửa lời nhắn sau khi đã duyệt
        return applied

    def fetch_and_cache_tasks(self) -> bool:
        if not self.cache.load_device_credentials():
            return False
        status_code, data = self._request_json("GET", "/api/v1/device/tasks", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        if items is None:
            return False
        self.cache.replace_tasks(items)
        return True

    def flush_task_claims(self) -> int:
        """Gửi các lần trẻ báo 'Con đã xong' chưa tới server (ngoại tuyến hoặc gửi nền thất bại)."""
        if not self.cache.load_device_credentials():
            return 0
        sent = 0
        for claim in self.cache.get_pending_task_claims():
            status_code, _ = self._request_json(
                "POST",
                f"/api/v1/device/tasks/{int(claim['id'])}/claim",
                payload={"note": claim.get("note", "")},
                headers=self.get_valid_auth_headers(),
            )
            # 409: server đã ghi nhận trước đó -> coi như đã gửi (không gửi lặp)
            if status_code in (200, 201, 409):
                self.cache.mark_task_claim_synced(int(claim["id"]))
                sent += 1
        return sent

    # --------------------------------------------------------------------------
    # Lời nhắn khẩn của phụ huynh
    # --------------------------------------------------------------------------
    def fetch_and_cache_messages(self) -> bool:
        """GET /api/v1/device/messages -> bộ đệm; tin mới được báo qua `on_new_messages` (cả đường WebSocket lẫn heartbeat)."""
        if not self.cache.load_device_credentials():
            return False
        status_code, data = self._request_json("GET", "/api/v1/device/messages", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        if items is None:
            return False
        fresh = self.cache.replace_unread_messages(items)
        if fresh and self.on_new_messages:
            self.on_new_messages(fresh)
        return True

    def flush_message_acks(self) -> int:
        """Gửi các lần trẻ bấm trả lời chưa tới server."""
        if not self.cache.load_device_credentials():
            return 0
        sent = 0
        for ack in self.cache.get_pending_message_acks():
            status_code, _ = self._request_json(
                "POST",
                f"/api/v1/device/messages/{int(ack['id'])}/ack",
                payload={"reply": ack["reply"]},
                headers=self.get_valid_auth_headers(),
            )
            # 409: đã xác nhận trước đó; 404: phụ huynh đã xóa dữ liệu -> không gửi lại
            if status_code in (200, 201, 404, 409):
                self.cache.drop_message(int(ack["id"]))
                sent += 1
        return sent

    def ack_messages_in_background(self) -> None:
        threading.Thread(
            target=lambda: self._safe(self.flush_message_acks), name="ogk-message-ack", daemon=True
        ).start()

    def sync_extras(self) -> None:
        """Đồng bộ nhắc nhở + nhiệm vụ mỗi heartbeat. Lỗi ở đây không được làm hỏng heartbeat."""
        if not self._extras_lock.acquire(blocking=False):
            return
        try:
            # Gửi câu trả lời trước, rồi mới tải tin chưa đọc
            self.flush_message_acks()
            self.fetch_and_cache_messages()
            self.fetch_and_cache_reminders()
            self.flush_task_claims()
            self.fetch_and_cache_tasks()
            self.fetch_and_apply_request_decisions()
        except Exception:
            logger.exception("Đồng bộ nhắc nhở/nhiệm vụ thất bại (sẽ thử lại ở heartbeat sau)")
        finally:
            self._extras_lock.release()

    def claim_task_in_background(self) -> None:
        threading.Thread(
            target=lambda: self._safe(self.flush_task_claims), name="ogk-task-claim", daemon=True
        ).start()

    @staticmethod
    def _safe(fn: Any) -> None:
        try:
            fn()
        except Exception:
            logger.exception("Tác vụ nền thất bại")

    def handle_remote_command(self, command_msg: Dict[str, Any]) -> None:
        """
        Thực thi tức thì các lệnh khẩn cấp nhận qua WebSocket hoặc Heartbeat (< 5 giây - Mục 2.3, F3, F4):
        - `LOCK_NOW`        : Khóa/hạn chế ngay lập tức kèm lý do của phụ huynh (NT4).
        - `UNLOCK`          : Mở khóa máy tính.
        - `ADD_TIME`        : Cộng thêm số phút giải trí (`minutes`) cho trẻ.
        - `SYNC_POLICY`     : Tải và xác thực chữ ký HMAC-SHA256 gói chính sách mới.
        - `WIPE_LOCAL_CACHE`: Xóa toàn bộ dữ liệu sự kiện trong bộ đệm SQLite của Agent (Mục F3 BẮT BUỘC).
        """
        # Bỏ qua lệnh đã xử lý (cùng command_id có thể đến cả qua WebSocket lẫn heartbeat)
        command_id = command_msg.get("command_id")
        if command_id:
            command_id = str(command_id)
            if command_id in self._seen_command_ids:
                return
            if len(self._seen_command_order) == self._seen_command_order.maxlen:
                self._seen_command_ids.discard(self._seen_command_order[0])
            self._seen_command_ids.add(command_id)
            self._seen_command_order.append(command_id)

        cmd_type = str(command_msg.get("type", "")).upper()
        payload = command_msg.get("payload") or {}

        if cmd_type == "LOCK_NOW":
            self.is_locked_by_parent = True
            self.lock_reason = str(payload.get("reason", "Phụ huynh tạm khóa máy từ xa."))
            self.cache.enqueue_f3_event(
                event_type="locked",
                subject="remote_lock_now",
                duration_sec=0,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "UNLOCK":
            self.is_locked_by_parent = False
            self.lock_reason = ""
            self.cache.enqueue_f3_event(
                event_type="override_granted",
                subject="remote_unlock",
                duration_sec=0,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "ADD_TIME":
            minutes = int(payload.get("minutes", 15))
            if self.screen_time_manager is not None:
                self.screen_time_manager.grant_extension(minutes)
            self.is_locked_by_parent = False
            # NT3: phụ huynh duyệt yêu cầu xin giờ -> cập nhật lịch sử yêu cầu của trẻ
            req_id = payload.get("request_id")
            if isinstance(req_id, int):
                self.cache.resolve_request("APPROVED", str(payload.get("parent_note") or ""), server_id=req_id)
            # NC-7: duyệt nhiệm vụ -> thưởng giờ (đã cộng ở trên) và cập nhật trạng thái nhiệm vụ
            task_id = payload.get("task_id")
            if isinstance(task_id, int) and not isinstance(task_id, bool):
                self.cache.resolve_task(task_id, "APPROVED", str(payload.get("parent_note") or ""))
            self.cache.enqueue_f3_event(
                event_type="override_granted",
                subject=f"+{minutes}m",
                duration_sec=minutes * 60,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "SYNC_MESSAGES":
            self.fetch_and_cache_messages()

        elif cmd_type == "SYNC_REMINDERS":
            self.fetch_and_cache_reminders()

        elif cmd_type == "SYNC_TASKS":
            self.fetch_and_cache_tasks()

        elif cmd_type == "FOCUS_START":
            if self.focus_session is not None:
                try:
                    self.focus_session.start(payload.get("minutes", 25), "PARENT", str(payload.get("reason") or ""))
                except (ValueError, PermissionError):
                    logger.warning("Bỏ qua FOCUS_START không hợp lệ: %r", payload)

        elif cmd_type == "FOCUS_STOP":
            if self.focus_session is not None:
                self.focus_session.stop("PARENT")

        elif cmd_type == "REQUEST_REJECTED":
            # NT3: phụ huynh từ chối, kèm lời nhắn -> cập nhật lịch sử yêu cầu của trẻ
            req_id = payload.get("request_id")
            self.cache.resolve_request(
                "REJECTED",
                str(payload.get("parent_note") or ""),
                server_id=req_id if isinstance(req_id, int) else None,
            )

        elif cmd_type == "SYNC_POLICY":
            # Duyệt yêu cầu mở web: server gửi SYNC_POLICY kèm `domain` (không có request_id)
            if str(payload.get("reason", "")) == "UNBLOCK_DOMAIN_APPROVED" and payload.get("domain"):
                self.cache.resolve_request(
                    "APPROVED",
                    str(payload.get("parent_note") or ""),
                    request_type="UNBLOCK_DOMAIN",
                    subject=str(payload["domain"]),
                )
            self.fetch_and_apply_latest_policy()
            self.fetch_and_cache_audit_logs()

        elif cmd_type == "WIPE_LOCAL_CACHE":
            # Mục F3 BẮT BUỘC: Nút 'Xóa toàn bộ dữ liệu của con tôi' xóa đồng thời trên server và bộ đệm agent
            self.cache.wipe_all_activity_data()
            if self.screen_time_manager is not None:
                self.screen_time_manager.telemetry_events.clear()
                self.screen_time_manager.app_usage_seconds.clear()

        if self.on_urgent_command:
            self.on_urgent_command(cmd_type, payload)
