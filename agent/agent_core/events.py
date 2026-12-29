"""
Module: agent_core/events.py
Mục đích: Định danh sau ghép đôi (AG-07), thu hồi thiết bị, và các hàm xử lý sự kiện (callback) của
ScreenTimeManager / DNS / lệnh khẩn / yêu cầu của trẻ / hết hạn chính sách ngoại tuyến.
"""

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from dns_proxy.rules import extract_registered_domain
from process_monitor import localclock
from features.bypass_detector import CODE_LABELS as BYPASS_LABELS, dns_changed_away

logger = logging.getLogger("ogk.agent")


class AgentEventsMixin:
    """Nhóm phương thức của OGKAgentOrchestrator (xem agent_core/orchestrator.py)."""

    # --------------------------------------------------------------------------
    # ĐỊNH DANH THẬT SAU KHI GHÉP ĐÔI (AG-07)
    # --------------------------------------------------------------------------
    def _identity(self) -> Tuple[Optional[str], Optional[int]]:
        """(device_id, child_id) thật cho bộ ghi sự kiện; (None, None) nếu chưa ghép đôi."""
        dev = self.screen_time_manager.device_id
        if not dev or dev == "dev_local":
            return None, None
        try:
            return dev, int(self.screen_time_manager.child_id)
        except (TypeError, ValueError):
            return dev, None

    def _apply_identity_from_cache(self) -> None:
        try:
            creds = self.cache.load_device_credentials()
        except Exception:
            logger.exception("Không đọc được thông tin thiết bị đã lưu")
            return
        if creds:
            self._on_paired(creds["device_id"], creds["child_id"])

    def _on_device_revoked(self) -> None:
        """Phụ huynh đã thu hồi thiết bị này trên server (2.2): nói rõ cho trẻ, không im lặng (NT1, NT4)."""
        self.tray_ui.notify(
            title="🔌 Bố/Mẹ đã gỡ máy này khỏi OpenGuard Kids",
            message=(
                "Máy không còn đồng bộ với Bố/Mẹ nữa. Các quy tắc đã lưu vẫn giữ nguyên; muốn kết nối lại, "
                "nhờ Bố/Mẹ tạo mã ghép đôi mới rồi nhập vào cửa sổ OpenGuard Kids."
            ),
            category="REVOKED_NT4",
        )

    def _on_paired(self, device_id: str, child_id: int) -> None:
        self.screen_time_manager.set_identity(device_id, child_id)
        self.dns_server.device_id = str(device_id)
        self.dns_server.child_id = child_id

    # --------------------------------------------------------------------------
    # CALLBACKS NỘI BỘ KẾT NỐI CÁC PHÂN HỆ (NT1, NT2, NT4, F3)
    # --------------------------------------------------------------------------
    # --------------------------------------------------------------------------
    # NC-9: PHÁT HIỆN LÁCH LUẬT (VPN / PROXY / ĐỔI DNS)
    # --------------------------------------------------------------------------
    def _dns_was_changed(self) -> bool:
        """Chỉ có ý nghĩa khi agent đang quản lý DNS card mạng; ngược lại DNS do người dùng đặt, không phải vi phạm."""
        adapters = getattr(self, "_adapters_changed", None)
        return bool(adapters) and dns_changed_away(adapters)

    def _check_bypass(self) -> None:
        """Gọi trong vòng tick, không chặn (quét chạy ở luồng phụ). Mỗi tín hiệu MỚI -> sự kiện quota_warning `bypass_<mã>` (server tạo thông báo cho phụ huynh)
        + thông báo cho trẻ biết (NT1: không giám sát lén)."""
        if self.bypass_detector is None:
            return
        for code in self.bypass_detector.poll_background():
            label = BYPASS_LABELS.get(code, code)
            logger.warning("NC-9: phát hiện trẻ %s", label)
            self.event_writer.put("quota_warning", f"bypass_{code}", 0, self.dns_server.rule_engine.policy_id)
            self.tray_ui.notify(
                title="🛡️ Bố/Mẹ sẽ được báo",
                message=f"Máy đang {label}. Việc này có thể làm bộ lọc không hoạt động nên Bố/Mẹ sẽ nhận được thông báo. "
                        + ("Con hãy nhờ Bố/Mẹ chuyển sang tài khoản thường nhé." if code == "admin"
                           else "Con hãy tắt đi hoặc nói chuyện với Bố/Mẹ nhé."),
                category="BYPASS_NT1",
            )

    def _on_parent_messages(self, messages) -> None:
        """Lời nhắn khẩn mới: thông báo để giao diện của trẻ đưa cửa sổ lên và hiện nội dung."""
        for message in messages:
            self.tray_ui.notify(
                title=f"📣 Lời nhắn khẩn từ {message['sender']}",
                message=message["text"],
                category="PARENT_MESSAGE_NT",
            )

    def _on_manager_event(self, evt) -> None:
        """Mọi sự kiện F3 do ScreenTimeManager phát sinh (app_start/app_stop/quota_warning/locked...) -> hàng đợi ghi nền."""
        self.event_writer.put(str(evt.type), evt.subject, evt.duration_sec, evt.policy_id, evt.ts)

    def _on_screen_time_warning(self, remaining_minutes: int, warning_type: str) -> None:
        # Sự kiện quota_warning đã do ScreenTimeManager ghi (qua _on_manager_event); ở đây chỉ báo cho trẻ.
        if warning_type == "BREAK_REMINDER":
            self.tray_ui.notify(
                title="🌿 Đến giờ nghỉ mắt một chút nhé!",
                message=f"Con đã dùng máy liên tục {remaining_minutes} phút. Nhìn xa 20 giây, đứng dậy vươn vai rồi quay lại nhé.",
                category="BREAK_NT",
            )
            return
        self.tray_ui.notify_quota_warning(remaining_minutes, warning_type)

    def _on_screen_time_action(self, action: str, process_name: str, reason: str) -> None:
        owner = f"Phụ huynh ({self.dns_server.rule_engine.policy_id})"
        if action == "BLOCKED_APP" and reason == "FOCUS_MODE":
            reason, owner = self.focus.describe_reason(), self.focus.owner_label()
        if action == "BLOCKED_APP":
            self._remember_block("app", process_name, reason, owner)
            self.tray_ui.notify_explainable_block(target_subject=process_name, reason=reason, rule_owner=owner)
        elif action == "ENFORCE":
            self.tray_ui.notify_explainable_block(
                target_subject=process_name,
                reason=f"Hết hạn mức hoặc đến giờ nghỉ ngơi ({reason}). Máy sẽ khóa sau khoảng ân hạn để con kịp lưu bài.",
                rule_owner="Phụ huynh",
            )
        elif action == "LOCKED":
            self.tray_ui.notify(
                title="🔒 Máy đã được khóa",
                message=f"Lý do: {reason}. Con có thể bấm 'Xin thêm giờ' sau khi mở khóa.",
                category="LOCKED_NT4",
            )
        elif action == "CLOCK_TAMPERED" and process_name == "system_timezone":
            self.tray_ui.notify(
                title="🕒 Đã phát hiện đổi múi giờ",
                message="Giờ nghỉ ngơi, lịch dùng máy và hạn mức vẫn tính theo múi giờ lúc Bố/Mẹ cài đặt. Bố/Mẹ sẽ được báo.",
                category="CLOCK_TAMPER_NT4",
            )
        elif action == "CLOCK_TAMPERED":
            self.tray_ui.notify(
                title="🕒 Đã phát hiện thay đổi đồng hồ hệ thống",
                message="Thời gian dùng máy vẫn được tính theo đồng hồ chuẩn của phần cứng, không bị ảnh hưởng.",
                category="CLOCK_TAMPER_NT4",
            )

    def _remember_block(self, kind: str, subject: str, reason: str, owner: str) -> None:
        """Lưu vào danh sách 'vừa bị chặn' (chỉ RAM) để giao diện trẻ hiển thị lý do + ai đặt luật (NT4)."""
        now = time.time()
        if self.recent_blocks:
            last = self.recent_blocks[0]
            if last["subject"] == subject and now - last["ts"] < 30:
                return  # trình duyệt thử lại liên tục -> không lặp mục
        self.recent_blocks.appendleft(
            {"ts": int(now), "kind": kind, "subject": subject, "reason": reason, "rule_owner": owner}
        )

    def _on_dns_packet_event(self, qname: str, action: str, reason: str) -> None:
        sld = extract_registered_domain(qname)
        evt_type = "blocked_domain" if action == "BLOCKED" else "domain_query"
        # Chỉ thêm vào hàng đợi RAM (vài micro-giây); việc ghi SQLite do luồng nền làm theo lô (AG-09)
        self.event_writer.put(evt_type, sld, 0, self.dns_server.rule_engine.policy_id)
        if action == "BLOCKED":
            owner = f"Phụ huynh ({self.dns_server.rule_engine.policy_id})"
            self._remember_block("domain", sld, reason, owner)
            # Trình duyệt thử lại nhiều lần: chỉ thông báo tối đa 1 lần/phút cho mỗi tên miền
            now = time.time()
            if now - self._last_block_notice.get(sld, 0.0) >= 60.0:
                self._last_block_notice[sld] = now
                self.tray_ui.notify_explainable_block(target_subject=sld, reason=reason, rule_owner=owner)

    def _on_urgent_remote_command(self, cmd_type: str, payload: Dict[str, Any]) -> None:
        if cmd_type == "LOCK_NOW":
            reason = str(payload.get("reason", "Phụ huynh yêu cầu tạm khóa máy."))
            self.tray_ui.notify(
                title="🔒 Thông báo tạm khóa máy từ Bố/Mẹ",
                message=f"Lý do: {reason}",
                category="URGENT_LOCK_NT4",
            )
            # Khóa NGAY (không chờ vòng tick) để lệnh khẩn có hiệu lực trong vài giây (F4)
            self.screen_time_manager.lock_workstation(reason="PARENT_LOCK", subject="parent_lock", record_event=False)
        elif cmd_type == "ADD_TIME":
            minutes = int(payload.get("minutes", 15))
            self.tray_ui.notify(
                title=f"🎉 Bố/Mẹ vừa cộng thêm +{minutes} phút!",
                message=(
                    "Nhiệm vụ của con đã được duyệt, con được thưởng thêm giờ. Giỏi lắm!"
                    if payload.get("task_id") is not None
                    else "Yêu cầu của con đã được duyệt. Chúc con học tập và giải trí vui vẻ!"
                ),
                category="OVERRIDE_GRANTED_NT3",
            )
        elif cmd_type == "FOCUS_START":
            snap = self.focus.snapshot()
            if snap["active"]:
                self._record_focus_event("focus_start", snap["remaining_seconds"])
                self.tray_ui.notify(
                    title="🎯 Bố/Mẹ bắt đầu giờ tập trung",
                    message=f"Đến {localclock.strftime_local('%H:%M', snap['ends_ts'])}. Game và mạng xã hội tạm nghỉ, việc học vẫn dùng bình thường.",
                    category="FOCUS_NT",
                )
        elif cmd_type == "FOCUS_STOP":
            self.tray_ui.notify(title="🎯 Bố/Mẹ đã kết thúc giờ tập trung", message="Con có thể dùng máy như bình thường.", category="FOCUS_NT")
        elif cmd_type == "SYNC_REMINDERS":
            self.tray_ui.notify(title="⏰ Bố/Mẹ vừa cập nhật nhắc nhở", message="Con xem mục 'Nhắc nhở của con' nhé.", category="REMINDER_NT")
        elif cmd_type == "SYNC_TASKS":
            self.tray_ui.notify(title="⭐ Có nhiệm vụ mới / cập nhật", message="Con xem mục 'Nhiệm vụ của con' nhé.", category="TASK_NT")
        elif cmd_type == "UNLOCK":
            self.tray_ui.notify(
                title="🔓 Bố/Mẹ đã mở khóa máy",
                message="Con có thể tiếp tục sử dụng máy tính.",
                category="UNLOCK_NT4",
            )
        elif cmd_type == "REQUEST_REJECTED":
            note = str(payload.get("parent_note") or "")
            self.tray_ui.notify(
                title="💬 Bố/Mẹ đã trả lời yêu cầu của con",
                message=("Bố/Mẹ chưa đồng ý lần này" + (f": {note}" if note else ".")),
                category="REQUEST_REJECTED_NT3",
            )
        elif cmd_type == "SYNC_POLICY":
            self.tray_ui.notify(
                title="📋 Bố/Mẹ vừa cập nhật quy tắc",
                message="Con có thể xem nhật ký thay đổi quy tắc trong mục 'Nhật ký của Bố/Mẹ'.",
                category="POLICY_UPDATED_NT5",
            )
        elif cmd_type == "WIPE_LOCAL_CACHE":
            # F3: xóa cả sự kiện đang chờ ghi và dữ liệu hiển thị cục bộ trong RAM
            self.event_writer.discard_pending()
            self.cache.wipe_all_activity_data()
            self.recent_blocks.clear()
            self.tray_ui.notifications_history.clear()

    def _handle_ipc_child_request(self, request_type: str, subject: str, reason: str) -> Dict[str, Any]:
        # background=True: nút bấm trả về ngay, việc gửi lên server chạy nền (đã ghi hàng đợi cục bộ trước)
        return self.sync_client.submit_child_unlock_request(
            request_type=request_type,
            subject=subject,
            reason=reason,
            background=True,
        )

    def get_child_requests(self) -> List[Dict[str, Any]]:
        """Lịch sử yêu cầu của trẻ + phản hồi của phụ huynh (NT3), cho GET /ipc/requests."""
        return self.cache.list_requests(limit=50)

    def _on_block_page_unblock(self, domain: str, note: str) -> None:
        """Trẻ bấm 'Con nghĩ trang này bị chặn nhầm' trên trang giải thích chặn (NT3)."""
        self.sync_client.submit_child_unlock_request(
            request_type="UNBLOCK_DOMAIN",
            subject=domain,
            reason=note or "Con nghĩ trang này bị chặn nhầm.",
            background=True,
        )

    # --------------------------------------------------------------------------
    # CHÍNH SÁCH HẾT HẠN KHI MẤT KẾT NỐI (AG-12, Mục 2.3)
    # --------------------------------------------------------------------------
    def _check_offline_expiry(self) -> bool:
        """
        Kiểm tra ĐỊNH KỲ (không chỉ lúc khởi động): nếu quá `offline_expiry_days` ngày không liên lạc được với server,
        áp dụng chế độ hết hạn (SAFE_EDUCATIONAL / FAIL_OPEN / FAIL_CLOSED) lên bộ đếm giờ và bộ lọc DNS đang chạy.
        Trả về True nếu đang ở trạng thái hết hạn.
        """
        policy = self.cache.load_cached_policy()
        if not policy:
            return False
        expired = bool(policy.get("is_offline_expired"))
        if expired and not self._offline_expiry_applied:
            self.sync_client._apply_verified_policy_to_engines(policy)
            self._offline_expiry_applied = True
            mode = policy.get("expiry_mode_applied", "SAFE_EDUCATIONAL")
            self.event_writer.put("quota_warning", "offline_expired", 0, self.dns_server.rule_engine.policy_id)
            self.tray_ui.notify(
                title="📡 Máy đã lâu chưa kết nối với Bố/Mẹ",
                message=f"Máy tạm áp dụng chế độ an toàn khi mất kết nối ({mode}) cho đến khi kết nối lại.",
                category="OFFLINE_EXPIRED_NT4",
            )
        return expired

    def _on_heartbeat_ok(self) -> None:
        """Heartbeat thành công: nếu đang ở chế độ hết hạn offline thì tải lại chính sách thật của phụ huynh."""
        if self._offline_expiry_applied:
            if self.sync_client.fetch_and_apply_latest_policy():
                self._offline_expiry_applied = False
                self.tray_ui.notify(
                    title="✅ Đã kết nối lại với Bố/Mẹ",
                    message="Máy đã nhận lại quy tắc mới nhất.",
                    category="ONLINE_AGAIN_NT4",
                )
