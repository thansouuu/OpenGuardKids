"""
Module: agent_core/status.py
Mục đích: Trạng thái trực tiếp của agent và báo cáo minh bạch cho trẻ (NT1/NT3).
"""

import time
from typing import Any, Dict

from process_monitor import localclock


class AgentStatusMixin:
    """Nhóm phương thức của OGKAgentOrchestrator (xem agent_core/orchestrator.py)."""

    # --------------------------------------------------------------------------
    # API DỮ LIỆU MINH BẠCH CHO TRAY UI (NT1, NT3, NT5)
    # --------------------------------------------------------------------------
    def get_live_agent_status(self) -> Dict[str, Any]:
        rem_sec = int(self.screen_time_manager.get_remaining_entertainment_seconds())
        return {
            "is_running": self.is_running,
            "is_tray_visible": self.tray_ui.is_icon_visible,
            "is_locked_by_parent": self.sync_client.is_locked_by_parent,
            "lock_reason": self.sync_client.lock_reason,
            "remaining_entertainment_seconds": rem_sec,
            "remaining_entertainment_minutes": rem_sec // 60,
            "study_used_seconds": int(self.screen_time_manager.study_seconds_used),
            "entertainment_used_seconds": int(self.screen_time_manager.entertainment_seconds_used),
            "total_active_seconds": int(self.screen_time_manager.total_active_seconds),
            "policy_id": self.dns_server.rule_engine.policy_id,
            "policy_version": self.dns_server.rule_engine.policy_version,
            # Chỉ khác 0 khi ân hạn THẬT SỰ đang chạy; khi chưa hết giờ, giao diện không được báo "sắp khóa"
            "grace_period_seconds": int(self.screen_time_manager.active_grace_remaining_seconds),
            "is_paired": bool(self.cache.load_device_credentials()),
            "websocket_connected": self.sync_client.websocket_connected,
            "enforcing": self.enforce,
            "offline_expired": self._offline_expiry_applied,
            "device_revoked": self.sync_client.revoked,
            "offline_limit_minutes": self._offline_limit_minutes_today(),
            "focus": self.focus.snapshot(),
            "next_reminder": self.reminders.next_reminder(),
            "block_doh_active": self._doh_active,
            "bypass_active": sorted(self.bypass_detector.active) if self.bypass_detector else [],
        }

    def _offline_limit_minutes_today(self) -> int:
        """NC-1: số phút giải trí Bố/Mẹ cho phép KHI MẤT KẾT NỐI quá hạn (hôm nay là ngày thường hay cuối tuần)."""
        try:
            wk, we = self.cache.offline_limits_from_policy(self.cache.load_cached_policy())
        except Exception:
            wk, we = self.cache.DEFAULT_OFFLINE_WEEKDAY_MINUTES, self.cache.DEFAULT_OFFLINE_WEEKEND_MINUTES
        return we if localclock.local_datetime().weekday() >= 5 else wk

    def get_child_transparency_report(self) -> Dict[str, Any]:
        """
        Trả về dữ liệu cho màn hình 'Hôm nay em đã dùng gì' và 'Nhật ký thay đổi luật của phụ huynh' (NT5 & F3).
        """
        self.event_writer.flush()
        summary = self.cache.get_local_child_summary()
        summary["status"] = self.get_live_agent_status()
        return summary
