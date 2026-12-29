"""
Module: agent/tests/test_requirement_gaps.py
Test cho các phần bổ sung theo yêu cầu đề bài:
  NT1  giao diện của trẻ được dịch vụ tự mở bằng token của trẻ
  NT5  trẻ xem thống kê "hôm nay" (từ 0 giờ) và 7 ngày
  F5   cảnh báo khi tài khoản đang dùng thuộc nhóm Administrators
  F2   bảng phân loại nộp kèm có tối thiểu 200 mục

AN TOÀN: không cài dịch vụ, không đổi DNS, không khóa máy.
Chạy:  python tests/test_requirement_gaps.py
"""

import datetime
import os
import sys
import tempfile
import uuid

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, os.path.join(os.path.dirname(AGENT_DIR), "tools"))

import service as svc
from features import BypassDetector
from local_cache.cache_manager import LocalAgentCache
from tray_ui.child_view import build_view_state
from tray_ui.Desktop_ui.main_desktop_view import build_pywebview_html


def test_child_ui_command_runs_ui_module_without_console():
    cmd = svc.build_child_ui_command()
    assert "pythonw.exe" in cmd.lower()
    assert cmd.endswith("-m tray_ui.Desktop_ui.desktop_ui"), cmd


def test_child_ui_launcher_never_uses_system_token():
    assert issubclass(svc.Win32UserSessionApi, svc.Win32SessionApi)
    assert svc.Win32UserSessionApi.launch_in_session is not svc.Win32SessionApi.launch_in_session
    names = svc.Win32UserSessionApi.launch_in_session.__code__.co_names
    assert "WTSQueryUserToken" in names
    assert "OpenProcessToken" not in names, "Giao diện của trẻ không được dùng token của chính dịch vụ (SYSTEM)"


def test_child_ui_launcher_relaunches_and_logs_repeated_error_once():
    class Api:
        def __init__(self):
            self.logged_in, self.alive, self.launched = False, False, 0

        def active_session_id(self):
            return 1

        def launch_in_session(self, session_id, command_line, cwd):
            if not self.logged_in:
                raise OSError("chưa ai đăng nhập")
            self.launched += 1
            self.alive = True
            return object(), 100 + self.launched

        def is_alive(self, handle):
            return self.alive

        def terminate(self, handle):
            self.alive = False

    api = Api()
    launcher = svc.SessionProcessLauncher("ui", AGENT_DIR, api=api, label="giao diện của trẻ")
    import logging

    records = []
    handler = logging.Handler()
    handler.emit = records.append
    logging.getLogger("ogk.agent").addHandler(handler)
    try:
        assert [launcher.ensure_running() for _ in range(3)] == ["error"] * 3
    finally:
        logging.getLogger("ogk.agent").removeHandler(handler)
    assert len(records) == 1, "Lỗi lặp lại chỉ ghi một lần"

    api.logged_in = True
    assert launcher.ensure_running() == "started"
    assert launcher.ensure_running() == "running"
    api.alive = False  # trẻ tắt giao diện
    assert launcher.ensure_running() == "started" and api.launched == 2


def _event(cache, ts, kind, subject, duration=0):
    with cache._connect() as conn:
        conn.execute(
            "INSERT INTO offline_events (idempotency_key, ts, device_id, child_id, type, subject, duration_sec, policy_id) "
            "VALUES (?, ?, 'd', 1, ?, ?, ?, 'p');",
            (str(uuid.uuid4()), int(ts), kind, subject, duration),
        )
        conn.commit()


def test_child_report_today_starts_at_midnight_and_week_has_seven_days():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "c.db"))
        noon = datetime.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        midnight = noon.replace(hour=0)
        _event(cache, midnight.timestamp() + 60, "app_stop", "code.exe", 600)
        _event(cache, midnight.timestamp() - 60, "app_stop", "game.exe", 1200)          # 23:59 hôm qua (< 24 giờ trước)
        _event(cache, (midnight - datetime.timedelta(days=6)).timestamp() + 60, "app_stop", "old.exe", 300)
        _event(cache, (midnight - datetime.timedelta(days=7)).timestamp() + 60, "app_stop", "toolong.exe", 900)
        _event(cache, midnight.timestamp() + 120, "domain_query", "wikipedia.org")
        _event(cache, midnight.timestamp() + 180, "blocked_domain", "example.com")
        _event(cache, midnight.timestamp() + 200, "blocked_app", "game.exe")

        summary = cache.get_local_child_summary(now_ts=int(noon.timestamp()))
        day, week = summary["report"]["day"], summary["report"]["week"]
        assert [a["subject"] for a in day["top_apps"]] == ["code.exe"]
        assert day["total_duration_sec"] == 600
        assert (day["blocked_apps_count"], day["blocked_domains_count"]) == (1, 1)
        assert {a["subject"] for a in week["top_apps"]} == {"code.exe", "game.exe", "old.exe"}
        assert week["total_duration_sec"] == 2100
        series = summary["report"]["daily_series"]
        assert len(series) == 7 and series[-1]["date"] == midnight.date().isoformat()
        assert [point["minutes"] for point in series] == [5.0, 0.0, 0.0, 0.0, 0.0, 20.0, 10.0]
        assert summary["top_apps"] == day["top_apps"]

        view = build_view_state({"is_paired": True}, my_day=summary, blocked=[], audit=[], device_name="PC",
                                local_requests=[], notice=None)
        assert view["report"] == summary["report"]


def test_child_report_ui_is_wired_and_escaped():
    page = build_pywebview_html({"child": {"name": "A", "device": {"name": "PC"}, "screenTime": {}},
                                 "agent": {"device": None, "notice": None}, "policies": {}, "report": None})
    for element_id in ("report-summary", "report-daily", "report-apps", "report-domains", "periodbtn-day", "periodbtn-week"):
        assert f'id="{element_id}"' in page, element_id
    assert "renderReport();" in page
    assert "${esc(label)}" in page and "${label}" not in page


def _quiet_detector(admin_check):
    return BypassDetector(runner=lambda cmd: (0, ""), proxy_reader=lambda: [], admin_check=admin_check)


def test_admin_account_is_reported_once_and_unknown_is_silent():
    detector = _quiet_detector(lambda: True)
    assert detector.poll(force=True) == ["admin"]
    assert detector.poll(force=True) == []
    assert _quiet_detector(lambda: False).scan() == {}

    def no_privilege():
        raise OSError("cần quyền SYSTEM")

    assert _quiet_detector(no_privilege).scan() == {}


def test_submitted_classification_table_has_at_least_200_unique_entries():
    from export_classification import build_rows

    rows = build_rows()
    assert len(rows) >= 200, len(rows)
    assert len({(kind, value) for _group, kind, value, _note in rows}) == len(rows)
    assert all(value == value.strip().lower() and not value.startswith("*") for _g, _k, value, _n in rows)


def test_message_cache_new_once_ack_survives_offline_and_wipe():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "c.db"))
        server = [{"id": 1, "sender_name": "Mẹ", "text": "Ăn cơm", "created_ts": 10},
                  {"id": 2, "sender_name": "Bố", "text": "Tắt máy", "created_ts": 20}]
        assert [m["id"] for m in cache.replace_unread_messages(server)] == [1, 2]
        assert cache.replace_unread_messages(server) == [], "Tin đã biết không được báo lại"
        assert cache.mark_message_read(1, "ON_IT") and not cache.mark_message_read(1, "READ")
        # server chưa nhận được câu trả lời nên vẫn trả tin 1: không được hiện lại cho trẻ
        assert cache.replace_unread_messages(server) == []
        assert [m["id"] for m in cache.list_unread_messages()] == [2]
        assert cache.get_pending_message_acks() == [{"id": 1, "reply": "ON_IT"}]
        # tin 2 đã được đọc ở máy khác: bỏ; câu trả lời đang chờ của tin 1 vẫn giữ
        cache.replace_unread_messages([])
        assert cache.list_unread_messages() == [] and len(cache.get_pending_message_acks()) == 1
        cache.replace_unread_messages(server)
        cache.wipe_all_activity_data()
        assert cache.list_unread_messages() == [] and cache.get_pending_message_acks() == []


def test_message_reaches_child_ui_through_real_ipc_and_ack_is_validated():
    from test_agent_fixes import wait_until
    from test_tester_fixes import _agent
    from tray_ui import LocalIPCClient

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = _agent(tmp)
        try:
            sc = agent.sync_client
            server = {"items": [{"id": 7, "sender_name": "Mẹ", "text": "<b>Ăn cơm</b>", "created_ts": 10}]}
            sent = []

            def fake_request(method, path, payload=None, headers=None, **kwargs):
                if path == "/api/v1/device/messages":
                    return 200, server
                if path.endswith("/ack"):
                    sent.append((path, payload))
                    server["items"] = []
                    return 200, {}
                return 404, {}

            sc._request_json = fake_request
            sc.get_valid_auth_headers = lambda: {}
            agent.cache.load_device_credentials = lambda: {"device_id": "d", "child_id": 1}
            sc.handle_remote_command({"type": "SYNC_MESSAGES", "payload": {}})
            port = agent.ipc_server.start() if not agent.ipc_server.is_running else agent.ipc_server.port
            client = LocalIPCClient(port=port, ipc_token=agent.ipc_server.ipc_token)
            assert [m["id"] for m in client.get_messages()] == [7]
            notes = [n for n in agent.tray_ui.get_notifications_since(0) if n.get("category") == "PARENT_MESSAGE_NT"]
            assert len(notes) == 1

            assert client.ack_message(7, "tự gõ")[0] == 400
            assert client.ack_message("abc", "READ")[0] == 400
            assert LocalIPCClient(port=port, ipc_token="sai").ack_message(7, "READ")[0] == 401
            assert client.ack_message(7, "READ")[0] == 200
            assert client.ack_message(7, "READ")[0] == 400
            assert client.get_messages() == []
            assert wait_until(lambda: sent == [("/api/v1/device/messages/7/ack", {"reply": "READ"})], 3.0), sent
        finally:
            agent.stop()


def test_unread_message_fronts_immediately_and_resurfaces_every_minute():
    from tray_ui.child_view import NotificationWatcher
    from tray_ui.Desktop_ui.window_manager import MESSAGE_REMIND_SECONDS, should_resurface_message

    class Client:
        def __init__(self):
            self.items = [{"ts": 1, "title": "khởi động", "message": "", "category": "STARTUP_NT1"}]

        def get_notifications(self, since):
            return list(self.items)

    client, watcher = Client(), NotificationWatcher(front_cooldown_sec=20)
    watcher.poll(client, now=100)
    client.items = [{"ts": 2, "title": "chặn", "message": "a", "category": "EXPLAINABLE_BLOCK_NT4"}]
    assert watcher.poll(client, now=101)[0]["front"]
    client.items = [{"ts": 3, "title": "nhắn", "message": "b", "category": "PARENT_MESSAGE_NT"}]
    assert watcher.poll(client, now=102)[0]["front"], "Lời nhắn khẩn không chịu giãn cách 20 giây"
    assert not should_resurface_message(0, 1000, 0)
    assert not should_resurface_message(1, 100 + MESSAGE_REMIND_SECONDS - 1, 100)
    assert should_resurface_message(1, 100 + MESSAGE_REMIND_SECONDS, 100)


def test_message_modal_has_only_reply_buttons():
    page = build_pywebview_html({"child": {"name": "A", "device": {"name": "PC"}, "screenTime": {}},
                                 "agent": {"device": None, "notice": None}, "policies": {}})
    modal = page[page.index('id="modal-message"'):page.index("<!-- MODAL XIN THÊM GIỜ -->")]
    assert modal.count("<button") == 3 and "closeModals" not in modal
    assert "getElementById('msg-text').textContent" in page, "Nội dung lời nhắn phải gán bằng textContent"
    view = build_view_state({"is_paired": True}, my_day={}, blocked=[], audit=[], device_name="PC",
                            local_requests=[], notice=None,
                            messages=[{"id": 1, "sender": "Mẹ", "text": "hi", "created_ts": 10}])
    assert view["messages"][0]["text"] == "hi"


def test_parent_category_applies_by_name_without_hash_and_is_removed_with_policy():
    from process_monitor.classifier import AppClassifier
    from process_monitor.models import AppCategory

    c = AppClassifier(custom_rules={"manual.exe": AppCategory.SOCIAL})

    def rule(name, action, category):
        return {"process_name": name, "action": action, "category": category, "sha256": ""}

    c.replace_policy_rules([rule("chrome.exe", "ALLOW", "STUDY"), rule("MyGame.exe", "ALLOW", "GAMES"),
                            rule("notepad.exe", "TIME_LIMIT", "STUDY"), rule("manual.exe", "ALLOW", "STUDY"),
                            rule("explorer.exe", "BLOCK", "GAMES")])
    assert c.classify("chrome.exe") == AppCategory.STUDY
    assert c.classify("mygame.exe") == AppCategory.GAMES
    assert c.classify("notepad.exe") == AppCategory.ENTERTAINMENT, "TIME_LIMIT phải bị trừ giờ"
    assert c.classify("manual.exe") == AppCategory.STUDY
    assert c.classify("explorer.exe") == AppCategory.SYSTEM, "Tiến trình hệ thống không bị đổi nhóm (NT6)"

    c.replace_policy_rules([rule("chrome.exe", "ALLOW", "SOCIAL")])
    assert c.classify("chrome.exe") == AppCategory.SOCIAL
    assert c.classify("mygame.exe") == AppCategory.UNCLASSIFIED, "Xóa quy tắc thì trở về nhóm cũ"
    assert c.classify("notepad.exe") == AppCategory.STUDY
    assert c.classify("manual.exe") == AppCategory.SOCIAL, "Quy tắc đặt ngoài chính sách phải được khôi phục"


def test_group_budget_counts_app_that_parent_grouped_by_name():
    from process_monitor.classifier import AppClassifier
    from process_monitor.manager import ScreenTimeManager
    from process_monitor.models import ScreenTimePolicy
    from test_agent_fixes import FakeTracker, make_window

    classifier = AppClassifier()
    classifier.replace_policy_rules([{"process_name": "mygame.exe", "action": "ALLOW", "category": "GAMES"}])

    class Tracker(FakeTracker):
        def get_foreground_window_info(self):
            window = make_window("mygame.exe", classifier.classify("mygame.exe"))
            return window

    manager = ScreenTimeManager(
        policy=ScreenTimePolicy(daily_entertainment_limit_minutes=60, curfew_enabled=False, app_budgets={"GAMES": 45}),
        tracker=Tracker(),
    )
    manager.tick(30.0)
    assert manager.group_seconds_used.get("GAMES") == 30.0, manager.group_seconds_used


def _clock_manager(actions=None):
    from process_monitor.manager import ScreenTimeManager
    from process_monitor.models import ScreenTimePolicy
    from test_agent_fixes import FakeTracker

    return ScreenTimeManager(
        policy=ScreenTimePolicy(daily_entertainment_limit_minutes=60, curfew_enabled=False),
        tracker=FakeTracker(),
        on_action=(lambda act, app, reason: actions.append(act)) if actions is not None else None,
    )


def _noon_today():
    return datetime.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()


def test_forward_clock_then_restart_is_undone_by_server_time():
    import time as _time
    from unittest import mock

    real_now = _noon_today()
    with mock.patch("time.time", return_value=real_now):
        first = _clock_manager()
        first.entertainment_seconds_used = 3000.0
        first.extra_minutes_granted = 10
        first.group_seconds_used = {"GAMES": 900.0}
        saved = first.export_state()

    tomorrow = real_now + 24 * 3600  # trẻ chỉnh tới một ngày rồi khởi động lại
    actions = []
    with mock.patch("time.time", return_value=tomorrow):
        second = _clock_manager(actions)
        assert second.restore_state(saved) is False and second.entertainment_seconds_used == 0
        second.entertainment_seconds_used = 120.0  # dùng thêm trong "ngày giả"
        saved_again = second.export_state()
        # khởi động lại lần nữa khi CHƯA liên lạc được máy chủ: bộ đếm cũ không được mất
        third = _clock_manager(actions)
        assert third.restore_state(saved_again) is True
        assert third.sync_trusted_time(int(real_now) + 300) is True

    assert third.entertainment_seconds_used == 3120.0, third.entertainment_seconds_used
    assert third.extra_minutes_granted == 10 and third.group_seconds_used == {"GAMES": 900.0}
    assert abs(third.get_trusted_timestamp() - (real_now + 300)) < 5
    assert third._current_date == datetime.date.fromtimestamp(real_now).isoformat()
    assert "CLOCK_TAMPERED" in actions
    assert any(e.subject == "clock_tamper_detected" for e in third.telemetry_events)
    assert third.sync_trusted_time(int(third.get_trusted_timestamp())) is False
    assert third.entertainment_seconds_used == 3120.0, "Không được cộng hai lần"
    assert _time.time() > 0


def test_real_new_day_is_confirmed_by_server_and_bad_values_are_ignored():
    from unittest import mock

    real_now = _noon_today()
    with mock.patch("time.time", return_value=real_now - 24 * 3600):
        first = _clock_manager()
        first.entertainment_seconds_used = 3000.0
        saved = first.export_state()
    with mock.patch("time.time", return_value=real_now):
        manager = _clock_manager()
        manager.restore_state(saved)
        for bad in (None, 0, -5, "123", True):
            assert manager.sync_trusted_time(bad) is False
        assert manager.sync_trusted_time(int(real_now)) is False
    assert manager.entertainment_seconds_used == 0 and manager.clock_tampering_detected is False
    assert manager.export_state()["unverified_days"] == {}


def test_one_clock_change_is_reported_once_not_every_tick():
    import time as _time

    actions = []
    manager = _clock_manager(actions)
    manager._anchor_wall_time = _time.time() - 3 * 3600

    def count():
        return sum(1 for e in manager.telemetry_events if e.subject == "clock_tamper_detected")

    for _ in range(30):
        assert manager.check_clock_tampering() is True
    assert count() == 1 and actions.count("CLOCK_TAMPERED") == 1
    manager._anchor_wall_time -= 3600  # chỉnh thêm lần nữa
    manager.check_clock_tampering()
    assert count() == 2
    manager._anchor_wall_time = _time.time()
    assert manager.check_clock_tampering() is False
    manager._anchor_wall_time = _time.time() - 3 * 3600  # chỉnh lại sau khi đã trả đúng giờ
    manager.check_clock_tampering()
    assert count() == 3


def test_heartbeat_passes_server_time_to_clock():
    from test_tester_fixes import _agent

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = _agent(tmp)
        try:
            sc = agent.sync_client
            seen = []
            agent.screen_time_manager.sync_trusted_time = lambda ts: seen.append(ts)
            agent.cache.load_device_credentials = lambda: {"device_id": "d", "child_id": 1}
            sc.get_valid_auth_headers = lambda: {}
            sc._request_json = lambda method, path, payload=None, headers=None, **kw: (
                (200, {"server_time": 1795900000, "pending_commands": []}) if path.endswith("/heartbeat") else (404, {}))
            sc.send_heartbeat()
            assert seen == [1795900000], seen
        finally:
            agent.stop()


class _ExitApi:
    """API phiên giả có mã thoát."""

    def __init__(self):
        self.alive, self.launched, self.code, self.session = False, 0, 0, 1

    def active_session_id(self):
        return self.session

    def launch_in_session(self, *args):
        self.launched += 1
        self.alive = True
        return object(), self.launched

    def is_alive(self, handle):
        return self.alive

    def exit_code(self, handle):
        return self.code

    def terminate(self, handle):
        self.alive = False

    def die(self, code):
        self.alive, self.code = False, code


def _tray_launcher(api, present, now, log):
    return svc.SessionProcessLauncher(
        "agent", AGENT_DIR, api=api, user_present=lambda: present[0], clock=lambda: now[0],
        on_tray_failure=lambda: log.append("ui"), on_up=lambda: log.append("up"), on_down=lambda: log.append("down"),
    )


def test_f5_agent_stays_stopped_after_repeated_tray_failures_then_retries():
    from agent_core.settings import EXIT_TRAY_UNAVAILABLE as TRAY

    api, present, now, log = _ExitApi(), [True], [1000.0], []
    launcher = _tray_launcher(api, present, now, log)
    assert launcher.ensure_running() == "started"
    for attempt in (1, 2):
        now[0] += 180
        api.die(TRAY)
        assert launcher.ensure_running() == "started", attempt
    now[0] += 180
    api.die(TRAY)
    assert launcher.ensure_running() == "suspended"
    assert log.count("ui") == 3, "Mỗi lần thất bại đều mở lại giao diện của trẻ"
    assert log[-1] == "down", "Phải trả DNS khi agent dừng"
    for _ in range(20):
        now[0] += 5
        assert launcher.ensure_running() == "suspended"
    assert api.launched == 3
    now[0] += 1800  # hết thời gian chờ: thử lại, không tắt bộ lọc vĩnh viễn
    assert launcher.ensure_running() == "started" and api.launched == 4 and log[-1] == "up"


def test_f5_lock_screen_crashes_and_healthy_runs_do_not_suspend_the_agent():
    from agent_core.settings import EXIT_TRAY_UNAVAILABLE as TRAY

    api, present, now, log = _ExitApi(), [False], [0.0], []
    launcher = _tray_launcher(api, present, now, log)
    launcher.ensure_running()
    for _ in range(10):  # màn hình đăng nhập: chưa thể có biểu tượng
        now[0] += 180
        api.die(TRAY)
        assert launcher.ensure_running() == "started"
    present[0] = True  # trẻ đăng nhập vào CÙNG phiên
    for _ in range(10):
        api.die(1)  # sự cố khác: luôn chạy lại như trước
        assert launcher.ensure_running() == "started"
    for _ in range(10):  # mỗi lần đều đã chạy ổn định hơn 10 phút trước khi mất biểu tượng
        now[0] += 700
        api.die(TRAY)
        assert launcher.ensure_running() == "started"


def test_f5_login_or_session_change_clears_suspension():
    from agent_core.settings import EXIT_TRAY_UNAVAILABLE as TRAY

    api, present, now, log = _ExitApi(), [True], [0.0], []
    launcher = _tray_launcher(api, present, now, log)
    launcher.ensure_running()
    for _ in range(3):
        now[0] += 180
        api.die(TRAY)
        launcher.ensure_running()
    assert launcher.ensure_running() == "suspended"
    present[0] = False  # đăng xuất
    launcher.ensure_running()
    present[0] = True   # đăng nhập lại: bộ lọc chạy ngay
    assert launcher.ensure_running() in ("started", "running")


def test_f5_self_stop_sets_exit_reason():
    from test_tester_fixes import _agent

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = _agent(tmp)
        try:
            assert agent.exit_reason is None
            agent.sync_client.flush_offline_events = lambda *a, **k: 0
            agent._self_stop()
            assert agent.exit_reason == "tray_unavailable" and agent.is_running is False
        finally:
            agent.stop()


def test_f3_heartbeat_deletes_local_data_older_than_wipe_before_uploading():
    from test_tester_fixes import _agent

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = _agent(tmp)
        try:
            cache, sc = agent.cache, agent.sync_client
            _event(cache, 1000, "app_stop", "old.exe", 5)
            _event(cache, 3000, "app_stop", "new.exe", 5)
            cache.replace_unread_messages([{"id": 1, "text": "cũ", "created_ts": 1000}])
            uploaded = []

            def fake(method, path, payload=None, headers=None, **kwargs):
                if path.endswith("/heartbeat"):
                    return 200, {"server_time": 0, "data_wiped_ts": 2000, "pending_commands": []}
                if path.endswith("/events/batch"):
                    uploaded.extend(e["subject"] for e in payload)
                    return 201, {}
                return 404, {}

            cache.load_device_credentials = lambda: {"device_id": "d", "child_id": 1}
            sc.get_valid_auth_headers = lambda: {}
            sc._request_json = fake
            sc.send_heartbeat()
            assert "new.exe" in uploaded and "old.exe" not in uploaded, uploaded
            assert cache.list_unread_messages() == []
        finally:
            agent.stop()


# ------------------------------------------------------------------------------
# G1 #6: đổi múi giờ Windows không thoát được giới nghiêm / lịch tuần / hạn mức
# ------------------------------------------------------------------------------
# 23:30 thứ Ba 01/12/2026 ở Việt Nam (UTC+7) = 16:30 UTC
_TZ_FIXED_TS = datetime.datetime(2026, 12, 1, 16, 30, tzinfo=datetime.timezone.utc).timestamp()


def _curfew_manager(actions=None):
    import time as _time
    from process_monitor.manager import ScreenTimeManager
    from process_monitor.models import ScreenTimePolicy

    m = ScreenTimeManager(
        policy=ScreenTimePolicy(curfew_enabled=True, curfew_start_hour=22, curfew_start_minute=0,
                                weekday_limit_minutes=60, weekend_limit_minutes=60),
        on_action=(lambda a, p, r: actions.append((a, p))) if actions is not None else None,
    )
    m._anchor_wall_time, m._anchor_mono_time = _TZ_FIXED_TS, _time.monotonic()
    return m


def test_g1_6_changed_windows_time_zone_does_not_move_curfew_day_or_quota():
    from unittest import mock
    from process_monitor import localclock

    try:
        localclock.set_pinned_offset_minutes(7 * 60)
        for system_offset in (7 * 60, -10 * 60, 14 * 60):  # gốc, Hawaii, Kiribati (đã sang ngày mai)
            with mock.patch.object(localclock, "system_offset_minutes", return_value=system_offset):
                m = _curfew_manager()
                m._current_date = "2026-12-01"
                m.entertainment_seconds_used = 3600.0  # đã dùng hết 60 phút hôm nay
                m._check_and_reset_if_new_day()
                assert m.get_trusted_now().replace(microsecond=0) == datetime.datetime(2026, 12, 1, 23, 30), (system_offset, m.get_trusted_now())
                assert m.is_curfew_active() is True, system_offset
                assert m._get_today_str() == "2026-12-01", system_offset
                assert m.get_remaining_entertainment_seconds() == 0, "Không được reset hạn mức khi đổi múi giờ"
    finally:
        localclock.set_pinned_offset_minutes(None)


def test_g1_6_time_zone_change_is_reported_once_per_new_zone():
    from unittest import mock
    from process_monitor import localclock

    actions = []
    try:
        localclock.set_pinned_offset_minutes(7 * 60)
        m = _curfew_manager(actions)
        with mock.patch.object(localclock, "system_offset_minutes", return_value=7 * 60):
            assert m.check_timezone_change() is False
        with mock.patch.object(localclock, "system_offset_minutes", return_value=14 * 60):
            assert m.check_timezone_change() is True
            assert m.check_timezone_change() is False, "Cùng một múi giờ lạ chỉ báo một lần"
        with mock.patch.object(localclock, "system_offset_minutes", return_value=-10 * 60):
            assert m.check_timezone_change() is True, "Đổi sang múi giờ lạ khác thì báo tiếp"
        with mock.patch.object(localclock, "system_offset_minutes", return_value=7 * 60):
            assert m.check_timezone_change() is False  # trả lại múi giờ cũ
        with mock.patch.object(localclock, "system_offset_minutes", return_value=14 * 60):
            assert m.check_timezone_change() is True, "Đổi lại lần nữa thì báo lại"
        subjects = [e.subject for e in m.telemetry_events]
        assert subjects.count("timezone_change_detected") == 3
        assert actions == [("CLOCK_TAMPERED", "system_timezone")] * 3
        assert "UTC+14" in m.clock_tampering_events[0]["reason"] and "UTC+7" in m.clock_tampering_events[0]["reason"]
        # Chưa ghim (không có agent) thì không báo gì
        localclock.set_pinned_offset_minutes(None)
        with mock.patch.object(localclock, "system_offset_minutes", return_value=99):
            assert m.check_timezone_change() is False
    finally:
        localclock.set_pinned_offset_minutes(None)


def test_g1_6_agent_pins_zone_on_first_run_keeps_it_and_repins_on_pairing():
    from unittest import mock
    from process_monitor import localclock
    from agent_core.orchestrator import PINNED_TZ_KV_KEY

    try:
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "a.db")
            with mock.patch.object(localclock, "system_offset_minutes", return_value=7 * 60):
                first = svc.OGKAgentOrchestrator(db_path=db)
                assert first.cache.kv_get(PINNED_TZ_KV_KEY) == 420 and localclock.get_pinned_offset_minutes() == 420
                first.event_writer.stop(flush=True)
            # Trẻ đổi múi giờ rồi khởi động lại: agent vẫn dùng múi giờ đã ghim
            with mock.patch.object(localclock, "system_offset_minutes", return_value=14 * 60):
                second = svc.OGKAgentOrchestrator(db_path=db)
                assert localclock.get_pinned_offset_minutes() == 420
                assert second.cache.kv_get(PINNED_TZ_KV_KEY) == 420
                assert second.screen_time_manager.check_timezone_change() is True
                # Phụ huynh ghép đôi lại (ví dụ gia đình chuyển múi giờ): ghim múi giờ mới, hết cảnh báo
                second._on_new_pairing("dev_x", 1)
                assert localclock.get_pinned_offset_minutes() == 840 and second.cache.kv_get(PINNED_TZ_KV_KEY) == 840
                assert second.screen_time_manager.check_timezone_change() is False
                second.event_writer.stop(flush=True)
    finally:
        localclock.set_pinned_offset_minutes(None)


def test_g1_6_real_windows_time_zone_via_tz_env_is_ignored():
    """Đổi múi giờ THẬT của tiến trình (biến TZ, Windows CRT đọc được) thay vì giả lập hàm."""
    import json
    import subprocess

    code = (
        "import sys, json, time, datetime; sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + '/tests');"
        "import test_requirement_gaps as t; from process_monitor import localclock;"
        "sys_off = localclock.system_offset_minutes(t._TZ_FIXED_TS);"
        "localclock.set_pinned_offset_minutes(420); m = t._curfew_manager();"
        "print(json.dumps({'sys': sys_off, 'now': m.get_trusted_now().replace(microsecond=0).isoformat(), 'curfew': m.is_curfew_active()}))"
    )
    for tz, expected_sys in (("ICT-7", 420), ("HST10", -600), ("KIR-14", 840)):
        env = dict(os.environ, TZ=tz, PYTHONUTF8="1")
        out = subprocess.run([sys.executable, "-c", code, AGENT_DIR], capture_output=True, text=True, env=env,
                             timeout=60)
        assert out.returncode == 0, out.stderr[-800:]
        res = json.loads(out.stdout.strip().splitlines()[-1])
        assert res["sys"] == expected_sys, (tz, res)  # múi giờ của tiến trình đã thật sự đổi
        assert res["now"] == "2026-12-01T23:30:00" and res["curfew"] is True, (tz, res)


def run_all():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"   OK  {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            import traceback

            print(f"   LỖI {name}: {exc!r}")
            traceback.print_exc()
    print(("TẤT CẢ %d TEST ĐẠT" % len(tests)) if not failed else f"{failed}/{len(tests)} TEST LỖI")
    return failed


if __name__ == "__main__":
    sys.exit(1 if run_all() else 0)
