"""
Module: agent/test_advanced_features.py
Test TỰ ĐỘNG cho các tính năng nâng cao phía Agent (xem agent/readme.md mục 1):
  NC-1 mức an toàn khi mất kết nối do phụ huynh đặt (+ chữ ký HMAC với trường mới)
  NC-4 nhắc nhở "còn N phút cho việc X" (phụ huynh / trẻ) và nhắc nghỉ giải lao
  NC-5 tín hiệu cho thông báo của phụ huynh (agent_stopping)
  NC-6 chế độ tập trung (ứng dụng, DNS, quyền dừng, bền qua khởi động lại)
  NC-7 nhiệm vụ + thưởng giờ (đồng bộ, báo xong ngoại tuyến, duyệt)
  NC-10 chặn DoH ở tầng mạng (dùng bộ chạy lệnh giả, KHÔNG đụng tường lửa thật)
  2.2  thiết bị bị thu hồi; mục 1.1 nhận lại kết quả duyệt yêu cầu khi lỡ lệnh lúc ngoại tuyến

AN TOÀN: không khóa máy, không đổi DNS/tường lửa thật.
Chạy:  python test_advanced_features.py
"""

import os
import sys
import threading
import tempfile
import time
from typing import Any, Dict, List

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)

from dns_proxy.doh_firewall import RULE_PREFIX, DohFirewall
from dns_proxy.rules import PolicyRuleEngine
from features import BypassDetector, FocusSession, ReminderManager, dns_changed_away
from local_cache.cache_manager import LocalAgentCache
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import AppCategory, ScreenTimePolicy
from service import OGKAgentOrchestrator
from sync_client import AgentSyncClient
from sync_client.client import PolicyIntegrityError
from test_agent_fixes import FakeTracker, make_window, wait_until
from tray_ui import LocalIPCClient


def _tmpdir():
    return tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def _agent(tmp: str, name: str = "a.db", **kw) -> OGKAgentOrchestrator:
    agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, name), tracker=FakeTracker(), enable_websocket=False,
                                 lock_fn=lambda: True, **kw)
    agent.cache.save_device_credentials(device_id="dev_nc", child_id=9, device_name="pc", access_token="a",
                                        refresh_token="r", hmac_secret="secret")
    agent._apply_identity_from_cache()
    return agent


class Clock:
    def __init__(self, now: float = 1_000_000.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


# ------------------------------------------------------------------------------
# NC-1
# ------------------------------------------------------------------------------
BASE_POLICY: Dict[str, Any] = {
    "policy_id": "policy_v5", "child_id": 9, "version": 5, "weekday_limit_minutes": 60, "weekend_limit_minutes": 90,
    "curfew_enabled": False, "curfew_start": "22:00", "curfew_end": "06:00",
    "weekly_schedule": [[True] * 48 for _ in range(7)], "app_budgets": {}, "app_rules": [],
    "active_categories": {}, "safesearch_enabled": False, "custom_blacklist": [], "custom_whitelist": [],
    "permanent_whitelist_nt6": [],
}


def _signed(extra: Dict[str, Any], secret: str = "secret", version: int = 5) -> Dict[str, Any]:
    bundle = dict(BASE_POLICY, version=version, **extra)
    keys = list(AgentSyncClient.SIGNABLE_POLICY_KEYS) + [k for k in AgentSyncClient.OPTIONAL_SIGNABLE_POLICY_KEYS if k in extra]
    signable = {k: bundle[k] for k in keys}
    bundle["hmac_signature"] = PolicyRuleEngine.compute_policy_hmac(signable, secret)
    return bundle


def test_nc1_offline_limit_set_by_parent_and_hmac_covers_new_fields():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        sc = agent.sync_client
        # backend mới: trường mới được ký -> agent nhận
        good = _signed({"offline_weekday_limit_minutes": 10, "offline_weekend_limit_minutes": 20,
                        "break_reminder_minutes": 25, "break_length_minutes": 5})
        assert sc.verify_and_apply_policy_bundle(good, hmac_secret="secret") is True
        assert agent.screen_time_manager.policy.break_reminder_minutes == 25
        # sửa tay một trường mới -> chữ ký sai -> bị từ chối
        tampered = dict(good, offline_weekday_limit_minutes=1440)
        try:
            sc.verify_and_apply_policy_bundle(tampered, hmac_secret="secret")
            raise AssertionError("Sửa tay trường mới phải bị từ chối")
        except PolicyIntegrityError:
            pass
        # backend cũ (không có trường mới) vẫn xác thực được
        assert sc.verify_and_apply_policy_bundle(_signed({}, version=6), hmac_secret="secret") is True

        # Hết hạn offline: dùng mức PHỤ HUYNH đặt (10/20), không vượt hạn mức thường ngày (60/90)
        cache = agent.cache
        cache.expiry_mode = "SAFE_EDUCATIONAL"
        cache.save_cached_policy({k: good[k] for k in good if k != "hmac_signature"}, good["hmac_signature"])
        far = int(time.time()) + 9 * 86400
        pol = cache.load_cached_policy(now_ts=far)
        assert pol["is_offline_expired"] and pol["weekday_limit_minutes"] == 10 and pol["weekend_limit_minutes"] == 20
        assert pol["safesearch_enabled"] is True, "SAFE_EDUCATIONAL phải bật SafeSearch"
        # phụ huynh đặt cao hơn hạn mức thường -> bị chặn trần bởi hạn mức thường
        hi = dict(good, offline_weekday_limit_minutes=500)
        cache.save_cached_policy({k: hi[k] for k in hi if k != "hmac_signature"}, "x")
        assert cache.load_cached_policy(now_ts=far)["weekday_limit_minutes"] == 60
        # thiếu trường -> mặc định 30/45
        old = dict(BASE_POLICY)
        cache.save_cached_policy(old, "x")
        p2 = cache.load_cached_policy(now_ts=far)
        assert p2["weekday_limit_minutes"] == 30 and p2["weekend_limit_minutes"] == 45
        # chưa hết hạn -> không đụng chính sách
        assert cache.load_cached_policy()["weekday_limit_minutes"] == 60
        # trạng thái cho giao diện trẻ
        assert agent.get_live_agent_status()["offline_limit_minutes"] in (30, 45)


# ------------------------------------------------------------------------------
# NC-4
# ------------------------------------------------------------------------------
def test_nc4_child_reminder_thresholds_due_and_validation():
    with _tmpdir() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "r.db"))
        clock = Clock()
        sent: List[Dict[str, Any]] = []
        rm = ReminderManager(cache, notify=lambda **kw: sent.append(kw), clock=clock)

        item = rm.add_child_reminder("  Làm bài   Toán ", 12)
        assert item["title"] == "Làm bài Toán" and item["source"] == "CHILD" and item["local_only"] is True
        assert item["remaining_seconds"] == 720
        assert rm.check() == [] and not sent, "Chưa tới mốc nào thì không nhắc"
        clock.now += 2 * 60 + 1          # còn ~10 phút
        assert [f["minutes"] for f in rm.check()] == [10]
        assert rm.check() == [], "Mỗi mốc chỉ nhắc một lần"
        clock.now += 5 * 60              # còn ~5 phút
        assert [f["minutes"] for f in rm.check()] == [5]
        clock.now += 4 * 60 + 30         # còn < 1 phút
        assert [f["minutes"] for f in rm.check()] == [1]
        clock.now += 60                  # quá hạn
        assert [f["kind"] for f in rm.check()] == ["DUE"]
        assert rm.check() == []
        assert len(sent) == 4 and all(s["category"] == "REMINDER_NT" for s in sent)
        assert rm.snapshot()[0]["status"] == "DUE"
        assert rm.finish(item["id"]) is True and rm.finish(item["id"]) is False
        assert rm.snapshot()[0]["status"] == "DONE"

        # nhắc nhở ngắn (5 phút): chỉ đặt mốc trước hạn hợp lệ (1 phút), không nhắc "còn 10 phút" vô nghĩa
        short = rm.add_child_reminder("Ăn cơm", 5)
        assert cache.get_reminder(short["id"])["thresholds"] == [1]
        # máy ngủ qua nhiều mốc: chỉ báo mốc nhỏ nhất đã đạt, không dồn thông báo
        sent.clear()
        long_ = rm.add_child_reminder("Đọc sách", 30)
        clock.now += 29 * 60 + 30
        fired = [f for f in rm.check() if f["id"] == long_["id"]]
        assert [f["minutes"] for f in fired] == [1] and len([s for s in sent if "Đọc sách" in s["title"]]) == 1

        for bad_title, bad_min in (("", 5), ("   ", 5), ("x", 0), ("x", -3), ("x", 2000), ("x", "abc")):
            try:
                rm.add_child_reminder(bad_title, bad_min)
                raise AssertionError(f"Phải từ chối {bad_title!r},{bad_min!r}")
            except ValueError:
                pass
        assert len(rm.add_child_reminder("a" * 200, 5)["title"]) == 60


def test_nc4_parent_reminders_sync_and_child_cannot_delete():
    with _tmpdir() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "p.db"))
        rm = ReminderManager(cache, clock=Clock())
        mine = rm.add_child_reminder("Của con", 20)
        due = int(time.time()) + 1800
        n = cache.sync_parent_reminders([
            {"id": 11, "title": "Làm bài Toán", "due_ts": due, "remind_before_minutes": [10, 5]},
            {"id": 12, "title": "Dọn phòng", "due_at": "2099-01-01T00:00:00Z"},
            {"id": "x", "title": "hỏng"}, {"id": 13, "title": "", "due_ts": due},
        ])
        assert n == 2
        rows = {r["remote_id"]: r for r in cache.list_reminders() if r["source"] == "PARENT"}
        assert set(rows) == {11, 12} and rows[11]["thresholds"] == [10, 5] and rows[12]["due_ts"] > 4_000_000_000
        # trẻ chỉ "đã xong", không xóa được; đồng bộ lại không kích hoạt lại mục đã xong
        assert rm.finish(rows[11]["id"]) is True
        cache.sync_parent_reminders([{"id": 11, "title": "Làm bài Toán", "due_ts": due}, {"id": 12, "title": "Dọn phòng", "due_ts": due}])
        statuses = {r["remote_id"]: r["status"] for r in cache.list_reminders(only_open=False) if r["source"] == "PARENT"}
        assert statuses[11] == "DONE"
        assert all(s["can_delete"] is False for s in rm.snapshot()), "Giao diện không cho xóa nhắc nhở"
        # phụ huynh xóa 12 trên server -> hủy; nhắc nhở tự đặt của trẻ không bị đụng tới
        cache.sync_parent_reminders([{"id": 11, "title": "Làm bài Toán", "due_ts": due}])
        remaining = {r["remote_id"] or r["id"]: r["source"] for r in cache.list_reminders(only_open=True)}
        assert 12 not in [r["remote_id"] for r in cache.list_reminders(only_open=True) if r["source"] == "PARENT"]
        assert cache.get_reminder(mine["id"])["status"] == "ACTIVE"
        # phụ huynh dời hạn một nhắc nhở đang chạy -> nhắc lại từ đầu (xóa các mốc đã báo)
        cache.sync_parent_reminders([{"id": 11, "title": "Làm bài Toán", "due_ts": due},
                                     {"id": 14, "title": "Đánh răng", "due_ts": due}])
        rid14 = [r["id"] for r in cache.list_reminders() if r["remote_id"] == 14][0]
        cache.update_reminder(rid14, fired=[10])
        cache.sync_parent_reminders([{"id": 11, "title": "Làm bài Toán", "due_ts": due},
                                     {"id": 14, "title": "Đánh răng", "due_ts": due + 600}])
        row14 = cache.get_reminder(rid14)
        assert row14["fired"] == [] and row14["status"] == "ACTIVE" and row14["due_ts"] == due + 600


def test_nc4_break_reminder_only_after_continuous_use_and_resets_after_rest():
    warns: List[tuple] = []
    tracker = FakeTracker(make_window("winword.exe", AppCategory.STUDY))
    mgr = ScreenTimeManager(
        policy=ScreenTimePolicy(curfew_enabled=False, break_reminder_minutes=2, break_length_minutes=1),
        tracker=tracker, on_warning=lambda m, r: warns.append((m, r)), enable_real_actions=False,
    )
    for _ in range(3):          # 90 giây < 2 phút
        mgr.tick(30)
    assert not [w for w in warns if w[1] == "BREAK_REMINDER"]
    mgr.tick(30)                # 120 giây
    mgr.tick(30)
    assert [w for w in warns if w[1] == "BREAK_REMINDER"] == [(2, "BREAK_REMINDER")], "Chỉ nhắc MỘT lần mỗi đợt"
    assert any(e.subject == "break_reminder" and e.type == "quota_warning" for e in mgr.telemetry_events)
    tracker.idle = True         # nghỉ đủ 1 phút -> bắt đầu đợt mới
    mgr.tick(30)
    mgr.tick(30)
    tracker.idle = False
    for _ in range(4):
        mgr.tick(30)
    assert len([w for w in warns if w[1] == "BREAK_REMINDER"]) == 2, "Sau khi nghỉ đủ lâu thì được nhắc lại"
    # tắt (0) thì không bao giờ nhắc
    warns.clear()
    off = ScreenTimeManager(policy=ScreenTimePolicy(curfew_enabled=False, break_reminder_minutes=0), tracker=tracker,
                            on_warning=lambda m, r: warns.append((m, r)))
    for _ in range(40):
        off.tick(30)
    assert not [w for w in warns if w[1] == "BREAK_REMINDER"]


# ------------------------------------------------------------------------------
# NC-6
# ------------------------------------------------------------------------------
def test_nc6_focus_permissions_expiry_and_persistence():
    with _tmpdir() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "f.db"))
        clock = Clock()
        f = FocusSession(cache, clock=clock)
        assert f.snapshot()["active"] is False
        snap = f.start(30, "PARENT", "Làm bài")
        assert snap["active"] and snap["started_by"] == "PARENT" and snap["remaining_seconds"] == 1800
        try:
            f.start(10, "CHILD")
            raise AssertionError("Trẻ không được ghi đè giờ tập trung của Bố/Mẹ")
        except PermissionError:
            pass
        try:
            f.stop("CHILD")
            raise AssertionError("Trẻ không được dừng giờ tập trung của Bố/Mẹ")
        except PermissionError:
            pass
        assert f.is_active()
        # khởi động lại agent giữa phiên -> phiên vẫn còn
        again = FocusSession(cache, clock=clock)
        assert again.is_active() and again.started_by == "PARENT" and again.ends_ts == f.ends_ts
        assert f.stop("PARENT") is True and not f.is_active()
        assert FocusSession(cache, clock=clock).is_active() is False, "Đã dừng thì không khôi phục"
        ended = f.poll_end()
        assert ended and ended["early"] is True and f.poll_end() is None

        # trẻ tự bắt đầu và tự dừng được
        f.start(5, "CHILD")
        assert f.stop("CHILD") is True
        # hết hạn tự kết thúc, poll_end báo đúng một lần
        f.start(1, "CHILD")
        clock.now += 61
        assert f.is_active() is False
        end = f.poll_end()
        assert end and end["early"] is False and f.poll_end() is None
        # giới hạn thời lượng
        for who, mins in (("CHILD", 121), ("PARENT", 241), ("CHILD", 0), ("CHILD", "x")):
            try:
                f.start(mins, who)
                raise AssertionError(f"Phải từ chối {who} {mins}")
            except ValueError:
                pass
        f.start(120, "CHILD")
        f.stop("CHILD")
        f.start(240, "PARENT")
        assert "Bố/Mẹ" in f.describe_reason() and f.owner_label() == "Phụ huynh"


def test_nc6_focus_blocks_distractions_but_not_study_and_dns_keeps_nt6():
    clock = Clock()
    focus = FocusSession(None, clock=clock)
    actions: List[tuple] = []
    tracker = FakeTracker(make_window("roblox.exe", AppCategory.GAMES))
    mgr = ScreenTimeManager(policy=ScreenTimePolicy(curfew_enabled=False, weekday_limit_minutes=600,
                                                    weekend_limit_minutes=600, daily_entertainment_limit_minutes=600),
                            tracker=tracker, on_action=lambda a, p, r: actions.append((a, p, r)))
    mgr.focus = focus
    mgr.tick(10)
    assert mgr.entertainment_seconds_used >= 10 and not actions, "Ngoài giờ tập trung: bình thường"

    focus.start(30, "PARENT")
    before = mgr.entertainment_seconds_used
    assert mgr.tick(10) is not None
    assert actions and actions[-1][0] == "BLOCKED_APP" and actions[-1][2] == "FOCUS_MODE"
    assert mgr.entertainment_seconds_used == before, "Ứng dụng bị chặn không được tính giờ"
    assert any(e.type == "blocked_app" for e in mgr.telemetry_events)

    for cat, name in ((AppCategory.STUDY, "winword.exe"), (AppCategory.UNCLASSIFIED, "chrome.exe"), (AppCategory.SYSTEM, "explorer.exe")):
        tracker.window = make_window(name, cat)
        actions.clear()
        mgr.tick(10)
        assert not actions, f"{cat} phải dùng được trong giờ tập trung"
    for cat in (AppCategory.SOCIAL, AppCategory.ENTERTAINMENT):
        tracker.window = make_window(f"{cat.value.lower()}_app.exe", cat)
        actions.clear()
        mgr.tick(10)
        assert actions and actions[-1][2] == "FOCUS_MODE", f"{cat} phải bị chặn"
    focus.stop("PARENT")
    tracker.window = make_window("roblox.exe", AppCategory.GAMES)
    actions.clear()
    mgr.tick(10)
    assert not actions, "Hết giờ tập trung thì dùng lại được"

    # DNS
    eng = PolicyRuleEngine()
    eng.focus = focus
    eng.active_categories["games"] = eng.active_categories["social"] = eng.active_categories["entertainment"] = False
    game_dom = eng.categories["games"]["domains"][0].lstrip("*.")
    social_dom = eng.categories["social"]["domains"][0].lstrip("*.")
    assert eng.evaluate_domain(game_dom)[0] == "ALLOW"
    focus.start(30, "CHILD")
    st, ip, reason = eng.evaluate_domain(game_dom)
    assert st == "BLOCKED" and ip == "127.0.0.1" and "tập trung" in reason and "con" in reason
    assert eng.evaluate_domain(social_dom)[0] == "BLOCKED"
    nt6 = eng.permanent_whitelist[0].lstrip("*.")
    assert eng.evaluate_domain(nt6)[0] == "WHITELIST", "Danh sách miễn trừ NT6 vẫn được ưu tiên"
    eng.custom_whitelist = [game_dom]
    assert eng.evaluate_domain(game_dom)[0] == "WHITELIST", "Phụ huynh cho phép riêng thì giờ tập trung cũng không chặn"
    eng.custom_whitelist = []
    assert eng.evaluate_domain("wikipedia.org")[0] == "ALLOW", "Tên miền học tập/trung lập không bị chặn"
    focus.stop("CHILD")
    assert eng.evaluate_domain(game_dom)[0] == "ALLOW"


def test_nc6_parent_focus_command_and_child_ipc_rules_end_to_end():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        sc = agent.sync_client
        sc.handle_remote_command({"command_id": "f1", "type": "FOCUS_START", "payload": {"minutes": 20, "reason": "Ôn bài"}})
        snap = agent.get_live_agent_status()["focus"]
        assert snap["active"] and snap["started_by"] == "PARENT" and 1190 <= snap["remaining_seconds"] <= 1200
        assert any(n["category"] == "FOCUS_NT" for n in agent.tray_ui.notifications_history)
        sc.handle_remote_command({"command_id": "f2", "type": "FOCUS_START", "payload": {"minutes": "abc"}})  # rác: bỏ qua
        assert agent.focus.snapshot()["remaining_seconds"] > 1000

        agent.ipc_server.port = 0
        port = agent.ipc_server.start()
        try:
            c = LocalIPCClient(port=port, ipc_token=agent.ipc_server.ipc_token)
            code, body = c.start_focus(10)
            assert code == 403 and "Bố/Mẹ" in body["error"], (code, body)
            code, body = c.stop_focus()
            assert code == 403, "Trẻ không dừng được giờ tập trung của Bố/Mẹ"
            sc.handle_remote_command({"command_id": "f3", "type": "FOCUS_STOP", "payload": {}})
            assert agent.get_live_agent_status()["focus"]["active"] is False
            code, body = c.start_focus(7)
            assert code == 201 and body["started_by"] == "CHILD"
            assert c.start_focus(500)[0] == 400
            code, body = c.stop_focus()
            assert code == 200 and body["ok"] is True
            agent.event_writer.flush()
            subjects = {e["subject"] for e in agent.cache.get_unsynced_events(100) if e["type"] == "quota_warning"}
            assert "focus_start" in subjects
        finally:
            agent.ipc_server.stop()


# ------------------------------------------------------------------------------
# NC-7
# ------------------------------------------------------------------------------
def _fake_server(agent: OGKAgentOrchestrator, state: Dict[str, Any]) -> List[tuple]:
    calls: List[tuple] = []

    def fake(method, path, payload=None, headers=None, **kw):
        calls.append((method, path, payload))
        if state.get("down"):
            return 0, {"error": "mất mạng"}
        if method == "GET" and path == "/api/v1/device/tasks":
            return 200, {"items": state["tasks"]}
        if method == "GET" and path == "/api/v1/device/reminders":
            return 200, {"items": state.get("reminders", [])}
        if method == "POST" and path.startswith("/api/v1/device/tasks/") and path.endswith("/claim"):
            tid = int(path.split("/")[-2])
            for task in state.get("tasks", []):
                if task["id"] == tid and task["status"] == "ASSIGNED":
                    task["status"] = "CLAIMED"
            return state.get("claim_status", 200), {"ok": True}
        return 404, {"detail": "not found"}

    agent.sync_client._request_json = fake
    agent.sync_client.get_valid_auth_headers = lambda: {}
    return calls


def test_nc7_tasks_sync_claim_offline_retry_and_approval():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        state: Dict[str, Any] = {"tasks": [
            {"id": 1, "title": "Dọn phòng", "reward_minutes": 15, "status": "ASSIGNED", "parent_note": ""},
            {"id": 2, "title": "Rửa bát", "reward_minutes": 10, "status": "ASSIGNED", "parent_note": ""},
        ]}
        calls = _fake_server(agent, state)
        assert agent.sync_client.fetch_and_cache_tasks() is True
        tasks = {t["id"]: t for t in agent.ipc_get_tasks()}
        assert set(tasks) == {1, 2} and tasks[1]["status"] == "ASSIGNED" and tasks[1]["reward_minutes"] == 15

        # báo xong khi MẤT MẠNG: ghi cục bộ, trạng thái CLAIMED, chưa gửi được
        state["down"] = True
        res = agent.ipc_claim_task(1, "Con dọn xong rồi ạ")
        assert res["ok"] and res["task"]["status"] == "CLAIMED"
        time.sleep(0.3)
        assert agent.cache.get_pending_task_claims()[0]["id"] == 1
        # server vẫn nói ASSIGNED (chưa nhận) -> giao diện KHÔNG quay lại "chưa xong"
        state["down"] = False
        agent.sync_client.fetch_and_cache_tasks()
        assert agent.cache.get_task(1)["status"] == "CLAIMED"
        # có mạng: heartbeat gửi lại đúng một lần, không trùng
        calls.clear()
        agent.sync_client.sync_extras()
        posts = [c for c in calls if c[0] == "POST"]
        assert len(posts) == 1 and posts[0][1] == "/api/v1/device/tasks/1/claim" and posts[0][2] == {"note": "Con dọn xong rồi ạ"}
        assert agent.cache.get_pending_task_claims() == []
        calls.clear()
        agent.sync_client.sync_extras()
        assert not [c for c in calls if c[0] == "POST"], "Không gửi lặp"

        # báo xong lần hai / nhiệm vụ không tồn tại
        for tid in (1, 99, "abc"):
            try:
                agent.ipc_claim_task(tid)
                raise AssertionError(f"Phải từ chối {tid!r}")
            except ValueError:
                pass

        # phụ huynh duyệt: ADD_TIME kèm task_id cộng giờ + cập nhật trạng thái, không cộng hai lần
        agent.sync_client.handle_remote_command({"command_id": "t1", "type": "ADD_TIME",
                                                 "payload": {"minutes": 15, "task_id": 1, "parent_note": "Giỏi lắm"}})
        agent.sync_client.handle_remote_command({"command_id": "t1", "type": "ADD_TIME",
                                                 "payload": {"minutes": 15, "task_id": 1, "parent_note": "Giỏi lắm"}})
        assert agent.screen_time_manager.extra_minutes_granted == 15
        t1 = agent.cache.get_task(1)
        assert t1["status"] == "APPROVED" and t1["parent_note"] == "Giỏi lắm"
        assert any("Nhiệm vụ của con đã được duyệt" in n["message"] for n in agent.tray_ui.notifications_history)

        # server báo bị từ chối kèm lời nhắn (qua đồng bộ)
        agent.ipc_claim_task(2)
        state["tasks"] = [dict(state["tasks"][0], status="APPROVED"),
                          dict(state["tasks"][1], status="REJECTED", parent_note="Chưa sạch, làm lại nhé")]
        agent.sync_client.sync_extras()
        t2 = agent.cache.get_task(2)
        assert t2["status"] == "REJECTED" and t2["parent_note"] == "Chưa sạch, làm lại nhé" and not t2["claim_pending"]

        # phụ huynh xóa nhiệm vụ trên server -> biến mất khỏi máy trẻ
        state["tasks"] = [state["tasks"][0]]
        agent.sync_client.fetch_and_cache_tasks()
        assert [t["id"] for t in agent.ipc_get_tasks()] == [1]
        # xóa dữ liệu của trẻ (F3) cũng xóa nhiệm vụ + nhắc nhở tự đặt
        agent.cache.add_reminder("CHILD", "x", int(time.time()) + 60, [1])
        agent.sync_client.handle_remote_command({"command_id": "w", "type": "WIPE_LOCAL_CACHE", "payload": {}})
        assert agent.ipc_get_tasks() == [] and agent.cache.list_reminders() == []


def test_sync_extras_is_quiet_on_old_server_and_fetches_reminders_and_ipc_endpoints():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        # backend cũ chưa có endpoint (404): không lỗi, không làm hỏng heartbeat
        agent.sync_client._request_json = lambda *a, **k: (404, {"detail": "Not Found"})
        agent.sync_client.get_valid_auth_headers = lambda: {}
        agent.sync_client.sync_extras()
        assert agent.cache.list_reminders() == [] and agent.ipc_get_tasks() == []

        due = int(time.time()) + 900
        state = {"tasks": [{"id": 5, "title": "Đọc sách", "reward_minutes": 5, "status": "ASSIGNED"}],
                 "reminders": [{"id": 3, "title": "Làm bài Toán", "due_ts": due, "remind_before_minutes": [10, 5, 1]}]}
        _fake_server(agent, state)
        agent.sync_client.handle_remote_command({"command_id": "r1", "type": "SYNC_REMINDERS", "payload": {}})
        agent.sync_client.handle_remote_command({"command_id": "r2", "type": "SYNC_TASKS", "payload": {}})
        assert agent.reminders.snapshot()[0]["title"] == "Làm bài Toán"
        assert agent.ipc_get_tasks()[0]["title"] == "Đọc sách"
        st = agent.get_live_agent_status()
        assert st["next_reminder"]["title"] == "Làm bài Toán" and 800 < st["next_reminder"]["remaining_seconds"] <= 900

        agent.ipc_server.port = 0
        port = agent.ipc_server.start()
        try:
            c = LocalIPCClient(port=port, ipc_token=agent.ipc_server.ipc_token)
            code, body = c.add_reminder("Ăn cơm", 15)
            assert code == 201 and body["local_only"] is True and body["source"] == "CHILD"
            assert c.add_reminder("", 15)[0] == 400 and c.add_reminder("x", 99999)[0] == 400
            items = c.get_reminders()
            assert {i["title"] for i in items} == {"Làm bài Toán", "Ăn cơm"}
            parent_item = [i for i in items if i["source"] == "PARENT"][0]
            assert parent_item["can_delete"] is False
            assert c.finish_reminder(parent_item["id"])[0] == 200
            assert c.get_tasks()[0]["status"] == "ASSIGNED"
            assert c.claim_task(5, "xong")[0] == 200
            assert c.claim_task(5, "xong")[0] == 400, "Báo xong lần hai bị từ chối"
            assert c._call("POST", "/ipc/reminders/abc/done", {})[0] == 400
            assert LocalIPCClient(port=port, ipc_token="sai")._call("POST", "/ipc/focus", {"minutes": 5})[0] == 401
        finally:
            agent.ipc_server.stop()

        # giao diện nhận đủ dữ liệu từ agent
        from tray_ui.child_view import ChildWindowController

        agent.ipc_server.port = 0
        port = agent.ipc_server.start()
        try:
            ctl = ChildWindowController(client=LocalIPCClient(port=port, ipc_token=agent.ipc_server.ipc_token))
            state_ui = ctl.get_state()
            assert {r["title"] for r in state_ui["reminders"]} >= {"Ăn cơm"}
            assert state_ui["tasks"][0]["title"] == "Đọc sách" and state_ui["focus"]["active"] is False
            assert state_ui["offlineLimitMinutes"] in (30, 45)
            res = ctl.start_focus("15 phút")
            assert res["ok"] and res["state"]["focus"]["active"] and res["state"]["focus"]["started_by"] == "CHILD"
            assert ctl.stop_focus()["ok"] is True
            assert ctl.add_reminder("Đi ngủ", "20")["ok"] is True
            bad = ctl.add_reminder("", 5)
            assert bad["ok"] is False and bad["message"]
        finally:
            agent.ipc_server.stop()


# ------------------------------------------------------------------------------
# NC-5
# ------------------------------------------------------------------------------
def test_nc5_agent_emits_stopping_signal_before_self_stop():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        stopped: List[int] = []
        agent.stop = lambda: stopped.append(1)
        agent.sync_client.flush_offline_events = lambda *a, **k: 0
        agent._self_stop()
        assert stopped == [1]
        events = agent.cache.get_unsynced_events(50)
        assert any(e["type"] == "quota_warning" and e["subject"] == "agent_stopping" for e in events)
        # nhánh watchdog / tray báo không hiển thị được cùng đi qua _self_stop
        agent.require_tray_report_seconds = 0.001
        agent._started_ts = time.time() - 10
        agent._tray_reported_ts = None
        stopped.clear()
        agent._check_tray_watchdog()
        assert wait_until(lambda: stopped == [1], 3.0)
        stopped.clear()
        agent.on_tray_status(False)
        assert wait_until(lambda: stopped == [1], 3.0)


# ------------------------------------------------------------------------------
# NC-10
# ------------------------------------------------------------------------------
def test_nc10_doh_firewall_creates_and_removes_only_ogk_rules():
    cmds: List[List[str]] = []
    fail_after = {"n": None}

    def runner(cmd):
        cmds.append(cmd)
        if fail_after["n"] is not None and len(cmds) > fail_after["n"]:
            return 1, "Access denied"
        return 0, ""

    resolved = {"dns.google": ["8.8.8.8", "203.0.113.10", "127.0.0.1", "10.0.0.5"], "dns.quad9.net": ["198.51.100.7"]}
    fw = DohFirewall(runner=runner, resolver=lambda h: resolved.get(h, []), hostnames=list(resolved))
    addrs = fw.collect_addresses()
    assert "203.0.113.10" in addrs and "198.51.100.7" in addrs and "1.1.1.1" in addrs
    assert "127.0.0.1" not in addrs and "10.0.0.5" not in addrs, "Không bao giờ chặn địa chỉ nội bộ"
    assert len(addrs) == len(set(addrs))

    created = fw.apply()
    scripts = [c[-1] for c in cmds]
    assert scripts[0].startswith("Get-NetFirewallRule") and "Remove-NetFirewallRule" in scripts[0], "Gỡ luật cũ trước"
    assert created == [f"{RULE_PREFIX}TCP443", f"{RULE_PREFIX}UDP443", f"{RULE_PREFIX}DoT-TCP853", f"{RULE_PREFIX}DoT-UDP853"]
    assert all("-Action Block" in s and "-Direction Outbound" in s for s in scripts[1:])
    assert "203.0.113.10" in scripts[1] and "-RemotePort 443" in scripts[1]
    assert "-RemotePort 853" in scripts[3] and "-RemoteAddress" not in scripts[3]
    # chỉ đụng luật mang tiền tố của agent
    assert all(RULE_PREFIX in s for s in scripts)
    cmds.clear()
    assert fw.remove() is True and RULE_PREFIX + "*" in cmds[0][-1] and fw.applied == []

    # lệnh đầu tiên thất bại (không có quyền) -> báo lỗi rõ ràng, không giả vờ thành công
    cmds.clear()
    fail_after["n"] = 1   # lệnh gỡ OK, lệnh tạo đầu tiên lỗi
    try:
        fw.apply()
        raise AssertionError("Phải báo lỗi khi không tạo được luật")
    except RuntimeError as exc:
        assert "Administrator" in str(exc)


def test_nc10_agent_applies_only_when_enabled_and_always_removes_on_stop():
    class FakeFw:
        def __init__(self):
            self.log: List[str] = []

        def apply(self):
            self.log.append("apply")
            return ["r"]

        def remove(self):
            self.log.append("remove")
            return True

    with _tmpdir() as tmp:
        off = FakeFw()
        a = _agent(tmp, "off.db", block_doh=False, doh_firewall=off)
        a._configure_doh_firewall()
        a.stop()
        assert off.log == [], "Tắt mặc định: không đụng tường lửa"

        on = FakeFw()
        b = _agent(tmp, "on.db", block_doh=True, doh_firewall=on)
        b._configure_doh_firewall()
        assert on.log == ["apply"] and b.get_live_agent_status()["block_doh_active"] is True
        b.stop()
        assert on.log == ["apply", "remove"], "Dừng agent phải gỡ luật"
        assert b._doh_active is False


def _in_ranges(ip: str, ranges: List[str]) -> bool:
    import ipaddress

    addr = ipaddress.ip_address(ip)
    for r in ranges:
        lo, _, hi = r.partition("-")
        lo_a, hi_a = ipaddress.ip_address(lo), ipaddress.ip_address(hi or lo)
        if lo_a.version == addr.version and lo_a <= addr <= hi_a:
            return True
    return False


def test_g1_4_complement_ranges_cover_everything_except_upstream_and_loopback():
    from dns_proxy.doh_firewall import complement_ranges

    v4 = complement_ranges(["1.1.1.1", "127.0.0.0/8"], 4)
    assert v4 == ["0.0.0.0-1.1.1.0", "1.1.1.2-126.255.255.255", "128.0.0.0-255.255.255.255"], v4
    for ip in ("8.8.8.8", "192.168.1.1", "1.1.1.0", "1.1.1.2", "255.255.255.255", "0.0.0.0"):
        assert _in_ranges(ip, v4), ip
    for ip in ("1.1.1.1", "127.0.0.1", "127.255.255.255"):
        assert not _in_ranges(ip, v4), ip
    v6 = complement_ranges(["::1", "1.1.1.1", "rác"], 6)
    assert _in_ranges("2001:4860:4860::8888", v6) and _in_ranges("fe80::1", v6) and _in_ranges("::", v6)
    assert not _in_ranges("::1", v6)
    assert complement_ranges([], 4) == ["0.0.0.0-255.255.255.255"]


def test_g1_4_plain_dns_rules_block_port_53_except_upstream_only_when_enabled():
    cmds: List[List[str]] = []

    def runner(cmd):
        cmds.append(cmd)
        return 0, ""

    off = DohFirewall(runner=runner, resolver=lambda h: [], hostnames=[])
    assert not any("DNS53" in name for name in off.apply()), "Mặc định không chặn cổng 53"

    cmds.clear()
    fw = DohFirewall(runner=runner, resolver=lambda h: [], hostnames=[], block_plain_dns=True, upstream_ips=["1.1.1.1"])
    created = fw.apply()
    assert created[-2:] == [f"{RULE_PREFIX}DNS53-UDP", f"{RULE_PREFIX}DNS53-TCP"] and len(created) == 6
    dns_scripts = [c[-1] for c in cmds if "DNS53" in c[-1]]
    assert len(dns_scripts) == 2
    for script in dns_scripts:
        assert "-Direction Outbound" in script and "-Action Block" in script and "-RemotePort 53 " in script
        ranges = script.split("-RemoteAddress ")[1].split(" ")[0].split(",")
        assert _in_ranges("8.8.8.8", ranges) and _in_ranges("2001:4860:4860::8888", ranges), "DNS ngoài bị chặn"
        assert not _in_ranges("1.1.1.1", ranges), "DNS thượng nguồn của agent phải còn dùng được"
        assert not _in_ranges("127.0.0.1", ranges) and not _in_ranges("::1", ranges)
    # gỡ luật vẫn gỡ cả luật cổng 53 (cùng tiền tố)
    cmds.clear()
    assert fw.remove() is True and f"'{RULE_PREFIX}*'" in cmds[0][-1]

    # Thượng nguồn không phải IP -> không tạo luật cổng 53 (kẻo chính agent mất DNS), các luật DoH vẫn tạo
    bad = DohFirewall(runner=runner, resolver=lambda h: [], hostnames=[], block_plain_dns=True, upstream_ips=["dns.example"])
    created = bad.apply()
    assert len(created) == 4 and not any("DNS53" in n for n in created)


def test_g1_4_agent_passes_upstream_and_flag_and_service_requires_managed_dns():
    import argparse
    from unittest import mock

    import service as svc

    class FakeFw:
        block_plain_dns = None
        upstream_ips = None

        def apply(self):
            return ["r"]

        def remove(self):
            return True

    with _tmpdir() as tmp:
        fw = FakeFw()
        agent = _agent(tmp, "dns53.db", block_doh=True, block_plain_dns=True, doh_firewall=fw)
        agent._configure_doh_firewall()
        assert fw.block_plain_dns is True and fw.upstream_ips == [agent.dns_server.upstream_dns]
        agent.stop()

    def args(**kw):
        base = dict(manage_dns=False, user_session=False)
        base.update(kw)
        return argparse.Namespace(**base)

    with mock.patch.dict(os.environ, {"OGK_MANAGE_DNS": "1"}):
        assert svc.dns_points_to_agent(args()) is False, "Chạy tay không đổi DNS: chặn cổng 53 sẽ làm mất DNS"
        assert svc.dns_points_to_agent(args(manage_dns=True)) is True
        assert svc.dns_points_to_agent(args(user_session=True)) is True
    with mock.patch.dict(os.environ, {"OGK_MANAGE_DNS": "0"}):
        assert svc.dns_points_to_agent(args(user_session=True)) is False


# ------------------------------------------------------------------------------
# NC-9
# ------------------------------------------------------------------------------
def _fake_runner(adapters: str = "", tasks: str = "", dns: str = "127.0.0.1"):
    def run(cmd):
        if cmd[0] == "tasklist":
            return 0, tasks
        script = cmd[-1]
        if "Get-NetAdapter" in script:
            return 0, adapters
        if "Get-DnsClientServerAddress" in script:
            return 0, dns
        return 1, ""
    return run


def test_nc9_detects_vpn_adapter_process_proxy_and_ignores_hyperv():
    clean = _fake_runner(adapters="Ethernet|Intel(R) Ethernet\nvEthernet (Default Switch)|Hyper-V Virtual Ethernet Adapter",
                         tasks='"chrome.exe","123","Console","1","10 K"\n')
    assert BypassDetector(runner=clean, proxy_reader=lambda: []).scan() == {}, "Máy sạch và card Hyper-V không bị báo"

    vpn = _fake_runner(adapters="Local Area Connection 2|TAP-Windows Adapter V9", tasks='"chrome.exe","1"\n')
    assert "vpn" in BypassDetector(runner=vpn, proxy_reader=lambda: []).scan()
    by_proc = _fake_runner(adapters="Ethernet|Intel", tasks='"Tor.exe","55","Console"\n')
    assert "vpn" in BypassDetector(runner=by_proc, proxy_reader=lambda: []).scan(), "Tên tiến trình không phân biệt hoa thường"
    assert BypassDetector(runner=clean, proxy_reader=lambda: ["manual"]).scan() == {"proxy": "thủ công"}
    assert BypassDetector(runner=clean, proxy_reader=lambda: ["pac"]).scan() == {"proxy": "PAC"}
    assert "dns" in BypassDetector(runner=clean, proxy_reader=lambda: [], check_dns=lambda: True).scan()

    # lệnh hệ thống lỗi/ném ngoại lệ -> không làm hỏng vòng tick, không báo oan
    def boom(cmd):
        raise OSError("không có powershell")
    assert BypassDetector(runner=boom, proxy_reader=lambda: [], check_dns=lambda: False).scan() == {}

    assert dns_changed_away(["Wi-Fi"], runner=_fake_runner(dns="8.8.8.8,8.8.4.4")) is True
    assert dns_changed_away(["Wi-Fi"], runner=_fake_runner(dns="127.0.0.1")) is False
    assert dns_changed_away(["Wi-Fi"], runner=lambda c: (1, "")) is False
    assert dns_changed_away([], runner=_fake_runner(dns="8.8.8.8")) is False


def test_nc9_poll_reports_each_new_signal_once_and_rate_limits_scans():
    clock = Clock(100.0)
    state = {"proxy": []}
    det = BypassDetector(runner=_fake_runner(), proxy_reader=lambda: state["proxy"], min_interval=30.0, clock=clock)
    assert det.poll() == []
    state["proxy"] = ["manual"]
    assert det.poll() == [], "Chưa đủ 30 giây: không quét lại"
    clock.now += 31
    assert det.poll() == ["proxy"] and det.active == {"proxy": "thủ công"}
    clock.now += 31
    assert det.poll() == [], "Vẫn đang bật proxy: không báo lặp"
    state["proxy"] = []
    clock.now += 31
    assert det.poll() == [] and det.active == {}
    state["proxy"] = ["manual"]
    clock.now += 31
    assert det.poll() == ["proxy"], "Tắt rồi bật lại thì báo lại"


def test_nc9_agent_emits_bypass_event_notifies_child_and_off_by_default():
    with _tmpdir() as tmp:
        off = _agent(tmp, "off.db")
        assert off.bypass_detector is None
        off._check_bypass()  # không lỗi khi tắt
        assert off.get_live_agent_status()["bypass_active"] == []

        det = BypassDetector(runner=_fake_runner(adapters="Local|WireGuard Tunnel"), proxy_reader=lambda: ["manual"], min_interval=0)
        a = _agent(tmp, "on.db", bypass_detector=det)
        a._check_bypass()  # bắt đầu quét nền
        det.wait_scan(5)
        a._check_bypass()  # lấy kết quả
        a.event_writer.flush()
        events = [e for e in a.cache.get_unsynced_events(50) if e.get("type") == "quota_warning"]
        subjects = sorted(e["subject"] for e in events)
        assert subjects == ["bypass_proxy", "bypass_vpn"], subjects
        assert a.get_live_agent_status()["bypass_active"] == ["proxy", "vpn"]
        assert any(n.get("category") == "BYPASS_NT1" for n in a.tray_ui.get_notifications_since(-1)), "Trẻ phải biết Bố/Mẹ được báo (NT1)"
        a._check_bypass()
        det.wait_scan(5)
        a._check_bypass()
        a.event_writer.flush()
        assert len([e for e in a.cache.get_unsynced_events(50) if e["subject"].startswith("bypass_")]) == 2, "Không báo lặp"


def test_nc9_slow_system_commands_do_not_stall_the_tick_loop():
    release = threading.Event()
    commands: List[str] = []
    fast = _fake_runner(adapters="Local|WireGuard Tunnel")

    def slow(cmd):
        commands.append(cmd[0])
        release.wait(10)  # lệnh "treo" cho tới khi test thả ra
        return fast(cmd)

    with _tmpdir() as tmp:
        det = BypassDetector(runner=slow, proxy_reader=lambda: [], admin_check=lambda: False, min_interval=0)
        a = _agent(tmp, "slow.db", bypass_detector=det)
        ticks: List[float] = []
        a.screen_time_manager.tick = ticks.append
        a.tick_interval = 0.05
        loop = threading.Thread(target=a._tick_loop, daemon=True)
        loop.start()
        try:
            time.sleep(1.0)
            assert len(ticks) >= 5, f"Vòng tick bị treo theo lệnh quét: {len(ticks)} nhịp"
            assert commands == ["powershell"], f"Không được mở lượt quét chồng nhau: {commands}"
            assert det.active == {}
            release.set()
            deadline = time.monotonic() + 5
            while "vpn" not in det.active and time.monotonic() < deadline:
                time.sleep(0.05)
            assert "vpn" in det.active, "Quét xong thì vòng tick phải nhận kết quả"
        finally:
            release.set()
            a._tick_stop.set()
            loop.join(5)
        assert a.tick_errors == 0


# ------------------------------------------------------------------------------
# 2.2: thiết bị bị thu hồi
# ------------------------------------------------------------------------------
def test_revoked_device_stops_syncing_tells_child_and_can_be_paired_again():
    from tray_ui.child_view import FRONT_CATEGORIES, build_view_state

    with _tmpdir() as tmp:
        agent = _agent(tmp)
        sc = agent.sync_client
        calls: List[str] = []

        def server(method, path, payload=None, headers=None, **kw):
            calls.append(path)
            if path == "/api/v1/heartbeat":
                return 403, {"detail": "Thiết bị không tồn tại hoặc đã bị thu hồi quyền truy cập."}
            return 404, {}

        sc._request_json = server
        assert sc.send_heartbeat() is None
        assert sc.revoked is True and sc._running is False
        assert any(n["category"] == "REVOKED_NT4" for n in agent.tray_ui.notifications_history), "Trẻ phải được báo"
        assert agent.get_live_agent_status()["device_revoked"] is True
        assert "REVOKED_NT4" in FRONT_CATEGORIES, "Thông báo thu hồi phải đưa cửa sổ lên tiền cảnh"
        calls.clear()
        assert sc.send_heartbeat() is None and calls == [], "Đã thu hồi thì không gọi server nữa"

        view = build_view_state({"is_paired": True, "enforcing": True, "device_revoked": True}, my_day={}, blocked=[], audit=[],
                                device_name="PC", local_requests=[], notice=None)
        assert view["agent"]["notice"]["type"] == "warning" and "gỡ máy này" in view["agent"]["notice"]["text"]

        # chính sách đã lưu vẫn giữ nguyên (thu hồi chỉ dừng đồng bộ)
        assert agent.cache.load_device_credentials() is not None

        # ghép đôi lại bằng mã mới: được phép khi đã bị thu hồi, và gỡ cờ
        sc._request_json = lambda *a, **k: (200, {"sync_policy_required": False, "pending_commands": []})
        sc.get_valid_auth_headers = lambda: {}
        sc.pair_device = lambda code, name=None: {"device_id": "dev_moi", "child_id": 1}
        agent._post_pair_sync = lambda: None
        res = agent.pair_via_ipc("ABCD2345", "PC-moi")
        try:
            assert res["ok"] and sc.revoked is False and agent.get_live_agent_status()["device_revoked"] is False
            # máy đã ghép đôi bình thường (không bị thu hồi) thì KHÔNG được ghép đè
            try:
                agent.pair_via_ipc("ABCD2345", "PC-khac")
                raise AssertionError("Máy đang được quản lý không được ghép đè")
            except ValueError:
                pass
        finally:
            sc.stop_background_sync()


def test_refresh_denied_with_403_or_404_means_revoked_but_401_does_not():
    with _tmpdir() as tmp:
        for code, revoked in ((403, True), (404, True), (401, False), (0, False), (500, False)):
            agent = _agent(tmp, f"r{code}.db")
            agent.sync_client._request_json = lambda *a, c=code, **k: (c, {"detail": "x"})
            assert agent.sync_client.refresh_device_access_token() is None
            assert agent.sync_client.revoked is revoked, (code, agent.sync_client.revoked)


def test_offline_request_decisions_are_recovered_via_device_requests_endpoint():
    with _tmpdir() as tmp:
        agent = _agent(tmp)
        cache = agent.cache
        r1 = cache.enqueue_unlock_request("TIME_EXTENSION", "15", "Làm bài")
        r2 = cache.enqueue_unlock_request("UNBLOCK_DOMAIN", "khanacademy.org", "Học toán")
        r3 = cache.enqueue_unlock_request("TIME_EXTENSION", "5", "Thêm chút")
        for r, sid in ((r1, 11), (r2, 12), (r3, 13)):
            cache.mark_request_synced(r["local_id"], sid)
        payload = {"items": [
            {"id": 11, "request_type": "TIME_EXTENSION", "subject": "15", "status": "APPROVED", "parent_note": "Ok", "reviewed_at": "x"},
            {"id": 12, "request_type": "UNBLOCK_DOMAIN", "subject": "khanacademy.org", "status": "REJECTED", "parent_note": "Chưa nhé", "reviewed_at": "x"},
            {"id": 13, "request_type": "TIME_EXTENSION", "subject": "5", "status": "PENDING", "parent_note": "", "reviewed_at": None},
            {"id": 99, "request_type": "TIME_EXTENSION", "subject": "1", "status": "APPROVED", "parent_note": "", "reviewed_at": "x"},
            {"id": "rác", "status": "APPROVED"},
        ]}
        agent.sync_client._request_json = lambda *a, **k: (200, payload)
        agent.sync_client.get_valid_auth_headers = lambda: {}
        assert agent.sync_client.fetch_and_apply_request_decisions() == 2
        by_id = {r["server_id"]: r for r in cache.list_requests()}
        assert by_id[11]["status"] == "APPROVED" and by_id[11]["parent_note"] == "Ok"
        assert by_id[12]["status"] == "REJECTED" and by_id[12]["parent_note"] == "Chưa nhé"
        assert by_id[13]["status"] == "PENDING"
        assert agent.sync_client.fetch_and_apply_request_decisions() == 0, "Không áp dụng lặp"
        agent.sync_client._request_json = lambda *a, **k: (404, {})   # backend cũ chưa có endpoint
        assert agent.sync_client.fetch_and_apply_request_decisions() == 0


def run_all() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    print("=" * 72)
    print("🧪 TEST TÍNH NĂNG NÂNG CAO CỦA AGENT (NC-1, NC-4, NC-5, NC-6, NC-7, NC-9, NC-10)")
    print("=" * 72)
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"   ✅ {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            import traceback

            print(f"   ❌ {name}: {exc!r}")
            traceback.print_exc()
    print("=" * 72)
    print(("🎉 TẤT CẢ %d TEST ĐẠT" % len(tests)) if not failed else f"⛔ {failed}/{len(tests)} TEST LỖI")
    print("=" * 72)
    return failed


if __name__ == "__main__":
    sys.exit(1 if run_all() else 0)
