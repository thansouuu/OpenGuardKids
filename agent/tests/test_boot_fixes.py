"""Kiểm thử các lỗi lộ ra sau khi cài đặt / khởi động cùng Windows (docs/ux_bug_report.md #1, #3a, #5.1, #9)."""

import os
import sys
import tempfile
import time

from agent_core import dns_adapters, ipc_handlers
from dns_proxy.rules import PolicyRuleEngine
from process_monitor import tracker
from process_monitor.manager import ScreenTimeManager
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


# -- Đợt sửa thứ hai: cộng giờ trong khung khóa, lời nhắn của phụ huynh, cửa sổ trẻ chạy bằng Python --
def _curfew_manager():
    manager = ScreenTimeManager()
    manager.policy.curfew_enabled = False
    manager.policy.weekly_schedule = [[False] * 48 for _ in range(7)]  # khóa cả tuần
    return manager


def test_extra_time_during_locked_hours_opens_them_temporarily():
    manager = _curfew_manager()
    assert manager.is_curfew_active()
    manager.grant_extension(15)
    assert not manager.is_curfew_active()
    assert manager.get_minutes_until_curfew() == 15
    restored = _curfew_manager()
    restored.restore_state(manager.export_state())
    assert not restored.is_curfew_active()  # khởi động lại không làm mất giờ đã cộng
    manager._curfew_override_until = manager.get_trusted_timestamp() - 1
    assert manager.is_curfew_active()  # hết giờ cộng thì khóa lại


def test_extra_time_outside_locked_hours_does_not_skip_later_curfew():
    manager = ScreenTimeManager()
    manager.policy.curfew_enabled = False
    manager.policy.weekly_schedule = []
    manager.grant_extension(15)
    manager.policy.weekly_schedule = [[False] * 48 for _ in range(7)]
    assert manager.is_curfew_active()


def test_parent_changing_schedule_cancels_extra_time():
    manager = _curfew_manager()
    manager.grant_extension(15)
    manager.cancel_curfew_override()
    assert manager.is_curfew_active()


def test_parent_note_is_shown_with_block_reason():
    engine = PolicyRuleEngine()
    engine.custom_blacklist = ["betting-sim-01.example.com"]
    engine.block_reasons = {"domains": {"betting-sim-01.example.com": "Trang cờ bạc"}}
    assert "Trang cờ bạc" in engine.evaluate_domain("betting-sim-01.example.com")[2]

    classifier = AppClassifier()
    classifier.replace_policy_rules([{"process_name": "demo.exe", "action": "BLOCK", "reason": "Để sau giờ học"}])
    assert classifier.parent_reason("demo.exe") == "Để sau giờ học"


def test_only_the_real_child_window_counts_as_own():
    saved = tracker.psutil.Process

    class Fake:
        def __init__(self, exe, args, cwd):
            self._v = (exe, args, cwd)

        def exe(self):
            return self._v[0]

        def cmdline(self):
            return ["python"] + self._v[1]

        def cwd(self):
            return self._v[2]

    agent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    try:
        for exe, args, cwd, expected in (
            (python, tracker.CHILD_UI_ARGS, agent_dir, True),
            (python, ["game.py"], agent_dir, False),
            (python, tracker.CHILD_UI_ARGS, tempfile.gettempdir(), False),
            (os.path.join(tempfile.gettempdir(), "python.exe"), tracker.CHILD_UI_ARGS, agent_dir, False),
        ):
            tracker.psutil.Process = lambda pid, v=(exe, args, cwd): Fake(*v)
            assert tracker.is_own_window(999999) is expected, (exe, args, cwd)
    finally:
        tracker.psutil.Process = saved


def test_parent_note_edit_reaches_child_history():
    with tempfile.TemporaryDirectory() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "n.db"))
        local = cache.enqueue_unlock_request("TIME_EXTENSION", "15", "x", device_id="d", child_id=1)
        cache.mark_request_synced(local["local_id"], 7)
        cache.resolve_request("APPROVED", "lời cũ", server_id=7)
        cache.update_request_note(7, "lời mới")
        assert cache.list_requests()[0]["parent_note"] == "lời mới"
