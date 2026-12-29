"""
Module: sync_client/heartbeat.py
Mục đích: Nhịp tim 60 giây, đồng bộ sự kiện theo lô và xử lý lệnh khẩn (Mục 2.3, F3, F4).
"""

import logging
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger("ogk.agent.sync")


class HeartbeatMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # 4. NHỊP TIM 60 GIÂY, ĐỒNG BỘ SỰ KIỆN LÔ & LỆNH KHẨN CẤP (MỤC 2.3, F3, F4)
    # --------------------------------------------------------------------------
    def send_heartbeat(self) -> Optional[Dict[str, Any]]:
        """
        Gửi nhịp tim định kỳ mỗi 60 giây lên `/api/v1/heartbeat` (Mục 2.3):
        - Báo cáo thời lượng đã dùng và `policy_version` hiện tại.
        - Nếu `sync_policy_required == True` -> tự động tải và xác thực Policy mới nhất.
        - Thực thi toàn bộ các lệnh chờ trong `pending_commands`.
        - Đồng thời đẩy các sự kiện ngoại tuyến trong hàng đợi SQLite lên Server.
        """
        creds = self.cache.load_device_credentials()
        if not creds or self.revoked:
            return None

        ent_sec = int(self.screen_time_manager.entertainment_seconds_used) if self.screen_time_manager else 0
        study_sec = int(self.screen_time_manager.study_seconds_used) if self.screen_time_manager else 0

        status_code, data = self._request_json(
            "POST",
            "/api/v1/heartbeat",
            payload={
                "device_id": creds["device_id"],
                "policy_version": self.rule_engine.policy_version,
                "entertainment_used_sec": ent_sec,
                "study_used_sec": study_sec,
                # Để phụ huynh biết agent đang khóa/chặn THẬT (--enforce) hay chỉ ở chế độ thử (chỉ thông báo)
                "enforcing": bool(getattr(self, "enforcing", False)),
            },
            headers=self.get_valid_auth_headers(),
        )
        if status_code == 403:
            self._mark_revoked()  # 403 từ heartbeat = token của thiết bị đã thu hồi
            return None
        if status_code != 200 or not isinstance(data, dict):
            return None

        # Liên lạc thành công: cập nhật mốc "lần cuối kết nối" và báo cho orchestrator (AG-12)
        self.cache.touch_last_synced()
        if self.on_heartbeat_ok is not None:
            try:
                self.on_heartbeat_ok()
            except Exception:
                logger.exception("on_heartbeat_ok thất bại")

        # Chống chỉnh giờ rồi khởi động lại (F1): đối chiếu đồng hồ tin cậy với giờ máy chủ
        if self.screen_time_manager is not None:
            self.screen_time_manager.sync_trusted_time(data.get("server_time"))

        # F3: phụ huynh đã xóa dữ liệu (có thể khi máy này ngoại tuyến và lệnh trong hàng chờ đã mất) -> xóa bản cũ
        # TRƯỚC khi đẩy hàng đợi lên server
        self._apply_data_wipe(data.get("data_wiped_ts"))

        if data.get("sync_policy_required"):
            self.fetch_and_apply_latest_policy()
            self.fetch_and_cache_audit_logs()

        for cmd in data.get("pending_commands", []):
            self.handle_remote_command(cmd)

        # Đồng bộ hàng đợi sự kiện ngoại tuyến và yêu cầu của trẻ
        self.flush_offline_events()
        self.flush_offline_requests()
        self.sync_extras()
        return data

    def _apply_data_wipe(self, wiped_ts: Any) -> None:
        if isinstance(wiped_ts, bool) or not isinstance(wiped_ts, int) or wiped_ts <= 0:
            return
        if self.pre_flush_hook is not None:  # ghi nốt hàng đợi trong RAM để xóa được cả phần chưa xuống đĩa
            try:
                self.pre_flush_hook()
            except Exception:
                logger.exception("pre_flush_hook thất bại")
        removed = self.cache.delete_activity_before(wiped_ts)
        if removed:
            logger.info("Đã xóa %d bản ghi cục bộ cũ hơn lần xóa dữ liệu của phụ huynh", removed)

    def flush_offline_events(self, batch_size: int = 200, max_batches: int = 50) -> int:
        """
        Đồng bộ các sự kiện chuẩn 7 trường F3 từ bộ đệm SQLite lên `/api/v1/events/batch` (Mục 2.3 & F3).
        Đẩy LẶP từng lô (tối đa 500 sự kiện/lô theo hợp đồng giao thức) cho đến khi hết hàng đợi hoặc gặp lỗi,
        để hàng đợi không phình mãi. `idempotency_key` đảm bảo không bao giờ bị đếm trùng.
        """
        creds = self.cache.load_device_credentials()
        if not creds:
            return 0
        self.cache.skip_foreign_rows(creds["device_id"], creds["child_id"])
        if self.pre_flush_hook is not None:
            try:
                self.pre_flush_hook()
            except Exception:
                logger.exception("pre_flush_hook thất bại")
        batch_size = max(1, min(int(batch_size), 500))
        total_synced = 0
        for _ in range(max_batches):
            unsynced = self.cache.get_unsynced_events(limit=batch_size)
            if not unsynced:
                break
            status_code, _ = self._request_json(
                "POST",
                "/api/v1/events/batch",
                payload=unsynced,
                headers=self.get_valid_auth_headers(),
            )
            if status_code not in (200, 201):
                break
            keys = [item["idempotency_key"] for item in unsynced]
            total_synced += self.cache.mark_events_synced(keys)
        return total_synced

    def submit_child_unlock_request(
        self, request_type: str, subject: str, reason: str, background: bool = False
    ) -> Dict[str, Any]:
        """
        Trẻ bấm nút 'Xin thêm giờ' (`TIME_EXTENSION`) hoặc 'Con nghĩ trang này bị chặn nhầm' (`UNBLOCK_DOMAIN`) (NT3).
        Luôn ghi hàng đợi cục bộ TRƯỚC. Nếu có mạng thì gửi tới `/api/v1/requests`; mất mạng thì để gửi sau.
        `background=True`: việc gửi lên server chạy ở luồng nền để nút bấm trả về ngay (mạng chập chờn có thể
        chờ vài giây mỗi lần gọi); heartbeat 60 giây sẽ thử lại nếu lần này thất bại.
        """
        queued = self.cache.enqueue_unlock_request(request_type=request_type, subject=subject, reason=reason)
        # Ghi nhận sự kiện unlock_request vào hàng đợi F3
        self.cache.enqueue_f3_event(
            event_type="unlock_request",
            subject=queued["subject"],
            duration_sec=0,
            policy_id=self.rule_engine.policy_id,
        )
        if background:
            def _push() -> None:
                try:
                    self.flush_offline_requests()
                    self.flush_offline_events()
                except Exception:
                    logger.exception("Gửi yêu cầu của trẻ ở luồng nền thất bại (sẽ thử lại ở heartbeat)")

            threading.Thread(target=_push, name="ogk-child-request", daemon=True).start()
        else:
            self.flush_offline_requests()
            self.flush_offline_events()
        return queued

    def flush_offline_requests(self) -> int:
        creds = self.cache.load_device_credentials()
        if not creds:
            return 0
        self.cache.skip_foreign_rows(creds["device_id"], creds["child_id"])
        with self._request_flush_lock:
            return self._flush_offline_requests_locked()

    def _flush_offline_requests_locked(self) -> int:
        unsynced = self.cache.get_unsynced_requests()
        synced_count = 0
        for req in unsynced:
            status_code, resp = self._request_json(
                "POST",
                "/api/v1/requests",
                payload={
                    "device_id": req["device_id"],
                    "child_id": req["child_id"],
                    "request_type": req["request_type"],
                    "subject": req["subject"],
                    "reason": req["reason"],
                    "created_ts": req.get("created_ts"),
                },
                headers=self.get_valid_auth_headers(),
            )
            if status_code in (200, 201):
                server_id = resp.get("id") if isinstance(resp, dict) else None
                self.cache.mark_request_synced(req["id"], int(server_id) if isinstance(server_id, int) else None)
                synced_count += 1
        return synced_count
