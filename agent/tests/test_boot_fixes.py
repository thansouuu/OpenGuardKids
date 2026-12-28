"""Kiểm thử các lỗi lộ ra sau khi cài đặt / khởi động cùng Windows (docs/ux_bug_report.md #1, #3a, #5.1, #9)."""

import os
import tempfile
import time

from agent_core import dns_adapters, ipc_handlers
from dns_proxy import adapter_config
from local_cache.cache_manager import LocalAgentCache
from process_monitor.classifier import AppCategory, AppClassifier


def test_rows_recorded_before_pairing_do_not_block_upload_queue():
    with tempfile.TemporaryDirectory() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "a.db"))
        cache.enqueue_f3_event("app_start", "game.exe", device_id="dev_local", child_id=1, ts=1)
        cache.enqueue_f3_event("app_start", "game.exe", device_id="dev_real", child_id=2, ts=2)
        cache.enqueue_unlock_request("TIME_EXTENSION", "15", "x", device_id="dev_local", child_id=1)

        assert cache.skip_foreign_rows("dev_real", 2) == 2
        assert [e["device_id"] for e in cache.get_unsynced_events()] == ["dev_real"]
        assert cache.get_unsynced_requests() == []


def test_child_window_is_not_counted_only_from_protected_folder():
    classifier = AppClassifier()
    installed = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                             "OpenGuardKids", "ui", "OGK-GocCuaCon.exe")
    assert classifier.classify("OGK-GocCuaCon.exe", exe_path=installed) == AppCategory.SYSTEM
    fake = os.path.join(tempfile.gettempdir(), "OGK-GocCuaCon.exe")
    assert classifier.classify("OGK-GocCuaCon.exe", exe_path=fake) == AppCategory.UNCLASSIFIED


def test_adapter_that_comes_up_later_gets_filter_dns():
    saved = (adapter_config.get_active_adapters, adapter_config.set_dns_to_localhost)
    changed = []
    adapter_config.get_active_adapters = lambda: ["Ethernet", "Wi-Fi"]
    adapter_config.set_dns_to_localhost = lambda name: changed.append(name) or True
    try:
        assert dns_adapters.cover_new_adapters(["Ethernet"]) == ["Ethernet", "Wi-Fi"]
        assert changed == ["Wi-Fi"]
    finally:
        adapter_config.get_active_adapters, adapter_config.set_dns_to_localhost = saved


class _Watchdog(ipc_handlers.AgentIpcMixin):
    def __init__(self):
        self.require_tray_report_seconds = 180.0
        self._tray_reported_ts = None
        self._started_ts = time.time() - 1000
        self._watchdog_checked_ts = None
        self.stopped = 0

    def _self_stop(self):
        self.stopped += 1


def _run(agent, user_logged_in):
    saved = ipc_handlers.has_logged_in_user
    ipc_handlers.has_logged_in_user = lambda: user_logged_in
    try:
        agent._check_tray_watchdog()
        time.sleep(0.05)  # _self_stop chạy ở luồng riêng
    finally:
        ipc_handlers.has_logged_in_user = saved
    return agent.stopped


def test_watchdog_waits_at_login_screen():
    assert _run(_Watchdog(), user_logged_in=False) == 0


def test_watchdog_restarts_count_after_sleep():
    agent = _Watchdog()
    agent._watchdog_checked_ts = time.time() - 600
    assert _run(agent, user_logged_in=True) == 0


def test_watchdog_still_stops_when_tray_is_missing():
    assert _run(_Watchdog(), user_logged_in=True) == 1
