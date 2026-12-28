"""
Module: agent/test_agent_fixes.py
Mục đích: Test HỒI QUY cho các lỗi agent đã sửa (xem agent/readme.md):
  AG-01 WebSocket client · AG-02 vòng tick · AG-03 khóa máy · AG-05 SafeSearch chính xác · AG-06 tính giờ mọi app
  AG-07 định danh thật + sự kiện vào SQLite · AG-08 IPC đa luồng/chịu lỗi + endpoint mới · AG-13 tên miền trung tính
  AG-14 thời lượng app_stop · lô sự kiện đẩy lặp · nhật ký audit cục bộ (NT5).
  Đợt 2: AG-09 bộ ghi nền · AG-10 block server/DNS card mạng · AG-11 quota bền · AG-12 hạn offline khi đang chạy ·
  AG-15 DNS TCP · AG-16 TLS + ghim chứng chỉ · AG-17 khóa mã hóa · AG-18 ACL · AG-20 · AG-22 bộ giám sát phiên.

AN TOÀN: dùng `lock_fn` giả và `enable_real_actions=False`, KHÔNG BAO GIỜ khóa máy hay kết thúc tiến trình thật.
Chạy:  python test_agent_fixes.py   (hoặc pytest test_agent_fixes.py)
"""

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)
sys.path.insert(0, os.path.join(AGENT_DIR, "dns_proxy"))
sys.path.insert(0, os.path.join(AGENT_DIR, "process_monitor"))

from dns_proxy.rules import PolicyRuleEngine
from process_monitor.classifier import AppClassifier
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import AppCategory, ScreenTimePolicy, WindowInfo
from service import OGKAgentOrchestrator
from sync_client import AgentSyncClient
from sync_client.ws_client import HAS_WEBSOCKETS, DeviceWebSocketClient
from tray_ui import LocalIPCClient, LocalIPCServer


# ------------------------------------------------------------------------------
# Công cụ dùng chung
# ------------------------------------------------------------------------------
def wait_until(cond, timeout: float = 3.0, step: float = 0.02) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())


class FakeTracker:
    """Thay WindowTracker: không đụng tới cửa sổ thật của máy chạy test."""

    def __init__(self, window: Optional[WindowInfo] = None):
        self.window = window
        self.idle = False
        self.classifier = AppClassifier()

    def is_user_idle(self) -> bool:
        return self.idle

    def get_foreground_window_info(self) -> Optional[WindowInfo]:
        return self.window


def make_window(name: str, category: AppCategory, pid: int = 4242) -> WindowInfo:
    return WindowInfo(hwnd=1, pid=pid, process_name=name, category=category)


def make_manager(policy: ScreenTimePolicy, window: Optional[WindowInfo], **kw) -> (ScreenTimeManager, FakeTracker, List[int]):
    locks: List[int] = []
    tracker = FakeTracker(window)
    mgr = ScreenTimeManager(
        policy=policy,
        tracker=tracker,
        lock_fn=lambda: locks.append(1) or True,
        lock_cooldown_seconds=kw.pop("lock_cooldown_seconds", 0.0),
        **kw,
    )
    return mgr, tracker, locks


# ------------------------------------------------------------------------------
# AG-06 + AG-03: tính giờ mọi app và khóa máy
# ------------------------------------------------------------------------------
def test_unclassified_browser_counts_and_study_does_not():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=30, curfew_enabled=False)
    mgr, tracker, _ = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)
    assert mgr.entertainment_seconds_used == 60, "Trình duyệt (UNCLASSIFIED) phải được tính vào hạn mức (AG-06)"
    assert mgr.total_active_seconds == 60

    tracker.window = make_window("code.exe", AppCategory.STUDY)
    mgr.tick(120)
    assert mgr.study_seconds_used == 120
    assert mgr.entertainment_seconds_used == 60, "Ứng dụng học tập không trừ vào hạn mức"
    assert mgr.total_active_seconds == 180

    tracker.window = make_window("explorer.exe", AppCategory.SYSTEM)
    mgr.tick(30)
    assert mgr.total_active_seconds == 180, "Tiến trình SYSTEM không được tính giờ"


def test_quota_exhausted_grace_then_lock_once_per_cooldown():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=2, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)  # dùng đủ 1 phút -> bắt đầu ân hạn, CHƯA khóa
    assert mgr._grace_period_active is True
    assert locks == [], "Trong ân hạn không được khóa máy"
    mgr.tick(1)
    assert locks == [], "Ân hạn 2 giây chưa hết"
    mgr.tick(1.5)  # hết ân hạn -> khóa
    assert len(locks) == 1, "Hết ân hạn phải khóa máy"
    assert any(e.type == "locked" for e in mgr.telemetry_events)

    # Có giãn cách (cooldown): ngay sau đó không khóa lặp
    mgr2, _, locks2 = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED), lock_cooldown_seconds=30.0)
    mgr2.tick(60); mgr2.tick(3); mgr2.tick(1); mgr2.tick(1)
    assert len(locks2) == 1, "Trong thời gian giãn cách chỉ khóa 1 lần"


def test_grace_countdown_reported_only_while_grace_is_running():
    """Banner "Hết giờ giải trí! Máy sẽ khóa sau 60 giây" từng hiện khi trẻ còn nguyên hạn mức."""
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=60, curfew_enabled=False)
    mgr, _, _ = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    assert mgr.active_grace_remaining_seconds == 0, "Chưa hết giờ thì không có đếm ngược khóa"
    mgr.tick(30)
    assert mgr.active_grace_remaining_seconds == 0, "Còn 30 giây hạn mức: vẫn chưa ân hạn"
    mgr.tick(30)  # dùng đủ 1 phút -> bắt đầu ân hạn
    assert mgr.active_grace_remaining_seconds == 60
    mgr.tick(10)
    assert mgr.active_grace_remaining_seconds == 50
    mgr.grant_extension(15)  # phụ huynh cộng giờ -> hết ân hạn
    mgr.tick(1)
    assert mgr.active_grace_remaining_seconds == 0


def test_extension_cancels_pending_lock():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=2, curfew_enabled=False)
    mgr, _, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)
    mgr.grant_extension(15)  # phụ huynh duyệt thêm giờ
    mgr.tick(5)
    assert locks == [], "Được cộng giờ thì không bị khóa"
    assert mgr._grace_period_active is False


def test_outside_schedule_locks_even_study_app_without_grace():
    schedule = [[False] * 48 for _ in range(7)]  # cả tuần bị khóa
    policy = ScreenTimePolicy(weekly_schedule=schedule, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("code.exe", AppCategory.STUDY))
    mgr.tick(1)
    assert len(locks) == 1, "Ngoài khung giờ cho phép phải khóa ngay (F1), kể cả ứng dụng học tập"

    # Màn hình desktop (explorer) ngoài khung giờ cũng phải khóa phiên; nhưng hết hạn mức thì SYSTEM được miễn
    mgr3, _, locks3 = make_manager(policy, make_window("explorer.exe", AppCategory.SYSTEM))
    mgr3.tick(1)
    assert len(locks3) == 1


# ------------------------------------------------------------------------------
# AG-23: ngân sách theo nhóm ứng dụng (hai bộ đếm độc lập)
# ------------------------------------------------------------------------------
def test_group_budget_counters_are_independent_and_study_unlimited():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=120, curfew_enabled=False, grace_period_seconds=0,
                              app_budgets={"STUDY": None, "ENTERTAINMENT": 60, "GAMES": 1})
    mgr, tracker, locks = make_manager(policy, make_window("game.exe", AppCategory.GAMES))
    mgr.tick(30)
    assert mgr.group_seconds_used == {"GAMES": 30}, "Trò chơi chỉ trừ vào ngân sách GAMES"

    tracker.window = make_window("code.exe", AppCategory.STUDY)
    mgr.tick(3600)
    assert mgr.group_seconds_used["STUDY"] == 3600 and mgr.get_group_remaining_seconds("STUDY") is None
    assert locks == [], "Nhóm học tập không giới hạn: không bao giờ khóa"

    tracker.window = make_window("chrome.exe", AppCategory.UNCLASSIFIED)
    mgr.tick(60)
    assert mgr.group_seconds_used["ENTERTAINMENT"] == 60, "UNCLASSIFIED rơi về nhóm ENTERTAINMENT"
    assert mgr.group_seconds_used["GAMES"] == 30, "Bộ đếm GAMES không bị ảnh hưởng"


def test_group_budget_exhausted_blocks_only_that_app_not_the_whole_pc():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=120, curfew_enabled=False, grace_period_seconds=0,
                              app_budgets={"STUDY": None, "GAMES": 1})
    mgr, tracker, locks = make_manager(policy, make_window("game.exe", AppCategory.GAMES))
    blocked: List[str] = []
    mgr.on_action = lambda action, subject, reason: blocked.append(f"{action}:{subject}:{reason}")
    mgr.tick(60)   # đủ 1 phút -> hết ngân sách GAMES (hạn mức ngày 120 phút còn nhiều)
    assert locks == [], "Hết ngân sách một nhóm KHÔNG được khóa cả máy"
    assert blocked == ["BLOCKED_APP:game.exe:APP_BUDGET_EXCEEDED"]
    assert [e.type for e in mgr.telemetry_events].count("blocked_app") == 1
    mgr.tick(2); mgr.tick(2)
    assert [e.type for e in mgr.telemetry_events].count("blocked_app") == 1, "Không ghi lặp sự kiện mỗi chu kỳ"

    tracker.window = make_window("code.exe", AppCategory.STUDY)
    mgr.tick(10)
    assert mgr._grace_period_active is False and locks == [], "Chuyển sang học tập thì được dùng bình thường"


def test_group_budget_extension_warning_and_persistence():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=120, curfew_enabled=False, grace_period_seconds=0,
                              app_budgets={"GAMES": 10})
    warnings: List[tuple] = []
    mgr, _, _ = make_manager(policy, make_window("game.exe", AppCategory.GAMES),
                             on_warning=lambda m, r: warnings.append((m, r)))
    mgr.tick(60 * 5)   # còn 5 phút -> cảnh báo mốc 10 và 5
    assert (10, "APP_BUDGET_LOW") in warnings and (5, "APP_BUDGET_LOW") in warnings
    mgr.tick(60 * 5)
    assert mgr.get_group_remaining_seconds("GAMES") == 0
    mgr.grant_extension(15)
    assert mgr.get_group_remaining_seconds("GAMES") == 15 * 60, "Gia hạn của phụ huynh cũng mở rộng ngân sách nhóm"

    state = mgr.export_state()
    mgr2, _, _ = make_manager(ScreenTimePolicy(curfew_enabled=False, app_budgets={"GAMES": 10}), None)
    assert mgr2.restore_state(state) is True
    assert mgr2.group_seconds_used == {"GAMES": 600.0}


def test_policy_sync_applies_app_budgets_and_ignores_bad_values():
    policy = ScreenTimePolicy()
    mgr, _, _ = make_manager(policy, None)
    with tempfile.TemporaryDirectory() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "b.db"))
        client = AgentSyncClient(screen_time_manager=mgr, cache=cache, enable_websocket=False)
        client._apply_verified_policy_to_engines(
            {"version": 3, "policy_id": "p3",
             "app_budgets": {"study": None, "GAMES": 45, "bad": -5, "worse": "x", "flag": True}})
        assert policy.app_budgets == {"STUDY": None, "GAMES": 45}


def test_system_process_not_locked_when_quota_exhausted():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=0, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)
    assert len(locks) == 1
    tracker.window = make_window("explorer.exe", AppCategory.SYSTEM)
    mgr.tick(5)
    assert len(locks) == 1, "Tiến trình hệ thống không bị can thiệp khi hết hạn mức (NT6)"


def test_no_real_actions_by_default():
    """Mặc định (enable_real_actions=False, không lock_fn) tuyệt đối không gọi LockWorkStation."""
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=0, curfew_enabled=False)
    mgr = ScreenTimeManager(policy=policy, tracker=FakeTracker(make_window("chrome.exe", AppCategory.UNCLASSIFIED)),
                            lock_cooldown_seconds=0.0)
    mgr.tick(60)
    mgr.tick(1)
    assert any(e.type == "locked" for e in mgr.telemetry_events)  # vẫn ghi nhận sự kiện
    assert mgr.enable_real_actions is False


# ------------------------------------------------------------------------------
# AG-14: thời lượng app_stop là của phiên
# ------------------------------------------------------------------------------
def test_app_stop_duration_is_per_session():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=600, curfew_enabled=False)
    mgr, tracker, _ = make_manager(policy, make_window("a.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(10)
    tracker.window = make_window("b.exe", AppCategory.UNCLASSIFIED); mgr.tick(5)
    tracker.window = make_window("a.exe", AppCategory.UNCLASSIFIED); mgr.tick(7)
    tracker.window = make_window("b.exe", AppCategory.UNCLASSIFIED); mgr.tick(1)
    stops_a = [e.duration_sec for e in mgr.telemetry_events if e.type == "app_stop" and e.subject == "a.exe"]
    assert stops_a == [10, 7], f"app_stop phải là thời lượng từng phiên, nhận {stops_a}"
    mgr.close_session()
    assert [e.duration_sec for e in mgr.telemetry_events if e.type == "app_stop" and e.subject == "b.exe"][-1] == 1


# ------------------------------------------------------------------------------
# AG-02 + AG-07: vòng tick nền, định danh thật, sự kiện vào SQLite
# ------------------------------------------------------------------------------
def test_orchestrator_tick_loop_identity_and_event_sink():
    with tempfile.TemporaryDirectory() as tmp:
        tracker = FakeTracker(make_window("chrome.exe", AppCategory.UNCLASSIFIED))
        locks: List[int] = []
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "a.db"), tick_interval=0.05, tracker=tracker,
                                     lock_fn=lambda: locks.append(1) or True, enable_websocket=False)
        agent.policy_model.curfew_enabled = False
        agent.cache.save_device_credentials(device_id="dev_real", child_id=7, device_name="pc", access_token="a",
                                            refresh_token="r", hmac_secret="s")
        agent._apply_identity_from_cache()
        try:
            agent.start(start_dns_socket=False, start_background_heartbeat=False)
            assert any(t.name == "ogk-tick-loop" and t.is_alive() for t in threading.enumerate()), "Phải có luồng tick (AG-02)"
            assert wait_until(lambda: agent.screen_time_manager.entertainment_seconds_used > 0.1), "Quota phải tự tăng"
            assert agent.screen_time_manager.device_id == "dev_real"
            assert str(agent.screen_time_manager.child_id) == "7"
            assert wait_until(lambda: any(e["type"] == "app_start" for e in agent.cache.get_unsynced_events(1000))), \
                "app_start phải vào hàng đợi SQLite (AG-07)"
            ev = [e for e in agent.cache.get_unsynced_events(1000) if e["type"] == "app_start"][0]
            assert ev["device_id"] == "dev_real" and ev["child_id"] == 7 and ev["subject"] == "chrome.exe"
            assert set(ev.keys()) == {"idempotency_key", "ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}
            assert agent.get_live_agent_status()["total_active_seconds"] >= 0
        finally:
            agent.stop()
        assert not any(t.name == "ogk-tick-loop" and t.is_alive() for t in threading.enumerate()), "stop() phải dừng luồng tick"
        assert any(e["type"] == "app_stop" for e in agent.cache.get_unsynced_events(1000)), "stop() phải ghi app_stop cuối phiên"


def test_parent_lock_now_locks_immediately_and_is_deduplicated():
    with tempfile.TemporaryDirectory() as tmp:
        locks: List[int] = []
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "p.db"), tracker=FakeTracker(), enable_websocket=False,
                                     lock_fn=lambda: locks.append(1) or True)
        agent.screen_time_manager.lock_cooldown_seconds = 0.0
        t0 = time.time()
        agent.sync_client.handle_remote_command({"command_id": "cmd_1", "type": "LOCK_NOW", "payload": {"reason": "Ăn tối"}})
        assert agent.sync_client.is_locked_by_parent is True
        assert len(locks) == 1 and (time.time() - t0) < 1.0, "LOCK_NOW phải khóa máy ngay (AG-03)"

        agent.sync_client.handle_remote_command({"command_id": "cmd_2", "type": "ADD_TIME", "payload": {"minutes": 15}})
        agent.sync_client.handle_remote_command({"command_id": "cmd_2", "type": "ADD_TIME", "payload": {"minutes": 15}})
        assert agent.screen_time_manager.extra_minutes_granted == 15, "Lệnh trùng command_id chỉ được xử lý 1 lần"

        agent.sync_client.handle_remote_command({"command_id": "cmd_3", "type": "UNLOCK", "payload": {}})
        assert agent.sync_client.is_locked_by_parent is False


# ------------------------------------------------------------------------------
# AG-05 + AG-13: DNS
# ------------------------------------------------------------------------------
def test_safesearch_only_exact_search_hosts():
    eng = PolicyRuleEngine()
    for ok in ("www.google.com", "google.com", "www.google.com.vn", "m.youtube.com", "www.youtube.com", "www.bing.com"):
        assert eng.evaluate_domain(ok)[0] == "SAFESEARCH", ok
    for edu in ("mail.google.com", "classroom.google.com", "accounts.google.com", "docs.google.com",
                "drive.google.com", "translate.google.com", "copilot.bing.com"):
        assert eng.evaluate_domain(edu)[0] != "SAFESEARCH", f"{edu} không được bị ép về SafeSearch VIP (AG-05)"
        assert eng.evaluate_domain(edu)[0] in ("ALLOW", "WHITELIST"), edu


def test_gambling_sim_domains_are_neutral_and_blocked():
    path = os.path.join(AGENT_DIR, "dns_proxy", "rules.py")
    with open(path, encoding="utf-8") as fh:
        text = fh.read().lower()
    # ghép chuỗi để chính tệp test không chứa tên miền cờ bạc thật
    for real in ("be" + "t88", "fu" + "n88", "w8" + "8.com", "ku" + "bet"):
        assert real not in text, f"Không được dùng tên miền cờ bạc thật: {real} (AG-13)"
    eng = PolicyRuleEngine()
    assert eng.evaluate_domain("betting-sim-01.example.com")[0] == "BLOCKED"
    assert eng.evaluate_domain("sub.betting-sim-01.example.com")[0] == "BLOCKED"
    assert len(eng.get_all_classified_domains()) >= 200


# ------------------------------------------------------------------------------
# AG-08: IPC đa luồng, chịu lỗi, endpoint mới, file tĩnh
# ------------------------------------------------------------------------------
def _ipc_get(server: LocalIPCServer, path: str, headers: Optional[Dict[str, str]] = None, host: Optional[str] = None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=3)
    conn.putrequest("GET", path, skip_host=True)
    conn.putheader("Host", host or f"127.0.0.1:{server.port}")
    for k, v in (headers if headers is not None else {"X-Local-IPC-Token": server.ipc_token}).items():
        conn.putheader(k, v)
    conn.endheaders()
    resp = conn.getresponse()
    body = resp.read()
    conn.close()
    return resp.status, body


def test_ipc_early_error_on_post_always_returns_http_code_not_connection_reset():
    """Trả 401/403/404 cho POST mà chưa đọc body từng làm Windows gửi RST (WinError 10053) khoảng 3% số lần."""
    srv = LocalIPCServer(port=0, get_status_cb=lambda: {"ok": True})
    port = srv.start()
    try:
        bad = LocalIPCClient(port=port, ipc_token="sai")
        codes = [bad._call("POST", "/ipc/focus", {"minutes": 5, "pad": "x" * 2000})[0] for _ in range(300)]
        assert set(codes) == {401}, f"Token sai phải luôn nhận 401, nhận: {sorted(set(codes))}"

        def post_raw(path: str, host: str) -> int:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                conn.request("POST", path, body=b'{"a": "' + b"x" * 2000 + b'"}',
                             headers={"Host": host, "Content-Type": "application/json"})
                return conn.getresponse().status
            except OSError:
                return 0
            finally:
                conn.close()

        assert {post_raw("/ipc/focus", "evil.example.com") for _ in range(100)} == {403}
        assert {post_raw("/khong-co", f"127.0.0.1:{port}") for _ in range(100)} == {404}
    finally:
        srv.stop()


def test_ipc_server_robustness_and_endpoints():
    with tempfile.TemporaryDirectory() as tmp:
        web = os.path.join(tmp, "web")
        os.makedirs(os.path.join(web, "assets"))
        with open(os.path.join(web, "index.html"), "w", encoding="utf-8") as fh:
            fh.write("<html><body>Góc của con</body></html>")
        with open(os.path.join(web, "assets", "app.js"), "w", encoding="utf-8") as fh:
            fh.write("console.log('ok')")
        with open(os.path.join(tmp, "secret.txt"), "w", encoding="utf-8") as fh:
            fh.write("TOP-SECRET")

        seen: Dict[str, Any] = {}

        def pair_cb(code, name):
            if code == "BADCODE1":
                raise ValueError("Mã không hợp lệ")
            return {"ok": True, "device_id": "dev_x", "child_id": 1}

        srv = LocalIPCServer(
            port=0,
            get_status_cb=lambda: {"ok": True},
            get_notifications_cb=lambda since: [{"ts": since + 1, "title": "t"}],
            get_audit_cb=lambda: [{"id": 1}],
            get_blocked_cb=lambda: [{"subject": "example.com"}],
            pair_cb=pair_cb,
            tray_status_cb=lambda visible: seen.setdefault("visible", visible) is None or {"ok": True},
            static_dir=web,
        )
        srv.start()
        try:
            tok = {"X-Local-IPC-Token": srv.ipc_token}
            # xác thực
            assert _ipc_get(srv, "/ipc/status", headers={})[0] == 401
            assert _ipc_get(srv, "/ipc/audit", headers={"X-Local-IPC-Token": "sai"})[0] == 401
            assert _ipc_get(srv, "/ipc/status")[0] == 200

            # Kết nối treo KHÔNG được làm nghẽn các yêu cầu khác (AG-08)
            slow = socket.create_connection(("127.0.0.1", srv.port))
            slow.sendall(b"GET /ipc/status HTTP/1.1\r\nHost: 127.0.0.1\r\n")
            t0 = time.time()
            assert _ipc_get(srv, "/ipc/status")[0] == 200
            assert time.time() - t0 < 1.5, "IPC phải phục vụ song song khi có kết nối treo"
            slow.close()

            # Host lạ (DNS rebinding) bị từ chối
            assert _ipc_get(srv, "/ipc/status", host="evil.example.com")[0] == 403

            # Content-Length sai -> 400 (không ném traceback / ngắt kết nối)
            for bad_len, expect in (("abc", 400), ("-5", 400), ("99999999", 413)):
                s = socket.create_connection(("127.0.0.1", srv.port), timeout=3)
                s.sendall((f"POST /ipc/request HTTP/1.1\r\nHost: 127.0.0.1:{srv.port}\r\nX-Local-IPC-Token: {srv.ipc_token}\r\n"
                           f"Content-Length: {bad_len}\r\n\r\n").encode())
                data = s.recv(200)
                s.close()
                assert f" {expect} ".encode() in data.split(b"\r\n")[0] + b" ", (bad_len, data[:60])

            # Body không phải JSON -> 400
            client = LocalIPCClient(port=srv.port, ipc_token=srv.ipc_token)
            conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=3)
            conn.request("POST", "/ipc/request", body=b"{khong-phai-json", headers={**tok, "Content-Length": "16"})
            assert conn.getresponse().status == 400
            conn.close()

            # Endpoint mới
            assert client.get_notifications(10) == [{"ts": 11, "title": "t"}]
            assert client.get_audit() == [{"id": 1}]
            assert client.get_blocked() == [{"subject": "example.com"}]
            code, res = client.pair("OGK12345", "pc")
            assert code == 201 and res["device_id"] == "dev_x"
            code, res = client.pair("BADCODE1", "pc")
            assert code == 400 and "Mã không hợp lệ" in json.dumps(res, ensure_ascii=False)
            code, _ = client.report_tray_status(True)
            assert code == 200 and seen["visible"] is True

            # File tĩnh (không cần token) + chống path traversal
            st, body = _ipc_get(srv, "/", headers={})
            assert st == 200 and "Góc của con".encode() in body
            st, body = _ipc_get(srv, "/assets/app.js", headers={})
            assert st == 200 and b"console.log" in body
            st, body = _ipc_get(srv, "/../secret.txt", headers={})
            assert st == 404 and b"TOP-SECRET" not in body, "Không được đọc file ngoài thư mục static"
            st, body = _ipc_get(srv, "/assets/../../secret.txt", headers={})
            assert st == 404 and b"TOP-SECRET" not in body
        finally:
            srv.stop()


# ------------------------------------------------------------------------------
# Giả lập OGK-Server cho các test tích hợp (không cần mạng)
# ------------------------------------------------------------------------------
class MockServer:
    SECRET = "mock_hmac_secret_for_fix_tests"

    def __init__(self):
        self.batches: List[List[Dict[str, Any]]] = []

    def signed_policy(self, version: int = 1) -> Dict[str, Any]:
        signable = {
            "policy_id": f"pol_child1_v{version}", "child_id": 1, "version": version,
            "weekday_limit_minutes": 60, "weekend_limit_minutes": 120,
            "curfew_enabled": False, "curfew_start": "22:00", "curfew_end": "06:00",
            "weekly_schedule": [[True] * 48 for _ in range(7)],
            "app_budgets": {}, "app_rules": [],
            "active_categories": {"social": True, "games": True, "inappropriate": True},
            "safesearch_enabled": True, "custom_blacklist": [], "custom_whitelist": [],
            "permanent_whitelist_nt6": ["111.vn"],
        }
        sig = PolicyRuleEngine.compute_policy_hmac(signable, self.SECRET)
        return {**signable, "hmac_signature": sig}

    def request(self, method, url, json=None, headers=None):
        class _R:
            def __init__(self, code, body):
                self.status_code, self._b = code, body

            def json(self):
                return self._b

        path = url.split("?")[0]
        if path == "/api/v1/enroll/pair":
            return _R(200, {"device_id": "dev_mock", "child_id": 1, "access_token": "at", "expires_in": 900,
                            "refresh_token": "rt", "hmac_secret": self.SECRET, "child_view_token": "cv_mock",
                            "policy": self.signed_policy(1)})
        if path == "/api/v1/heartbeat":
            return _R(200, {"server_time": 0, "latest_policy_version": 1, "sync_policy_required": False,
                            "pending_commands": []})
        if path == "/api/v1/events/batch":
            self.batches.append(list(json))
            return _R(201, {"inserted_count": len(json)})
        if path.startswith("/api/v1/audit/"):
            return _R(200, {"items": [{
                "id": 7, "actor_name": "Mẹ", "ip_address": "10.0.0.2", "action": "UPDATE_POLICY",
                "old_value": {"weekday_limit_minutes": 60}, "new_value": {"weekday_limit_minutes": 45},
                "timestamp": "2026-10-31T10:00:00Z"}]})
        if path == "/api/v1/requests":
            return _R(201, {"id": 1})
        return _R(404, {})


def test_pair_via_ipc_tray_status_and_audit_cache():
    with tempfile.TemporaryDirectory() as tmp:
        mock = MockServer()
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "i.db"), custom_transport=mock, tracker=FakeTracker())
        agent.start(start_dns_socket=False, start_background_heartbeat=False, start_tick_loop=False)
        try:
            client = agent.tray_ui.ipc_client
            assert agent.get_live_agent_status()["is_paired"] is False
            code, res = client.pair("OGK12345", "pc-test")
            assert code == 201 and res == {"ok": True, "device_id": "dev_mock", "child_id": 1}, (code, res)
            assert "secret" not in json.dumps(res).lower() and "token" not in json.dumps(res).lower(), "Không trả bí mật cho giao diện"
            assert agent.get_live_agent_status()["is_paired"] is True
            assert agent.screen_time_manager.device_id == "dev_mock", "Định danh thật sau ghép đôi (AG-07)"
            code, res = client.pair("OGK12345", "pc-test")
            assert code == 400 and "đã được ghép đôi" in json.dumps(res, ensure_ascii=False)

            # Nhật ký thay đổi luật của phụ huynh lưu cục bộ để trẻ xem (NT5)
            assert wait_until(lambda: len(client.get_audit()) > 0, 3.0) or agent.sync_client.fetch_and_cache_audit_logs() > 0
            audit = client.get_audit()
            assert audit and audit[0]["actor_name"] == "Mẹ" and audit[0]["new_value"] == {"weekday_limit_minutes": 45}

            # Tray báo không hiển thị được -> agent tự dừng (F5)
            code, _ = client.report_tray_status(False)
            assert code == 200
            assert wait_until(lambda: agent.is_running is False, 3.0), "Agent phải tự dừng khi tray không hiển thị (F5)"
        finally:
            agent.stop()


def test_blocked_and_notifications_visible_via_ipc():
    with tempfile.TemporaryDirectory() as tmp:
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "b.db"), tracker=FakeTracker(), enable_websocket=False)
        agent.start(start_dns_socket=False, start_background_heartbeat=False, start_tick_loop=False)
        try:
            client = agent.tray_ui.ipc_client
            agent._on_dns_packet_event("m.sub.betting-sim-01.example.com", "BLOCKED", "Thuộc danh mục 'Cờ bạc' do Phụ huynh thiết lập.")
            agent._on_dns_packet_event("sub.betting-sim-01.example.com", "BLOCKED", "Thuộc danh mục 'Cờ bạc' do Phụ huynh thiết lập.")
            blocked = client.get_blocked()
            assert len(blocked) == 1, "Chặn lặp liên tục cùng một miền chỉ hiện một mục"
            assert blocked[0]["subject"] == "example.com" and "Phụ huynh" in blocked[0]["rule_owner"] and blocked[0]["reason"]
            notes = client.get_notifications(0)
            assert any(n["category"] == "EXPLAINABLE_BLOCK_NT4" for n in notes), "Phải giải thích lý do chặn (NT4)"
            # 2 lần chặn cùng miền trong 1 phút chỉ thông báo 1 lần (không spam)
            assert sum(1 for n in notes if n["category"] == "EXPLAINABLE_BLOCK_NT4") == 1
            # Xóa dữ liệu cục bộ theo lệnh WIPE (F3)
            agent.sync_client.handle_remote_command({"type": "WIPE_LOCAL_CACHE", "payload": {}})
            assert client.get_blocked() == [] and client.get_notifications(0) == []
        finally:
            agent.stop()


# ------------------------------------------------------------------------------
# Đẩy sự kiện lặp
# ------------------------------------------------------------------------------
def test_flush_events_loops_until_queue_empty():
    with tempfile.TemporaryDirectory() as tmp:
        mock = MockServer()
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "f.db"), custom_transport=mock, tracker=FakeTracker())
        agent.sync_client.pair_device("OGK12345", "pc")
        for i in range(450):
            agent.cache.enqueue_f3_event("domain_query", f"site{i}.example.com", 0, "pol")
        synced = agent.sync_client.flush_offline_events()
        assert synced == 450 + 0 or synced >= 450, synced
        assert len(agent.cache.get_unsynced_events(10_000)) == 0, "Phải đẩy hết hàng đợi trong một lần gọi"
        assert max(len(b) for b in mock.batches) <= 500, "Mỗi lô tối đa 500 sự kiện theo hợp đồng"
        assert len(mock.batches) >= 3


# ------------------------------------------------------------------------------
# AG-01: WebSocket client thật (máy chủ WebSocket cục bộ)
# ------------------------------------------------------------------------------
def _start_ws_server(on_connect):
    from websockets.sync.server import serve

    connections: List[str] = []
    auth_headers: List[str] = []
    _start_ws_server.auth_headers = auth_headers

    def handler(ws):
        connections.append(ws.request.path)
        auth_headers.append(ws.request.headers.get("Authorization", ""))
        on_connect(ws, len(connections))

    server = serve(handler, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.socket.getsockname()[1]
    return server, port, connections


def test_websocket_client_receives_command_sends_token_and_reconnects():
    assert HAS_WEBSOCKETS, "Cần cài 'websockets' (pip install -r requirements.txt)"

    def on_connect(ws, n):
        ws.send(json.dumps({"command_id": f"c{n}", "type": "LOCK_NOW", "payload": {"reason": f"lan {n}"}}))
        if n == 1:
            ws.close()  # ép đứt kết nối để thử tự nối lại
        else:
            try:
                ws.recv(timeout=3)
            except Exception:
                pass

    server, port, connections = _start_ws_server(on_connect)
    received: List[Dict[str, Any]] = []
    client = DeviceWebSocketClient(
        server_url=f"http://127.0.0.1:{port}",
        get_credentials=lambda: {"device_id": "dev_x"},
        get_token=lambda: "tok123",
        on_message=received.append,
        max_backoff=1.0,
    )
    try:
        assert client.start() is True
        assert wait_until(lambda: len(received) >= 2, 6.0), f"Phải nhận lệnh và tự nối lại, nhận {len(received)}"
        assert received[0]["type"] == "LOCK_NOW" and received[1]["payload"]["reason"] == "lan 2"
        assert connections[0] == "/ws/device/dev_x", f"Token không được nằm trong URL: {connections[0]}"
        assert _start_ws_server.auth_headers[0] == "Bearer tok123", "Token phải gửi qua header Authorization"
    finally:
        client.stop()
        server.shutdown()


def test_websocket_wired_into_sync_client_gives_subsecond_lock():
    def on_connect(ws, n):
        ws.send(json.dumps({"command_id": "cmd_ws_1", "type": "LOCK_NOW", "payload": {"reason": "Đến giờ ăn tối"}}))
        try:
            ws.recv(timeout=3)
        except Exception:
            pass

    server, port, _ = _start_ws_server(on_connect)
    with tempfile.TemporaryDirectory() as tmp:
        locks: List[int] = []
        agent = OGKAgentOrchestrator(server_url=f"http://127.0.0.1:{port}", db_path=os.path.join(tmp, "w.db"),
                                     tracker=FakeTracker(), lock_fn=lambda: locks.append(1) or True)
        agent.cache.save_device_credentials(device_id="dev_ws", child_id=1, device_name="pc", access_token="at",
                                            refresh_token="rt", hmac_secret="s", expires_in=900)
        try:
            t0 = time.time()
            assert agent.sync_client._ws_client is not None and agent.sync_client._ws_client.start()
            assert wait_until(lambda: agent.sync_client.is_locked_by_parent, 4.0), "Lệnh qua WebSocket phải tới agent"
            latency = time.time() - t0
            assert latency < 5.0, f"Lệnh khẩn phải < 5 giây (F4), đo được {latency:.2f}s"
            assert wait_until(lambda: len(locks) >= 1, 2.0), "Và máy phải được khóa"
            assert agent.get_live_agent_status()["websocket_connected"] is True
        finally:
            agent.stop()
            server.shutdown()


# ------------------------------------------------------------------------------
# Trang giải thích chặn tạo được dạng nền (AG-10)
# ------------------------------------------------------------------------------
def test_block_server_can_run_in_background():
    from dns_proxy.block_server import create_block_server

    eng = PolicyRuleEngine()
    httpd = create_block_server(port=0, rule_engine=eng)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        conn.request("GET", "/", headers={"Host": "betting-sim-01.example.com"})
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 200
        conn.close()
    finally:
        httpd.shutdown()
        httpd.server_close()


# ==============================================================================
# ĐỢT 2: AG-09, 10, 11, 12, 15, 16, 17, 18, 20, 22
# ==============================================================================
import datetime as _dt
import hashlib as _hashlib
import ipaddress as _ipaddress
import ssl as _ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import service as svc
from local_cache import AsyncEventWriter, LocalAgentCache, LocalSecretProtector, enforce_directory_acl_windows
from local_cache import acl as _acl_module
from local_cache import secret_store as _cache_module
from sync_client import CertificatePinningError


# ------------------------------------------------------------------------------
# AG-15: DNS qua TCP + nhóm luồng có giới hạn
# ------------------------------------------------------------------------------
def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _tcp_dns(port: int, name: str, qtype: str = "A", count: int = 1):
    """Gửi `count` truy vấn DNS trên MỘT kết nối TCP; trả về danh sách IP của từng phản hồi."""
    from dnslib import DNSRecord
    import struct

    results = []
    with socket.create_connection(("127.0.0.1", port), timeout=4) as s:
        for _ in range(count):
            pkt = DNSRecord.question(name, qtype).pack()
            s.sendall(struct.pack("!H", len(pkt)) + pkt)
            head = s.recv(2)
            (length,) = struct.unpack("!H", head)
            data = b""
            while len(data) < length:
                data += s.recv(length - len(data))
            results.append([str(x.rdata) for x in DNSRecord.parse(data).rr])
    return results


def test_dns_server_answers_over_tcp_and_bounds_load():
    from dns_proxy.dns_server import DNSProxyServer
    from dnslib import DNSRecord

    port = _free_port()
    srv = DNSProxyServer(listen_port=port, upstream_dns="127.0.0.1", upstream_port=9, max_workers=2, max_pending=8)
    srv.start()
    try:
        # TCP: bị chặn, SafeSearch, nhiều truy vấn trên một kết nối, không rò AAAA
        assert _tcp_dns(port, "betting-sim-01.example.com") == [["127.0.0.1"]]
        assert _tcp_dns(port, "www.google.com") == [["216.239.38.120"]]
        assert _tcp_dns(port, "betting-sim-01.example.com", count=3) == [["127.0.0.1"]] * 3
        assert _tcp_dns(port, "betting-sim-01.example.com", qtype="AAAA") == [[]]
        # kết nối rác không làm sập server
        s = socket.create_connection(("127.0.0.1", port)); s.sendall(b"\xff\xff garbage"); s.close()
        assert _tcp_dns(port, "betting-sim-01.example.com") == [["127.0.0.1"]]

        # Quá tải UDP: callback chậm + 300 gói -> hàng chờ có trần, gói dư bị bỏ, số luồng KHÔNG tăng theo số gói
        srv.on_dns_event = lambda q, a, r: time.sleep(0.05)
        threads_before = threading.active_count()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        pkt = DNSRecord.question("betting-sim-02.example.com").pack()
        for _ in range(300):
            s.sendto(pkt, ("127.0.0.1", port))
        s.close()
        time.sleep(0.3)
        assert srv.dropped_packets > 0, "Phải bỏ bớt gói khi quá tải thay vì sinh thêm luồng"
        assert threading.active_count() - threads_before <= 6, "Số luồng phải bị chặn trần (không một-luồng-một-gói)"
        srv.on_dns_event = None
        assert wait_until(lambda: _tcp_dns(port, "betting-sim-01.example.com") == [["127.0.0.1"]], 8.0), "Phục hồi sau quá tải"
    finally:
        srv.stop()


# ------------------------------------------------------------------------------
# AG-09: bộ ghi sự kiện nền theo lô
# ------------------------------------------------------------------------------
def test_event_writer_is_fast_batches_and_discards():
    with tempfile.TemporaryDirectory() as tmp:
        cache = LocalAgentCache(db_path=os.path.join(tmp, "w.db"))
        writer = AsyncEventWriter(cache)

        t0 = time.perf_counter()
        for i in range(5000):
            writer.put("domain_query", f"site{i % 50}.example.com", 0, "pol_x")
        put_ms = (time.perf_counter() - t0) * 1000.0 / 5000
        assert put_ms < 0.2, f"put() trên đường DNS phải rất rẻ, đo được {put_ms:.3f} ms/lần"
        assert writer.pending == 5000

        t0 = time.perf_counter()
        assert writer.flush() == 5000
        batch_s = time.perf_counter() - t0
        assert len(cache.get_unsynced_events(10_000)) == 5000
        assert writer.pending == 0

        # So với ghi từng sự kiện (cách cũ)
        t0 = time.perf_counter()
        for i in range(200):
            cache.enqueue_f3_event("domain_query", f"old{i}.example.com", 0, "pol_x")
        per_event_s = (time.perf_counter() - t0) / 200
        assert batch_s / 5000 * 10 < per_event_s, "Ghi theo lô phải nhanh hơn ghi từng cái ít nhất 10 lần"

        # discard + trần hàng đợi
        for i in range(10):
            writer.put("domain_query", "a.example.com")
        assert writer.discard_pending() == 10 and writer.pending == 0
        small = AsyncEventWriter(cache, max_pending=5)
        for i in range(8):
            small.put("domain_query", "b.example.com")
        assert small.pending == 5 and small.dropped == 3

        # luồng nền tự ghi
        bg = AsyncEventWriter(cache, interval=0.05)
        bg.start()
        bg.put("domain_query", "bg.example.com")
        assert wait_until(lambda: any(e["subject"] == "example.com" or e["subject"] == "bg.example.com"
                                      for e in cache.get_unsynced_events(100_000)) and bg.pending == 0, 3.0)
        bg.stop()


def test_dns_event_callback_no_longer_touches_sqlite_on_hot_path():
    with tempfile.TemporaryDirectory() as tmp:
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "h.db"), tracker=FakeTracker(), enable_websocket=False)
        n = 1000
        t0 = time.perf_counter()
        for i in range(n):
            agent._on_dns_packet_event(f"www{i}.example.com", "ALLOW", "Cho phép")
        per_call_ms = (time.perf_counter() - t0) * 1000.0 / n
        assert per_call_ms < 0.5, f"Mỗi sự kiện DNS phải tốn < 0,5 ms (trước đây ~7,5 ms), đo được {per_call_ms:.3f} ms"
        assert agent.event_writer.flush() == n
        agent.stop()


# ------------------------------------------------------------------------------
# AG-11: bộ đếm giờ qua lần khởi động lại + chống lùi giờ qua khởi động lại
# ------------------------------------------------------------------------------
def test_usage_state_survives_restart_and_detects_clock_rewind():
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "u.db")
        policy = dict(daily_entertainment_limit_minutes=60, curfew_enabled=False)

        a = OGKAgentOrchestrator(db_path=db, tracker=FakeTracker(make_window("chrome.exe", AppCategory.UNCLASSIFIED)),
                                 enable_websocket=False)
        a.policy_model.curfew_enabled = False
        a.screen_time_manager.tick(100)
        a.screen_time_manager.grant_extension(15)
        a.stop()  # lưu bộ đếm

        b = OGKAgentOrchestrator(db_path=db, tracker=FakeTracker(), enable_websocket=False)
        assert b.screen_time_manager.entertainment_seconds_used == 100, "Quota phải còn nguyên sau khi khởi động lại"
        assert b.screen_time_manager.extra_minutes_granted == 15
        assert "chrome.exe" in b.screen_time_manager.app_usage_seconds
        b.stop()

        # Sang ngày khác: bắt đầu lại từ 0
        mgr = ScreenTimeManager(policy=ScreenTimePolicy(**policy), tracker=FakeTracker())
        state = {"date": "2000-01-01", "entertainment_seconds_used": 999.0, "last_trusted_ts": 0}
        assert mgr.restore_state(state) is False and mgr.entertainment_seconds_used == 0

        # Trẻ lùi đồng hồ rồi khởi động lại: mốc tin cậy KHÔNG bị lùi, quota không reset, có sự kiện
        src = ScreenTimeManager(policy=ScreenTimePolicy(**policy), tracker=FakeTracker())
        src.entertainment_seconds_used = 1234.0
        state = src.export_state()
        future = time.time() + 600  # lần trước đã chạy tới "10 phút nữa"; giờ hệ thống hiện thấp hơn
        state["last_trusted_ts"] = future
        state["date"] = _dt.datetime.fromtimestamp(future).date().isoformat()
        actions: List[str] = []
        fresh = ScreenTimeManager(policy=ScreenTimePolicy(**policy), tracker=FakeTracker(),
                                  on_action=lambda act, app, reason: actions.append(act))
        assert fresh.restore_state(state) is True
        assert fresh.clock_tampering_detected is True and "CLOCK_TAMPERED" in actions
        assert fresh.get_trusted_timestamp() >= future - 1, "Đồng hồ tin cậy không được lùi"
        assert fresh.entertainment_seconds_used == 1234.0, "Quota không được reset khi lùi giờ"
        assert any(e.subject == "clock_tamper_detected" for e in fresh.telemetry_events)

        # Bình thường (giờ hệ thống >= mốc cũ, kể cả máy tắt qua đêm) thì KHÔNG báo gian lận
        normal = ScreenTimeManager(policy=ScreenTimePolicy(**policy), tracker=FakeTracker())
        ok_state = src.export_state()
        ok_state["last_trusted_ts"] = time.time() - 8 * 3600
        ok_state["date"] = normal._get_today_str()
        assert normal.restore_state(ok_state) is True and normal.clock_tampering_detected is False


# ------------------------------------------------------------------------------
# AG-12: hết hạn khi mất kết nối được áp dụng KHI ĐANG CHẠY và tự khôi phục khi có mạng
# ------------------------------------------------------------------------------
def _mock_with_policy_route() -> MockServer:
    mock = MockServer()
    orig = mock.request

    # phản hồi riêng cho GET policy: chính sách đã ký
    class _R:
        def __init__(self, body):
            self.status_code, self._b = 200, body

        def json(self):
            return self._b

    def request2(method, url, json=None, headers=None):
        if url.split("?")[0].startswith("/api/v1/policy/"):
            return _R(mock.signed_policy(1))
        return orig(method, url, json=json, headers=headers)

    mock.request = request2
    return mock


def test_offline_expiry_applied_while_running_and_recovers_on_heartbeat():
    for mode, check in (("SAFE_EDUCATIONAL", lambda m: m.policy.weekday_limit_minutes <= 30),
                        ("FAIL_CLOSED", lambda m: m.policy.weekday_limit_minutes == 0),
                        ("FAIL_OPEN", lambda m: m.policy.weekday_limit_minutes == 1440 and m.policy.curfew_enabled is False)):
        with tempfile.TemporaryDirectory() as tmp:
            mock = _mock_with_policy_route()
            agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "o.db"), custom_transport=mock, tracker=FakeTracker(),
                                         offline_expiry_days=7, expiry_mode=mode)
            agent.sync_client.pair_device("OGK12345", "pc")
            assert agent.screen_time_manager.policy.weekday_limit_minutes == 60
            assert agent._check_offline_expiry() is False

            # 10 ngày không liên lạc được với server
            agent.cache.touch_last_synced(int(time.time()) - 10 * 86400)
            assert agent._check_offline_expiry() is True
            assert agent._offline_expiry_applied is True
            assert check(agent.screen_time_manager), f"[{mode}] hạn mức phải đổi theo chế độ hết hạn khi đang chạy"
            assert agent.get_live_agent_status()["offline_expired"] is True
            assert any(n["category"] == "OFFLINE_EXPIRED_NT4" for n in agent.tray_ui.notifications_history)

            # Có mạng lại: heartbeat thành công -> mốc kết nối được làm mới và chính sách thật được áp dụng lại
            assert agent.sync_client.send_heartbeat() is not None
            assert agent._offline_expiry_applied is False
            assert agent.screen_time_manager.policy.weekday_limit_minutes == 60, f"[{mode}] phải trả về chính sách của phụ huynh"
            assert agent._check_offline_expiry() is False
            agent.stop()


# ------------------------------------------------------------------------------
# AG-16: TLS thật (HTTPS và WSS) với xác thực chứng chỉ + ghim vân tay
# ------------------------------------------------------------------------------
def _make_self_signed_cert(tmp: str):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = _dt.datetime.now(_dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - _dt.timedelta(days=1)).not_valid_after(now + _dt.timedelta(days=2))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(_ipaddress.ip_address("127.0.0.1"))]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_path, key_path = os.path.join(tmp, "cert.pem"), os.path.join(tmp, "key.pem")
    with open(cert_path, "wb") as fh:
        fh.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as fh:
        fh.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    pin = _hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()
    return cert_path, key_path, pin


def test_tls_pinning_https_and_wss_on_the_real_connection():
    assert HAS_WEBSOCKETS
    with tempfile.TemporaryDirectory() as tmp:
        cert_path, key_path, pin = _make_self_signed_cert(tmp)
        server_ctx = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
        server_ctx.load_cert_chain(cert_path, key_path)

        hits: List[str] = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                body = json.dumps({"ok": True}).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

            def log_message(self, *a):
                pass

        https = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        https.socket = server_ctx.wrap_socket(https.socket, server_side=True)
        threading.Thread(target=https.serve_forever, daemon=True).start()
        port = https.server_address[1]
        cache = LocalAgentCache(db_path=os.path.join(tmp, "t.db"))

        def make(pin_value="", ca=None):
            return AgentSyncClient(server_url=f"https://127.0.0.1:{port}", cache=cache, pinned_cert_sha256=pin_value,
                                   ca_file=ca, enable_websocket=False)

        try:
            # 1. Ghim đúng vân tay -> thành công
            assert make(pin)._request_json("GET", "/x") == (200, {"ok": True})
            assert hits == ["/x"]
            # 2. Ghim SAI -> từ chối, và KHÔNG gửi yêu cầu nào tới máy chủ (kiểm tra trước khi gửi)
            try:
                make("00" * 32)._request_json("GET", "/must-not-arrive")
                assert False, "Phải ném CertificatePinningError"
            except CertificatePinningError:
                pass
            assert hits == ["/x"], "Yêu cầu không được tới máy chủ khi vân tay sai"
            # 3. Không ghim, không CA: mặc định XÁC THỰC chứng chỉ -> chứng chỉ tự ký bị từ chối
            status, body = make()._request_json("GET", "/nope")
            assert status == 0 and "certificate" in json.dumps(body).lower(), body
            assert hits == ["/x"]
            # 4. Tin CA tự ký của phòng lab (có SAN) -> thành công, xác thực đầy đủ chuỗi + tên máy chủ
            assert make(ca=cert_path)._request_json("GET", "/ca") == (200, {"ok": True})
            # 5. Chế độ thử nghiệm tường minh vẫn tắt được xác thực
            old = os.environ.get("OGK_ALLOW_INSECURE_LAB")
            os.environ["OGK_ALLOW_INSECURE_LAB"] = "1"
            try:
                assert make()._request_json("GET", "/lab") == (200, {"ok": True})
            finally:
                if old is None:
                    os.environ.pop("OGK_ALLOW_INSECURE_LAB", None)
                else:
                    os.environ["OGK_ALLOW_INSECURE_LAB"] = old
        finally:
            https.shutdown()

        # ---- WSS: ghim đúng -> nhận lệnh; ghim sai -> KHÔNG bao giờ gửi bắt tay (token không rò)
        from websockets.sync.server import serve

        ws_paths: List[str] = []

        def ws_handler(ws):
            ws_paths.append(ws.request.path)
            ws.send(json.dumps({"command_id": "tls1", "type": "LOCK_NOW", "payload": {}}))
            try:
                ws.recv(timeout=3)
            except Exception:
                pass

        wss = serve(ws_handler, "127.0.0.1", 0, ssl=server_ctx)
        threading.Thread(target=wss.serve_forever, daemon=True).start()
        wss_port = wss.socket.getsockname()[1]

        def ws_client(pin_value):
            sc = AgentSyncClient(server_url=f"https://127.0.0.1:{wss_port}", cache=cache, pinned_cert_sha256=pin_value,
                                 enable_websocket=False)
            got: List[Dict[str, Any]] = []
            return DeviceWebSocketClient(
                server_url=f"https://127.0.0.1:{wss_port}", get_credentials=lambda: {"device_id": "dev_tls"},
                get_token=lambda: "SECRET-TOKEN", on_message=got.append, socket_factory=sc._open_tls_socket, max_backoff=1.0,
            ), got

        try:
            bad, got_bad = ws_client("11" * 32)
            bad.start()
            time.sleep(2.5)
            bad.stop()
            assert got_bad == [] and ws_paths == [], "Ghim sai: không được kết nối WebSocket / gửi token"

            good, got_good = ws_client(pin)
            good.start()
            assert wait_until(lambda: len(got_good) >= 1, 12.0), "Ghim đúng: phải nhận lệnh qua wss"
            good.stop()
            assert ws_paths and ws_paths[0] == "/ws/device/dev_tls", "Token không được nằm trong URL"
        finally:
            wss.shutdown()


# ------------------------------------------------------------------------------
# AG-17: khóa mã hóa cục bộ ngẫu nhiên + DPAPI, tương thích dữ liệu cũ
# ------------------------------------------------------------------------------
def test_storage_key_is_random_dpapi_wrapped_and_legacy_data_still_readable():
    with tempfile.TemporaryDirectory() as tmp:
        key_path = os.path.join(tmp, "ogk_storage.key")
        os.environ.pop("OGK_AGENT_STORAGE_KEY", None)
        p1 = LocalSecretProtector(key_path=key_path)
        legacy = LocalSecretProtector()  # không key_path -> khóa suy ra cũ
        assert p1._aes_key != legacy._aes_key, "Khóa mới không được suy ra từ tên máy"
        assert os.path.isfile(key_path)
        with open(key_path, "rb") as fh:
            head = fh.read(40)
        if sys.platform == "win32":
            assert head.startswith(b"OGKKEY1:dpapi:"), "Khóa phải được bọc bằng DPAPI (phạm vi máy)"
            with open(key_path, "rb") as fh:
                assert p1._aes_key.hex().encode() not in fh.read(), "Không được lưu khóa dạng thường"

        token = p1.encrypt("refresh-token-xyz")
        assert token.startswith("aesgcm:") and "refresh-token-xyz" not in token
        assert LocalSecretProtector(key_path=key_path).decrypt(token) == "refresh-token-xyz", "Khởi động lại vẫn giải mã được"
        assert p1.encrypt("x") != p1.encrypt("x"), "Mỗi lần mã hóa phải có nonce khác nhau"

        old_token = legacy.encrypt("du-lieu-cu")
        assert p1.decrypt(old_token) == "du-lieu-cu", "Dữ liệu mã hóa bằng khóa cũ vẫn đọc được (di chuyển)"

        # Không còn nhánh mã hóa tự chế: thiếu cả cryptography lẫn DPAPI thì báo lỗi rõ ràng
        saved = (_cache_module.HAS_AESGCM, _cache_module._dpapi_protect)
        try:
            _cache_module.HAS_AESGCM = False
            _cache_module._dpapi_protect = lambda raw, machine_scope=False: None
            try:
                p1.encrypt("abc")
                assert False, "Phải báo lỗi thay vì dùng mã hóa tự chế"
            except RuntimeError as exc:
                assert "cryptography" in str(exc)
        finally:
            _cache_module.HAS_AESGCM, _cache_module._dpapi_protect = saved

        # Tích hợp: CSDL đệm lưu token mã hóa bằng khóa mới
        cache = LocalAgentCache(db_path=os.path.join(tmp, "c.db"))
        cache.save_device_credentials(device_id="d", child_id=1, device_name="pc", access_token="AT-123",
                                      refresh_token="RT-456", hmac_secret="HS-789")
        assert cache.load_device_credentials()["refresh_token"] == "RT-456"
        with open(os.path.join(tmp, "c.db"), "rb") as fh:
            raw = fh.read()
        assert b"RT-456" not in raw and b"HS-789" not in raw
        assert os.path.isfile(os.path.join(tmp, "ogk_storage.key"))


# ------------------------------------------------------------------------------
# AG-18: ACL chặt
# ------------------------------------------------------------------------------
def test_strict_acl_builds_correct_icacls_commands():
    if sys.platform != "win32":
        return
    recorded: List[List[str]] = []

    class _Done:
        returncode = 0

    saved = _acl_module.subprocess.run
    _acl_module.subprocess.run = lambda cmd, **kw: recorded.append(list(cmd)) or _Done()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pub = os.path.join(tmp, "public")
            assert enforce_directory_acl_windows(tmp, strict=True, public_subdir=pub) is True
            strict_cmds = list(recorded)
            recorded.clear()
            assert enforce_directory_acl_windows(tmp, strict=False, public_subdir=pub) is True
            lax_cmds = list(recorded)
    finally:
        _acl_module.subprocess.run = saved

    first = strict_cmds[0]
    assert "/inheritance:r" in first and "/T" not in first, "Gỡ kế thừa chỉ trên thư mục, không đệ quy"
    assert "/reset" in strict_cmds[1] and "/T" in strict_cmds[1], "Tệp bên trong phải kế thừa lại quyền của thư mục"
    assert "*S-1-5-18:(OI)(CI)F" in first and "*S-1-5-32-544:(OI)(CI)F" in first, "SYSTEM + Administrators (theo SID)"
    assert not any("S-1-5-32-545" in a and "F" == a[-1] for a in first), "Nhóm Users không được Full"
    assert any("*S-1-5-32-545:(OI)(CI)RX" in a for a in strict_cmds[2]) and strict_cmds[2][1].endswith("public"), \
        "Chỉ thư mục public được cấp Users:ReadExecute"
    assert len(lax_cmds) == 1 and "/inheritance:r" not in lax_cmds[0], "Chế độ không strict không gỡ kế thừa"


def test_strict_acl_keeps_existing_files_accessible():
    """Chạy icacls THẬT: sau khi siết quyền (2 lần), tệp có sẵn vẫn phải còn quyền cho SYSTEM."""
    if sys.platform != "win32":
        return
    with tempfile.TemporaryDirectory() as tmp:
        data = os.path.join(tmp, "data")
        pub = os.path.join(data, "public")
        os.makedirs(pub)
        files = [os.path.join(data, "ogk_agent_cache.db"), os.path.join(pub, "ipc.json")]
        for path in files:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("x")
        dump = os.path.join(tmp, "acl.txt")
        try:
            for _ in range(2):
                assert enforce_directory_acl_windows(data, strict=True, public_subdir=pub) is True
                for path in files:
                    subprocess.run(["icacls", path, "/save", dump], check=True, capture_output=True)
                    with open(dump, encoding="utf-16-le") as fh:
                        sddl = fh.read()
                    assert ";SY)" in sddl, f"SYSTEM mất quyền trên {os.path.basename(path)}: {sddl!r}"
        finally:  # chủ sở hữu trả lại quyền kế thừa để xóa được thư mục tạm
            subprocess.run(["icacls", data, "/reset", "/T", "/C", "/Q"], capture_output=True)


# ------------------------------------------------------------------------------
# AG-20: không còn phân loại theo tiêu đề cửa sổ
# ------------------------------------------------------------------------------
def test_classifier_ignores_window_title():
    c = AppClassifier()
    assert not hasattr(c, "study_title_keywords") and not hasattr(c, "entertainment_title_keywords")
    assert c.classify("chrome.exe", window_title="youtube - phim hoat hinh") == AppCategory.UNCLASSIFIED
    assert c.classify("chrome.exe", window_title="khan academy") == AppCategory.UNCLASSIFIED


# ------------------------------------------------------------------------------
# AG-22: bộ giám sát chạy agent trong phiên người dùng
# ------------------------------------------------------------------------------
class FakeSessionApi:
    def __init__(self):
        self.session: Any = 1
        self.alive = True
        self.fail_launch = False
        self.launched: List[Any] = []
        self.terminated: List[Any] = []

    def active_session_id(self):
        if isinstance(self.session, Exception):
            raise self.session
        return self.session

    def launch_in_session(self, session_id, command_line, cwd):
        if self.fail_launch:
            raise OSError("không đủ đặc quyền")
        handle = f"h{len(self.launched) + 1}"
        self.launched.append((session_id, command_line, cwd, handle))
        self.alive = True
        return handle, 1000 + len(self.launched)

    def is_alive(self, handle):
        return self.alive

    def terminate(self, handle):
        self.terminated.append(handle)


def test_session_launcher_keeps_agent_running_in_active_session():
    api = FakeSessionApi()
    events: List[str] = []
    ln = svc.SessionProcessLauncher("agent.exe --run", "C:/agent", api=api, on_up=lambda: events.append("up"),
                                    on_down=lambda: events.append("down"))

    api.session = svc.NO_ACTIVE_SESSION
    assert ln.ensure_running() == "no_session" and ln.launch_count == 0 and events == []

    api.session = 1
    assert ln.ensure_running() == "started" and events == ["up"]
    assert api.launched[0][:3] == (1, "agent.exe --run", "C:/agent")
    assert ln.ensure_running() == "running" and ln.launch_count == 1, "Còn sống thì không chạy lại"

    api.alive = False  # tiến trình bị kết thúc/crash -> chạy lại
    assert ln.ensure_running() == "started" and ln.launch_count == 2 and "h1" in api.terminated

    api.session = 2  # người khác đăng nhập / chuyển phiên -> chuyển agent sang phiên mới
    assert ln.ensure_running() == "started" and api.launched[-1][0] == 2 and ln.launch_count == 3

    api.session = svc.NO_ACTIVE_SESSION  # đăng xuất hết -> dừng agent, báo "down" (dịch vụ trả DNS về DHCP)
    assert ln.ensure_running() == "no_session" and events == ["up", "down"]

    api.session = 1
    api.fail_launch = True  # thiếu đặc quyền: không crash, báo lỗi và tiếp tục thử ở chu kỳ sau
    assert ln.ensure_running() == "error"
    api.fail_launch = False
    assert ln.ensure_running() == "started" and events[-1] == "up"

    api.session = OSError("WTS lỗi")
    assert ln.ensure_running() == "error"
    api.session = 1
    ln.stop()
    assert events[-1] == "down" and api.terminated[-1].startswith("h")


def test_session_launcher_real_win32_api_is_safe_without_system_privilege():
    """Với tài khoản thường, gọi Win32 thật phải thất bại ÊM (trạng thái 'error'), không ném ngoại lệ, không để lại tiến trình."""
    if sys.platform != "win32":
        return
    api = svc.Win32SessionApi()
    sid = api.active_session_id()
    assert isinstance(sid, int)
    ln = svc.SessionProcessLauncher("cmd.exe /c exit 0", AGENT_DIR, api=api)
    state = ln.ensure_running()
    assert state in ("error", "started", "no_session"), state
    ln.stop()


def test_service_command_line_and_cli_helpers():
    cmd = svc.build_session_agent_command()
    for token in ("service.py", "--run", "--enforce", "--user-session", "--strict-acl", "--dns-port 53"):
        assert token in cmd, token
    if sys.platform == "win32":
        pyw = svc.find_pythonw()
        assert pyw.lower().endswith("pythonw.exe"), pyw
    assert svc.OGKWindowsService is not None or sys.platform != "win32"


def test_d2_block_doh_reaches_service_command_and_service_removes_rules_on_down():
    from agent_core import session_launcher as sl
    from agent_core import windows_service as ws

    old = os.environ.pop("OGK_BLOCK_DOH", None)
    removed: List[int] = []

    class FakeFw:
        def remove(self):
            removed.append(1)
            return True

    class BrokenFw:
        def remove(self):
            raise RuntimeError("Access denied")

    try:
        # Mặc định tắt: không có --block-doh, dịch vụ không đụng tường lửa
        assert "--block-doh" not in sl.build_session_agent_command()
        assert ws.remove_doh_rules_if_enabled(FakeFw) is True and removed == []

        # install_service.ps1 -BlockDoh đặt OGK_BLOCK_DOH=1
        os.environ["OGK_BLOCK_DOH"] = "1"
        cmd = sl.build_session_agent_command(["--verbose"])
        assert "--block-doh" in cmd and cmd.rstrip().endswith("--verbose")
        assert ws.remove_doh_rules_if_enabled(FakeFw) is True and removed == [1]
        # Gỡ luật lỗi không được làm hỏng việc dừng dịch vụ
        assert ws.remove_doh_rules_if_enabled(BrokenFw) is False

        os.environ["OGK_BLOCK_DOH"] = "0"
        assert "--block-doh" not in sl.build_session_agent_command()
    finally:
        os.environ.pop("OGK_BLOCK_DOH", None)
        if old is not None:
            os.environ["OGK_BLOCK_DOH"] = old


# ------------------------------------------------------------------------------
# AG-10: block server + đặt/khôi phục DNS card mạng (dùng đối tượng giả, không đổi DNS thật)
# ------------------------------------------------------------------------------
def test_orchestrator_starts_block_server_and_restores_dns_on_stop():
    with tempfile.TemporaryDirectory() as tmp:
        calls: List[Any] = []
        import agent_core.orchestrator as orch_module
        saved = (orch_module.set_dns_to_localhost_all, orch_module.restore_dns_all)
        orch_module.set_dns_to_localhost_all = lambda: calls.append("set") or ["Wi-Fi", "Ethernet"]
        orch_module.restore_dns_all = lambda adapters: calls.append(("restore", list(adapters)))
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "b.db"), dns_port=_free_port(), tracker=FakeTracker(),
                                     enable_websocket=False, start_block_server=True, block_server_port=0,
                                     manage_dns_adapters=True, publish_ipc_endpoint=True)
        try:
            agent.start(start_dns_socket=True, start_background_heartbeat=False, start_tick_loop=False)
            assert agent._block_httpd is not None, "Trang giải thích chặn phải chạy cùng service (AG-10)"
            bport = agent._block_httpd.server_address[1]
            conn = http.client.HTTPConnection("127.0.0.1", bport, timeout=3)
            conn.request("GET", "/", headers={"Host": "betting-sim-01.example.com"})
            assert conn.getresponse().status == 200
            conn.close()

            assert calls == [], "Cổng DNS không phải 53 thì không được đổi DNS card mạng"
            agent.dns_server.listen_port = 53  # giả lập đã nghe cổng 53
            agent._configure_dns_adapters()
            assert calls == ["set"] and agent._adapters_changed == ["Wi-Fi", "Ethernet"]

            ipc_json = os.path.join(tmp, "public", "ipc.json")
            assert os.path.isfile(ipc_json), "ipc.json phải nằm trong thư mục public"
            info = json.load(open(ipc_json, encoding="utf-8"))
            assert info["port"] == agent.ipc_server.port and info["token"] == agent.ipc_server.ipc_token
        finally:
            agent.stop()
            orch_module.set_dns_to_localhost_all, orch_module.restore_dns_all = saved
        assert calls[-1] == ("restore", ["Wi-Fi", "Ethernet"]), "stop() phải trả DNS về như cũ"
        assert not os.path.exists(os.path.join(tmp, "public", "ipc.json")), "ipc.json phải được xóa khi dừng"


def test_nt3_parent_reply_updates_request_history_and_ipc():
    """NT3: phụ huynh duyệt/từ chối -> trạng thái + lời nhắn hiện qua GET /ipc/requests (không còn luôn 'Đang chờ')."""
    with tempfile.TemporaryDirectory() as tmp:
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "r.db"), tracker=FakeTracker(), enable_websocket=False,
                                     lock_fn=lambda: True)
        cache = agent.cache
        cache.save_device_credentials(device_id="dev_n3", child_id=3, device_name="pc", access_token="a",
                                      refresh_token="r", hmac_secret="s")
        r1 = cache.enqueue_unlock_request("TIME_EXTENSION", "15", "Con làm bài")
        r2 = cache.enqueue_unlock_request("TIME_EXTENSION", "10", "Thêm chút nữa")
        r3 = cache.enqueue_unlock_request("UNBLOCK_DOMAIN", "https://www.khanacademy.org/x", "Học toán")
        cache.mark_request_synced(r1["local_id"], 101)
        cache.mark_request_synced(r2["local_id"], 102)
        cache.mark_request_synced(r3["local_id"], 103)
        assert all(r["status"] == "PENDING" for r in cache.list_requests())

        sc = agent.sync_client
        sc.handle_remote_command({"command_id": "n3a", "type": "ADD_TIME",
                                  "payload": {"minutes": 15, "request_id": 101, "parent_note": "Làm bài đi con"}})
        sc.handle_remote_command({"command_id": "n3b", "type": "REQUEST_REJECTED",
                                  "payload": {"request_id": 102, "parent_note": "Đủ giờ hôm nay rồi"}})
        # Duyệt mở web: server chỉ gửi SYNC_POLICY kèm domain (không có request_id)
        sc.fetch_and_apply_latest_policy = lambda: None
        sc.fetch_and_cache_audit_logs = lambda: None
        sc.handle_remote_command({"command_id": "n3c", "type": "SYNC_POLICY",
                                  "payload": {"reason": "UNBLOCK_DOMAIN_APPROVED", "domain": "khanacademy.org",
                                              "parent_note": "Ok"}})
        by_id = {r["id"]: r for r in cache.list_requests()}
        assert by_id[r1["local_id"]]["status"] == "APPROVED" and by_id[r1["local_id"]]["parent_note"] == "Làm bài đi con"
        assert by_id[r2["local_id"]]["status"] == "REJECTED" and by_id[r2["local_id"]]["parent_note"] == "Đủ giờ hôm nay rồi"
        assert by_id[r3["local_id"]]["status"] == "APPROVED"

        # Duyệt lần 2 cùng request_id không ghi đè kết quả cũ
        sc.handle_remote_command({"command_id": "n3d", "type": "REQUEST_REJECTED",
                                  "payload": {"request_id": 101, "parent_note": "đổi ý"}})
        assert {r["id"]: r for r in cache.list_requests()}[r1["local_id"]]["status"] == "APPROVED"

        agent.ipc_server.port = 0
        port = agent.ipc_server.start()
        try:
            client = LocalIPCClient(port=port, ipc_token=agent.ipc_server.ipc_token)
            items = client.get_requests()
            assert len(items) == 3 and {i["status"] for i in items} == {"APPROVED", "REJECTED"}
            from tray_ui.child_view import map_agent_requests

            rows = map_agent_requests(items)
            rej = [r for r in rows if r["status"] == "REJECTED"][0]
            assert rej["parentReply"] == "Đủ giờ hôm nay rồi"
        finally:
            agent.ipc_server.stop()


def test_nt3_old_database_is_migrated_and_submit_in_background_returns_fast():
    import sqlite3
    from local_cache.cache_manager import LocalAgentCache

    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "old.db")
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE offline_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT NOT NULL, "
                     "child_id INTEGER NOT NULL, request_type TEXT NOT NULL, subject TEXT NOT NULL, reason TEXT NOT NULL, "
                     "created_ts INTEGER NOT NULL, synced INTEGER NOT NULL DEFAULT 0);")
        conn.execute("INSERT INTO offline_requests (device_id, child_id, request_type, subject, reason, created_ts) "
                     "VALUES ('d', 1, 'TIME_EXTENSION', '15', 'x', 1);")
        conn.commit()
        conn.close()
        cache = LocalAgentCache(db_path=db)
        rows = cache.list_requests()
        assert rows and rows[0]["status"] == "PENDING" and rows[0]["parent_note"] == ""

    # Gửi nền: server chậm không làm nút bấm đứng hình; yêu cầu vẫn nằm trong hàng đợi cục bộ
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "b.db"), tracker=FakeTracker(), enable_websocket=False,
                                     lock_fn=lambda: True)
        agent.cache.save_device_credentials(device_id="dev_b", child_id=2, device_name="pc", access_token="a",
                                            refresh_token="r", hmac_secret="s")
        gate = threading.Event()
        sent: List[Dict[str, Any]] = []

        def slow_request(method, path, payload=None, headers=None, **kw):
            gate.wait(3.0)
            if path == "/api/v1/requests":
                sent.append(payload)
                return 201, {"id": 555}
            return 200, {}

        agent.sync_client._request_json = slow_request
        agent.sync_client.get_valid_auth_headers = lambda: {}
        t0 = time.time()
        res = agent._handle_ipc_child_request("TIME_EXTENSION", "15", "Con xin")
        assert time.time() - t0 < 0.5, "Gửi nền: nút bấm phải trả về ngay dù server chậm"
        assert res["subject"] == "15" and agent.cache.list_requests()[0]["synced"] == 0
        gate.set()
        assert wait_until(lambda: agent.cache.list_requests()[0]["synced"] == 1), "Luồng nền phải gửi xong"
        assert sent and agent.cache.list_requests()[0]["server_id"] == 555


def test_nt4_notification_watcher_shows_startup_and_new_blocks_once():
    from tray_ui.child_view import NotificationWatcher

    class FakeClient:
        def __init__(self):
            self.items: List[Dict[str, Any]] = []

        def get_notifications(self, since=0):
            return [dict(i) for i in self.items if i["ts"] > since]

    c = FakeClient()
    c.items = [
        {"ts": 100, "title": "old", "message": "cũ", "category": "QUOTA_WARNING_NT1"},
        {"ts": 101, "title": "start", "message": "khởi động", "category": "STARTUP_NT1"},
    ]
    w = NotificationWatcher(front_cooldown_sec=20)
    first = w.poll(c, now=1000.0)
    assert [n["category"] for n in first] == ["STARTUP_NT1"] and not first[0]["front"], "Lần đầu: chỉ báo khởi động"
    assert w.poll(c, now=1001.0) == [], "Không báo lại thông báo đã thấy"

    c.items.append({"ts": 102, "title": "chặn", "message": "lý do", "category": "EXPLAINABLE_BLOCK_NT4"})
    c.items.append({"ts": 102, "title": "chặn 2", "message": "lý do", "category": "EXPLAINABLE_BLOCK_NT4"})
    got = w.poll(c, now=1002.0)
    assert len(got) == 2, "Hai thông báo cùng giây đều phải hiện"
    assert got[0]["front"] and got[1]["front"], "Chặn (NT4) phải đưa cửa sổ lên"

    c.items.append({"ts": 103, "title": "chặn 3", "message": "x", "category": "EXPLAINABLE_BLOCK_NT4"})
    got = w.poll(c, now=1003.0)
    assert len(got) == 1 and not got[0]["front"], "Trong thời gian nghỉ 20 giây chỉ toast, không giật cửa sổ"
    assert w.poll(None) == []


def test_f3_event_schema_exactly_7_fields_and_9_types_everywhere():
    """4.8: lược đồ sự kiện chỉ 7 trường + idempotency_key, đúng 9 loại; mọi chỗ phát sự kiện dùng loại hợp lệ."""
    import ast
    import dataclasses
    import glob
    from local_cache.cache_manager import VALID_F3_EVENT_TYPES
    from process_monitor.models import EventType, TelemetryEvent

    seven = ["ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"]
    assert [f.name for f in dataclasses.fields(TelemetryEvent)] == seven
    nine = {"app_start", "app_stop", "domain_query", "blocked_app", "blocked_domain",
            "quota_warning", "locked", "unlock_request", "override_granted"}
    assert {e.value for e in EventType} == nine and set(VALID_F3_EVENT_TYPES) == nine

    # Quét mã: mọi lời gọi truyền loại sự kiện bằng chuỗi cố định phải thuộc 9 loại
    emitted = set()
    for path in glob.glob(os.path.join(AGENT_DIR, "**", "*.py"), recursive=True):
        if (os.sep + ".venv" + os.sep) in path or os.path.basename(path).startswith("test_"):
            continue
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            lit = None
            if name == "enqueue_f3_event":
                kw = {k.arg: k.value for k in node.keywords}
                lit = kw.get("event_type") or (node.args[0] if node.args else None)
            elif name == "put" and isinstance(node.func, ast.Attribute) and "event_writer" in ast.dump(node.func.value):
                lit = node.args[0] if node.args else None
            if isinstance(lit, ast.Constant) and isinstance(lit.value, str):
                emitted.add(lit.value)
    assert emitted and emitted <= nine, f"Loại sự kiện ngoài 9 giá trị chuẩn: {emitted - nine}"

    # Chạy thật: sự kiện trong SQLite chỉ có 8 khóa (7 trường F3 + idempotency_key) và subject sạch
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "s.db"), tracker=FakeTracker(), enable_websocket=False,
                                     lock_fn=lambda: True)
        agent.cache.save_device_credentials(device_id="dev_s", child_id=5, device_name="pc", access_token="a",
                                            refresh_token="r", hmac_secret="s")
        for et in sorted(nine):
            agent.cache.enqueue_f3_event(et, "Chrome.exe" if "app" in et else "https://www.Example.com/a?q=1", 3, "p1")
        events = agent.cache.get_unsynced_events(100)
        assert len(events) == 9
        for ev in events:
            assert set(ev) == set(seven) | {"idempotency_key"}, set(ev)
            assert "/" not in ev["subject"] and "?" not in ev["subject"] and "http" not in ev["subject"], ev["subject"]
        try:
            agent.cache.enqueue_f3_event("screenshot", "x", 0, "p1")
            raise AssertionError("Loại sự kiện ngoài 9 giá trị phải bị từ chối")
        except ValueError:
            pass


def _write_fake_exe(path: str, content: bytes) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(content)
    return path


def test_d1_name_only_block_learns_hash_so_renamed_copy_stays_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        clf = AppClassifier()
        clf._system_root = os.path.normcase(os.path.join(tmp, "Windows"))
        clf.replace_policy_rules([{"process_name": "game.exe", "sha256": "", "action": "BLOCK", "category": "GAMES"}])
        game = _write_fake_exe(os.path.join(tmp, "Games", "game.exe"), b"MZ-fake-game-binary-v1")
        renamed = _write_fake_exe(os.path.join(tmp, "Desktop", "baitap.exe"), b"MZ-fake-game-binary-v1")
        other = _write_fake_exe(os.path.join(tmp, "Desktop", "other.exe"), b"MZ-another-program")

        # Trước khi game.exe chạy lần nào theo tên thật, bản đổi tên chưa bị nhận ra (giới hạn đã biết)
        assert clf.is_app_blocked("baitap.exe", exe_path=renamed)[0] is False
        # Chạy theo tên thật -> chặn theo tên và ghi nhớ mã băm
        assert clf.is_app_blocked("game.exe", exe_path=game)[0] is True
        assert len(clf.learned_block_hashes) == 1
        blocked, canonical, reason = clf.is_app_blocked("baitap.exe", exe_path=renamed)
        assert blocked is True and canonical == "game.exe" and "đổi tên" in reason
        assert clf.is_app_blocked("other.exe", exe_path=other)[0] is False, "Tệp khác không bị chặn nhầm"

        # Phụ huynh gỡ luật -> mã băm đã ghi nhớ hết tác dụng; chặn lại -> có tác dụng trở lại
        clf.replace_policy_rules([])
        assert clf.is_app_blocked("baitap.exe", exe_path=renamed)[0] is False
        clf.replace_policy_rules([{"process_name": "game.exe", "sha256": "", "action": "BLOCK", "category": "GAMES"}])
        assert clf.is_app_blocked("baitap.exe", exe_path=renamed)[0] is True

        # Luật mã băm của phụ huynh (cho phép) thắng mã băm tự ghi nhớ
        digest = clf.compute_file_sha256(renamed)
        clf.register_app_hash(digest, "baitap.exe", AppCategory.STUDY, is_blocked=False)
        assert clf.is_app_blocked("baitap.exe", exe_path=renamed)[0] is False


def test_d1_windows_binaries_are_never_learned_or_blocked_by_learned_hash():
    with tempfile.TemporaryDirectory() as tmp:
        clf = AppClassifier()
        clf._system_root = os.path.normcase(os.path.join(tmp, "Windows"))
        clf.replace_policy_rules([{"process_name": "game.exe", "sha256": "", "action": "BLOCK", "category": "GAMES"}])
        # Trẻ chép notepad của Windows, đổi tên thành game.exe và chạy: bị chặn theo tên nhưng KHÔNG ghi nhớ
        sys_notepad = _write_fake_exe(os.path.join(tmp, "Windows", "System32", "notepad.exe"), b"MZ-notepad")
        copy_as_game = _write_fake_exe(os.path.join(tmp, "Desktop", "game.exe"), b"MZ-notepad")
        assert clf.is_app_blocked("game.exe", exe_path=copy_as_game)[0] is True
        assert clf.learned_block_hashes, "Bản sao nằm ngoài thư mục Windows vẫn được ghi nhớ"
        # ...nhưng notepad thật trong thư mục Windows không bao giờ bị chặn vì mã băm tự ghi nhớ
        assert clf.is_app_blocked("notepad.exe", exe_path=sys_notepad)[0] is False
        # Tệp nằm trong thư mục Windows mang tên bị chặn: chặn theo tên, không ghi nhớ
        clf2 = AppClassifier()
        clf2._system_root = clf._system_root
        clf2.replace_policy_rules([{"process_name": "game.exe", "sha256": "", "action": "BLOCK", "category": "GAMES"}])
        in_windows = _write_fake_exe(os.path.join(tmp, "Windows", "game.exe"), b"MZ-x")
        assert clf2.is_app_blocked("game.exe", exe_path=in_windows)[0] is True
        assert clf2.learned_block_hashes == {}


def test_d1_learned_hashes_survive_agent_restart():
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "agent.db")
        rule = [{"process_name": "game.exe", "sha256": "", "action": "BLOCK", "category": "GAMES"}]
        game = _write_fake_exe(os.path.join(tmp, "Games", "game.exe"), b"MZ-game-for-restart")
        renamed = _write_fake_exe(os.path.join(tmp, "Desktop", "toan.exe"), b"MZ-game-for-restart")

        agent = OGKAgentOrchestrator(db_path=db)
        agent.classifier.replace_policy_rules(rule)
        assert agent.classifier.is_app_blocked("game.exe", exe_path=game)[0] is True
        agent.event_writer.stop(flush=True)

        agent2 = OGKAgentOrchestrator(db_path=db)
        agent2.classifier.replace_policy_rules(rule)
        blocked, canonical, _ = agent2.classifier.is_app_blocked("toan.exe", exe_path=renamed)
        assert blocked is True and canonical == "game.exe"
        agent2.event_writer.stop(flush=True)


# ==============================================================================
# QA vòng 1 (01/12): các lỗi tìm được khi đối chiếu báo cáo với code
# ==============================================================================
def test_qa1_grace_is_paused_not_reset_when_child_switches_to_study_app():
    """Trước đây: hết giờ -> ân hạn; chuyển sang notepad vài giây rồi quay lại thì ân hạn về lại 60 giây, lặp mãi không khóa."""
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=60, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)  # hết hạn mức -> bắt đầu ân hạn
    assert mgr.active_grace_remaining_seconds == 60
    for _ in range(3):
        mgr.tick(15)  # dùng tiếp trình duyệt trong ân hạn
        tracker.window = make_window("notepad.exe", AppCategory.STUDY)
        mgr.tick(4)   # sang ứng dụng học tập: ân hạn TẠM DỪNG, không đặt lại
        assert mgr._grace_period_active is True, "Học tập không xóa được việc đã hết hạn mức"
        tracker.window = make_window("chrome.exe", AppCategory.UNCLASSIFIED)
    assert locks == [] and mgr.active_grace_remaining_seconds == 15, "Đã dùng 45 trong 60 giây ân hạn"
    mgr.tick(16)
    assert locks == [1], "Tổng cộng dùng quá 60 giây ân hạn trên trình duyệt: phải khóa máy"


def test_qa1_grace_still_resets_when_parent_grants_time_or_group_budget_is_raised():
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=60, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)
    tracker.window = make_window("notepad.exe", AppCategory.STUDY)
    mgr.grant_extension(10)
    mgr.tick(1)
    assert mgr._grace_period_active is False and locks == []

    # Ngân sách theo nhóm: chuyển sang học tập không đặt lại ân hạn của nhóm GAMES đã hết
    policy2 = ScreenTimePolicy(daily_entertainment_limit_minutes=120, grace_period_seconds=60, curfew_enabled=False,
                               app_budgets={"STUDY": None, "GAMES": 1})
    mgr2, tracker2, _ = make_manager(policy2, make_window("game.exe", AppCategory.GAMES))
    mgr2.tick(60)
    assert mgr2._grace_period_active is True
    tracker2.window = make_window("code.exe", AppCategory.STUDY)
    mgr2.tick(5)
    assert mgr2._grace_period_active is True, "GAMES vẫn hết ngân sách: ân hạn giữ nguyên"
    policy2.app_budgets["GAMES"] = 30  # phụ huynh nâng ngân sách
    mgr2.tick(1)
    assert mgr2._grace_period_active is False


def _classifier_with_fake_windows(tmp: str) -> AppClassifier:
    clf = AppClassifier()
    clf._system_root = os.path.normcase(os.path.join(tmp, "Windows"))
    clf._protected_dirs = (clf._system_root, os.path.normcase(os.path.join(tmp, "Program Files")))
    return clf


def test_qa1_blocked_game_renamed_to_system_name_is_still_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        clf = _classifier_with_fake_windows(tmp)
        game = _write_fake_exe(os.path.join(tmp, "Games", "roblox.exe"), b"MZ-roblox")
        digest = clf.compute_file_sha256(game)
        clf.replace_policy_rules([{"process_name": "roblox.exe", "sha256": digest, "action": "BLOCK", "category": "GAMES"}])
        for fake_name in ("svchost.exe", "explorer.exe"):
            fake = _write_fake_exe(os.path.join(tmp, "Users", "con", fake_name), b"MZ-roblox")
            blocked, canonical, _ = clf.is_app_blocked(fake_name, exe_path=fake)
            assert blocked is True and canonical == "roblox.exe", fake_name
        # Tiến trình hệ thống thật (trong thư mục Windows) vẫn không bao giờ bị chặn (NT6)
        real = _write_fake_exe(os.path.join(tmp, "Windows", "explorer.exe"), b"MZ-real-explorer")
        assert clf.is_app_blocked("explorer.exe", exe_path=real)[0] is False
        assert clf.classify("explorer.exe", exe_path=real) == AppCategory.SYSTEM


def test_qa1_game_renamed_to_study_or_system_name_still_counts_toward_quota():
    with tempfile.TemporaryDirectory() as tmp:
        clf = _classifier_with_fake_windows(tmp)
        # Luật mặc định của server: code.exe = học tập (theo tên, không có mã băm)
        clf.replace_policy_rules([{"process_name": "code.exe", "sha256": "", "action": "ALLOW", "category": "STUDY"}])
        for fake_name in ("code.exe", "notepad.exe", "winword.exe", "explorer.exe"):
            fake = _write_fake_exe(os.path.join(tmp, "Users", "con", "Desktop", fake_name), b"MZ-some-game")
            assert clf.classify(fake_name, exe_path=fake) == AppCategory.UNCLASSIFIED, (
                f"Trò chơi đổi tên thành {fake_name} ở thư mục của trẻ phải bị trừ giờ"
            )
        # Ứng dụng học tập cài trong Program Files vẫn là học tập
        real = _write_fake_exe(os.path.join(tmp, "Program Files", "Microsoft Office", "winword.exe"), b"MZ-word")
        assert clf.classify("winword.exe", exe_path=real) == AppCategory.STUDY
        # Không biết đường dẫn: giữ cách cũ (theo tên)
        assert clf.classify("code.exe") == AppCategory.STUDY


def test_qa1_real_windows_notepad_is_trusted_by_its_own_version_info():
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "notepad.exe")
    if sys.platform != "win32" or not os.path.isfile(path):
        return
    clf = AppClassifier()
    clf._protected_dirs = ()  # buộc phải dựa vào tên gốc ghi trong tệp
    assert clf.is_trusted_by_name("notepad.exe", path) is True
    assert clf.is_trusted_by_name("code.exe", path) is False, "notepad đổi tên thành code.exe không được tin"


def _post_unblock(port: int, headers: Dict[str, str], body: bytes = b'{"domain":"x","note":"con can hoc"}'):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("POST", "/api/request-unblock", body=body, headers=headers)
        resp = conn.getresponse()
        resp.read()
        return resp.status
    finally:
        conn.close()


def test_qa1_block_page_accepts_unblock_requests_only_from_itself():
    from dns_proxy.block_server import create_block_server

    received: List[tuple] = []
    httpd = create_block_server(port=0, rule_engine=PolicyRuleEngine(), on_unblock_callback=lambda d, n: received.append((d, n)))
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    blocked_host = "betting-sim-01.example.com"
    try:
        ok_headers = {"Host": blocked_host, "Origin": f"http://{blocked_host}", "Content-Type": "application/json"}
        # Trang lạ gọi thẳng 127.0.0.1, hoặc gọi tên miền bị chặn từ một trang khác
        assert _post_unblock(port, {**ok_headers, "Host": "127.0.0.1", "Origin": "http://evil.test"}) == 403
        assert _post_unblock(port, {**ok_headers, "Origin": "https://evil.test"}) == 403
        assert _post_unblock(port, {k: v for k, v in ok_headers.items() if k != "Origin"}) == 403
        # Gửi kiểu text/plain (không bị trình duyệt hỏi trước) bị từ chối
        assert _post_unblock(port, {**ok_headers, "Content-Type": "text/plain"}) == 403
        # Host không bị chặn (vd. tên miền kẻ xấu trỏ về 127.0.0.1) bị từ chối
        assert _post_unblock(port, {**ok_headers, "Host": "wikipedia.org", "Origin": "http://wikipedia.org"}) == 403
        # Thân quá lớn
        assert _post_unblock(port, ok_headers, body=b"{" + b" " * 5000 + b"}") == 413
        assert received == []

        # Chính trang giải thích gửi: tên miền lấy từ Host, không lấy từ thân yêu cầu
        assert _post_unblock(port, ok_headers, body=b'{"domain":"wikipedia.org","note":"con can hoc"}') == 200
        assert received == [("example.com", "con can hoc")]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_qa1_turning_off_inappropriate_also_turns_off_agent_only_legacy_keys():
    eng = PolicyRuleEngine()
    eng.apply_age_group_preset("6-11")
    assert eng.evaluate_domain("adult-sim-01.example.com")[0] == "BLOCKED"
    server_categories = {"education": False, "entertainment": False, "social": True, "games": True,
                         "inappropriate": False, "doh": True}
    eng.apply_active_categories(server_categories)
    assert eng.evaluate_domain("adult-sim-01.example.com")[0] == "ALLOW"
    assert eng.evaluate_domain("betting-sim-01.example.com")[0] == "ALLOW"
    eng.apply_active_categories({**server_categories, "inappropriate": True})
    assert eng.evaluate_domain("adult-sim-01.example.com")[0] == "BLOCKED"
    assert eng.evaluate_domain("betting-sim-01.example.com")[0] == "BLOCKED"

    # Đường xác minh chính sách có chữ ký (verify_and_update_policy) cũng làm y như vậy
    eng2 = PolicyRuleEngine()
    payload = {"version": 2, "policy_id": "p2", "active_categories": server_categories}
    assert eng2.verify_and_update_policy(payload, eng2.compute_policy_hmac(payload, "k"), "k") is True
    assert eng2.evaluate_domain("betting-sim-01.example.com")[0] == "ALLOW"


def test_qa1_grace_not_reset_when_curfew_ends_while_quota_is_still_used_up():
    """QA vòng 1 (Q12): hết giờ giới nghiêm lúc trẻ ở ứng dụng học tập không được trả lại 60 giây ân hạn khi hạn mức đã hết."""
    import datetime as _dt

    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=1, grace_period_seconds=60, curfew_enabled=False)
    mgr, tracker, locks = make_manager(policy, make_window("chrome.exe", AppCategory.UNCLASSIFIED))
    mgr.tick(60)                       # hết hạn mức -> ân hạn vì TIME_LIMIT_EXCEEDED
    mgr.tick(50)                       # còn 10 giây ân hạn
    curfew = {"on": True}
    mgr.is_curfew_active = lambda now=None: curfew["on"]  # giả lập: vừa vào giờ giới nghiêm
    mgr.tick(1)
    assert mgr._grace_reason == "CURFEW" and len(locks) == 1
    tracker.window = make_window("notepad.exe", AppCategory.STUDY)
    curfew["on"] = False               # hết giờ giới nghiêm khi đang ở ứng dụng học tập
    mgr.tick(2)
    assert mgr._grace_period_active is True, "Hạn mức vẫn hết: không được đặt lại ân hạn"
    tracker.window = make_window("chrome.exe", AppCategory.UNCLASSIFIED)
    mgr.tick(2)
    assert len(locks) == 2, "Quay lại trình duyệt khi hạn mức đã hết thì khóa ngay, không có thêm 60 giây"


def test_qa1_active_adapters_do_not_depend_on_windows_display_language():
    """QA vòng 1 (Q09): trước đây chỉ nhận ra card có chữ 'Connected' / 'Đã kết nối' trong bảng của netsh."""
    from dns_proxy import adapter_config

    calls: List[List[str]] = []

    def runner(cmd):
        calls.append(cmd)
        return 0, "Wi-Fi\r\nEthernet 2\r\n\r\n"

    assert adapter_config.get_active_adapters(runner=runner) == ["Wi-Fi", "Ethernet 2"]
    assert "Get-NetAdapter" in calls[0][-1] and "'Up'" in calls[0][-1], "Lọc theo Status = Up (giá trị không dịch)"
    assert adapter_config.get_active_adapters(runner=lambda cmd: (0, "")) == [], "Không có card nào đang hoạt động"


def test_qa1_permanent_whitelist_is_identical_on_agent_and_server():
    """QA vòng 1 (Q10): agent có 8 mục server không biết, nên server nhận luật chặn mà agent lặng lẽ bỏ qua."""
    import ast

    from dns_proxy.rules import PERMANENT_WHITELIST

    schemas = os.path.join(os.path.dirname(AGENT_DIR), "backend", "app", "schemas.py")
    with open(schemas, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    server_list = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PERMANENT_WHITELIST_NT6" for t in node.targets)
    )
    assert server_list == PERMANENT_WHITELIST

    eng = PolicyRuleEngine()
    assert eng.evaluate_domain("time.windows.com")[0] == "WHITELIST"
    assert eng.evaluate_domain("fe2.update.microsoft.com")[0] == "WHITELIST"
    eng.custom_blacklist = ["xbox.microsoft.com"]
    assert eng.evaluate_domain("xbox.microsoft.com")[0] == "BLOCKED", "Không còn miễn chặn cả *.microsoft.com"


def run_all():
    tests =[(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    print("=" * 72)
    print("🧪 TEST HỒI QUY CÁC LỖI AGENT ĐÃ SỬA (AG-01 … AG-22)")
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
