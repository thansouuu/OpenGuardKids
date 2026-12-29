"""
Module: agent_core/ipc_handlers.py
Mục đích: Các hàm agent phục vụ giao diện của trẻ qua IPC: ghép đôi, watchdog khay (F5),
nhắc nhở, nhiệm vụ, giờ tập trung, nhật ký chặn và kiểm toán.
"""

import logging
import threading
import time
from typing import Any, Dict, List

from process_monitor import localclock

logger = logging.getLogger("ogk.agent")

# Vòng tick chạy vài giây một lần; khoảng cách lớn hơn mức này nghĩa là máy vừa ngủ hoặc bị treo
SLEEP_GAP_SECONDS = 60.0


def has_logged_in_user() -> bool:
    """False khi phiên của tiến trình đang ở màn hình đăng nhập Windows (chưa thể có giao diện / biểu tượng)."""
    try:
        import win32ts

        return bool(win32ts.WTSQuerySessionInformation(
            win32ts.WTS_CURRENT_SERVER_HANDLE, win32ts.WTS_CURRENT_SESSION, win32ts.WTSUserName
        ))
    except Exception:  # không xác định được thì giữ watchdog như cũ
        return True


class AgentIpcMixin:
    """Nhóm phương thức của OGKAgentOrchestrator (xem agent_core/orchestrator.py)."""

    # --------------------------------------------------------------------------
    # IPC: GHÉP ĐÔI, TRAY TRẠNG THÁI, DỮ LIỆU MINH BẠCH (NT1, NT3, NT4, NT5, F5)
    # --------------------------------------------------------------------------
    def pair_via_ipc(self, code: str, device_name: str = "") -> Dict[str, Any]:
        """Nhập mã 8 ký tự lúc cài đặt. Chỉ khi máy chưa được ghép đôi. Không trả bí mật về cho giao diện."""
        was_revoked = self.sync_client.revoked
        if self.cache.load_device_credentials() and not was_revoked:
            raise ValueError("Máy này đã được ghép đôi với phụ huynh.")
        data = self.sync_client.pair_device(code, device_name.strip() or None)
        if was_revoked:
            self.sync_client.clear_revoked_and_resume()  # thiết bị bị thu hồi được ghép đôi lại bằng mã mới của phụ huynh
        # Đồng bộ ngay (không chờ 60 giây): nhịp tim đầu tiên + nhật ký thay đổi luật
        threading.Thread(target=self._post_pair_sync, name="ogk-post-pair", daemon=True).start()
        return {"ok": True, "device_id": data.get("device_id"), "child_id": data.get("child_id")}

    def _post_pair_sync(self) -> None:
        try:
            self.sync_client.send_heartbeat()
            self.sync_client.fetch_and_cache_audit_logs()
        except Exception:
            logger.exception("Đồng bộ sau ghép đôi thất bại")

    def on_tray_status(self, visible: bool) -> Dict[str, Any]:
        """Tray báo biểu tượng đã hiển thị chưa. Không hiển thị được -> agent tự dừng (F5 chống chạy ẩn)."""
        self.tray_reported_visible = bool(visible)
        self._tray_reported_ts = time.time()
        if not visible:
            logger.error("Tray báo không hiển thị được biểu tượng -> agent tự dừng (F5).")
            threading.Thread(target=self._self_stop, name="ogk-self-stop", daemon=True).start()
            return {"ok": True, "agent_stopping": True}
        return {"ok": True, "agent_stopping": False}

    def _self_stop(self) -> None:
        """
        NC-5: agent tự dừng (watchdog F5 / tray không hiển thị được). Trước khi dừng, ghi sự kiện `agent_stopping` và cố
        gửi lên server ngay để phụ huynh nhận thông báo (sau đó heartbeat sẽ ngừng, server cũng phát hiện mất liên lạc).
        """
        self.exit_reason = "tray_unavailable"  # đặt TRƯỚC khi dừng để tiến trình thoát đúng mã
        try:
            self.event_writer.put("quota_warning", "agent_stopping", 0, self.dns_server.rule_engine.policy_id)
            self.event_writer.flush()
            self.sync_client.flush_offline_events()
        except Exception:
            logger.exception("Không gửi được tín hiệu agent_stopping")
        self.stop()

    def _check_tray_watchdog(self) -> None:
        limit = self.require_tray_report_seconds
        if not limit:
            return
        now = time.time()
        previous, self._watchdog_checked_ts = self._watchdog_checked_ts, now
        if (previous is not None and now - previous > SLEEP_GAP_SECONDS) or not has_logged_in_user():
            self._tray_reported_ts = now  # tính lại từ đầu: tray chưa có cơ hội báo
            return
        last = self._tray_reported_ts or self._started_ts
        if now - last > limit:
            logger.error("Không nhận được báo cáo hiển thị từ tray trong %.0f giây -> agent tự dừng (F5).", limit)
            threading.Thread(target=self._self_stop, name="ogk-self-stop", daemon=True).start()

    # --------------------------------------------------------------------------
    # IPC: NHẮC NHỞ (NC-4), NHIỆM VỤ (NC-7), TẬP TRUNG (NC-6)
    # --------------------------------------------------------------------------
    def ipc_get_reminders(self) -> List[Dict[str, Any]]:
        return self.reminders.snapshot()

    def ipc_add_reminder(self, title: str, minutes: Any) -> Dict[str, Any]:
        return self.reminders.add_child_reminder(title, minutes)

    def ipc_done_reminder(self, reminder_id: Any) -> Dict[str, Any]:
        return {"ok": self.reminders.finish(reminder_id)}

    # -- Lời nhắn khẩn của phụ huynh --
    MESSAGE_REPLIES = ("READ", "ON_IT", "NEED_TALK")

    def ipc_get_messages(self) -> List[Dict[str, Any]]:
        return self.cache.list_unread_messages()

    def ipc_ack_message(self, message_id: Any, reply: str) -> Dict[str, Any]:
        """Trẻ bấm trả lời: ghi cục bộ trước (không mất khi mất mạng), gửi lên server ở luồng nền."""
        try:
            mid = int(message_id)
        except (TypeError, ValueError):
            raise ValueError("Mã lời nhắn không hợp lệ")
        if reply not in self.MESSAGE_REPLIES:
            raise ValueError("Câu trả lời không hợp lệ")
        if not self.cache.mark_message_read(mid, reply):
            raise ValueError("Lời nhắn này con đã xác nhận rồi.")
        self.sync_client.ack_messages_in_background()
        return {"ok": True}

    def ipc_get_tasks(self) -> List[Dict[str, Any]]:
        return self.cache.list_tasks()

    def ipc_claim_task(self, task_id: Any, note: str = "") -> Dict[str, Any]:
        """Trẻ bấm 'Con đã xong': ghi cục bộ trước (không mất khi mất mạng), gửi lên server ở luồng nền (NC-7)."""
        try:
            tid = int(task_id)
        except (TypeError, ValueError):
            raise ValueError("Mã nhiệm vụ không hợp lệ")
        task = self.cache.get_task(tid)
        if task is None:
            raise ValueError("Không tìm thấy nhiệm vụ này.")
        if task["status"] != "ASSIGNED" or not self.cache.mark_task_claimed(tid, note):
            raise ValueError("Nhiệm vụ này đã được báo xong rồi, con chờ Bố/Mẹ xem nhé.")
        self.sync_client.claim_task_in_background()
        return {"ok": True, "task": self.cache.get_task(tid)}

    def _record_focus_event(self, subject: str, duration_sec: int = 0) -> None:
        self.event_writer.put("quota_warning", subject, int(duration_sec), self.dns_server.rule_engine.policy_id)

    def ipc_start_focus(self, minutes: Any) -> Dict[str, Any]:
        snap = self.focus.start(minutes, "CHILD")
        self._record_focus_event("focus_start", int(minutes) * 60)
        self.tray_ui.notify(
            title="🎯 Con bắt đầu giờ tập trung",
            message=f"Đến {localclock.strftime_local('%H:%M', snap['ends_ts'])}. Chúc con học thật tốt!",
            category="FOCUS_NT",
        )
        return snap

    def ipc_stop_focus(self) -> Dict[str, Any]:
        stopped = self.focus.stop("CHILD")  # PermissionError nếu phiên do Bố/Mẹ đặt
        if stopped:
            self.tray_ui.notify(title="🎯 Con đã dừng giờ tập trung", message="Con có thể dùng máy như bình thường.", category="FOCUS_NT")
        return {"ok": stopped}

    def _poll_focus_end(self) -> None:
        ended = self.focus.poll_end()
        if ended:
            self._record_focus_event("focus_end", ended["duration_sec"])
            if not ended["early"]:
                self.tray_ui.notify(
                    title="🎉 Hết giờ tập trung",
                    message="Con làm tốt lắm! Con có thể nghỉ ngơi hoặc dùng máy như bình thường.",
                    category="FOCUS_NT",
                )

    def get_recent_blocks(self) -> List[Dict[str, Any]]:
        return list(self.recent_blocks)

    def get_audit_items(self) -> List[Dict[str, Any]]:
        """Nhật ký thay đổi luật của phụ huynh đã lưu cục bộ (NT5)."""
        import json as _json

        items = []
        for row in self.cache.get_local_child_summary().get("audit_logs", []):
            item = dict(row)
            for key in ("old_value_json", "new_value_json"):
                raw = item.pop(key, None)
                try:
                    item[key[: -len("_json")]] = _json.loads(raw) if raw is not None else None
                except (TypeError, ValueError):
                    item[key[: -len("_json")]] = raw
            items.append(item)
        return items
