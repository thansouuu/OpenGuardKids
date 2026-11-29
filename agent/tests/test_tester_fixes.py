"""
Module: agent/test_tester_fixes.py
Test HỒI QUY cho các lỗi do tester (TV3) báo, phần Agent:
  - Chặn .exe rồi xóa quy tắc / thêm lại "cho phép" vẫn bị chặn (agent chỉ thêm, không gỡ quy tắc)
  - Chặn ứng dụng không có giải thích (hộp thoại chạy trong vòng tick và bị tắt; thông báo lặp mỗi 2 giây)
  - Chặn web không có giao diện giải thích (trang giải thích không chạy mặc định, không có HTTPS, đơn luồng dễ đứng)
  - Giờ giới nghiêm "không hoạt động" (chế độ thử không khóa máy mà không ai biết)

AN TOÀN: dùng `lock_fn` giả, `popup_fn` giả; không khóa máy, không hiện hộp thoại, không đổi DNS thật.
Chạy:  python test_tester_fixes.py
"""

import datetime
import http.client
import os
import socket
import ssl
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)

from dns_proxy.block_server import create_block_server, ensure_block_certificate
from dns_proxy.rules import PolicyRuleEngine
from process_monitor.classifier import AppClassifier
from process_monitor.manager import ScreenTimeManager
from process_monitor.models import AppCategory, ScreenTimePolicy
from service import OGKAgentOrchestrator
from test_agent_fixes import FakeTracker, make_window, wait_until
from tray_ui.child_view import build_view_state


def _tmp():
    return tempfile.TemporaryDirectory(ignore_cleanup_errors=True)


def _agent(tmp: str, name: str = "a.db", window=None, **kw) -> OGKAgentOrchestrator:
    agent = OGKAgentOrchestrator(
        db_path=os.path.join(tmp, name), tracker=FakeTracker(window), enable_websocket=False, lock_fn=lambda: True, **kw
    )
    agent.cache.save_device_credentials(device_id="dev_t", child_id=1, device_name="pc", access_token="a",
                                        refresh_token="r", hmac_secret="s")
    agent._apply_identity_from_cache()
    return agent


def _rule(name: str, action: str = "BLOCK", sha: str = "") -> Dict[str, Any]:
    return {"process_name": name, "sha256": sha, "action": action, "category": "GAMES"}


# ------------------------------------------------------------------------------
# Lỗi 6: xóa / sửa quy tắc phải mở chặn
# ------------------------------------------------------------------------------
def test_removing_or_allowing_an_app_rule_unblocks_it():
    c = AppClassifier()
    blocked = lambda name, sha="": c.is_app_blocked(name, sha256_hash=sha)[0]

    c.replace_policy_rules([_rule("game.exe")])
    assert blocked("game.exe") and blocked("GAME.EXE")

    c.replace_policy_rules([])                                 # phụ huynh XÓA quy tắc
    assert not blocked("game.exe"), "Xóa quy tắc chặn thì phải mở chặn ngay (lỗi tester)"

    c.replace_policy_rules([_rule("game.exe")])
    c.replace_policy_rules([_rule("game.exe", "ALLOW")])       # thêm lại và cho phép
    assert not blocked("game.exe"), "Đổi sang 'cho phép' thì phải mở chặn (lỗi tester)"

    # theo mã băm SHA-256: tên đổi vẫn nhận diện; gỡ quy tắc thì mở chặn cả theo mã băm
    digest = "ab" * 32
    c.replace_policy_rules([_rule("game.exe", sha=digest)])
    assert blocked("doi-ten.exe", sha=digest)
    c.replace_policy_rules([_rule("khac.exe")])
    assert not blocked("doi-ten.exe", sha=digest) and not blocked("game.exe") and blocked("khac.exe")

    # tiến trình hệ thống không bao giờ bị chặn (NT6), dữ liệu rác không làm hỏng
    c.replace_policy_rules([_rule("explorer.exe"), "rác", None, {"process_name": ""}])
    assert not blocked("explorer.exe")
    # chặn thủ công (ngoài chính sách) không bị chính sách xóa mất
    c.add_blocked_app("thu-cong.exe")
    c.replace_policy_rules([])
    assert blocked("thu-cong.exe")


def test_policy_update_from_server_unblocks_in_running_agent():
    with _tmp() as tmp:
        agent = _agent(tmp, window=make_window("game.exe", AppCategory.GAMES))
        sc, mgr = agent.sync_client, agent.screen_time_manager
        events: List[tuple] = []
        mgr.on_action = lambda a, p, r: events.append((a, p, r))
        mgr.tracker = agent.tracker
        # Test này chỉ kiểm tra gỡ quy tắc chặn: tắt giờ giới nghiêm để kết quả không phụ thuộc giờ chạy (22:00-06:00)
        mgr.is_curfew_active = lambda *args, **kwargs: False

        sc._apply_verified_policy_to_engines({"version": 2, "policy_id": "p2", "app_rules": [_rule("game.exe")]})
        mgr.tick(2.0)
        assert [e[0] for e in events] == ["BLOCKED_APP"], events

        # phụ huynh xóa quy tắc -> chính sách v3 không còn quy tắc nào
        events.clear()
        sc._apply_verified_policy_to_engines({"version": 3, "policy_id": "p3", "app_rules": []})
        used_before = mgr.entertainment_seconds_used
        mgr.tick(2.0)
        assert events == [], "Sau khi xóa quy tắc không còn chặn / giải thích"
        assert mgr.entertainment_seconds_used > used_before, "Ứng dụng dùng lại được và được tính giờ"

        # thêm lại và cho phép
        sc._apply_verified_policy_to_engines({"version": 4, "policy_id": "p4", "app_rules": [_rule("game.exe", "ALLOW")]})
        mgr.tick(2.0)
        assert events == []


# ------------------------------------------------------------------------------
# Lỗi 5: giải thích khi chặn ứng dụng
# ------------------------------------------------------------------------------
def _blocking_manager(popup_calls: List[tuple], gate: threading.Event = None):
    tracker = FakeTracker(make_window("game.exe", AppCategory.GAMES))
    tracker.classifier.replace_policy_rules([_rule("game.exe")])
    actions: List[tuple] = []

    def popup(title: str, message: str) -> None:
        popup_calls.append((title, message))
        if gate is not None:
            gate.wait(3.0)

    mgr = ScreenTimeManager(policy=ScreenTimePolicy(curfew_enabled=False), tracker=tracker, enable_ui_popup=True,
                            on_action=lambda a, p, r: actions.append((a, p, r)), popup_fn=popup)
    return mgr, actions


def test_blocked_app_shows_explanation_once_not_every_tick():
    popups: List[tuple] = []
    mgr, actions = _blocking_manager(popups)
    for _ in range(8):                         # 8 chu kỳ liên tiếp (16 giây) trên cùng ứng dụng bị chặn
        mgr.tick(2.0)
    assert wait_until(lambda: len(popups) == 1, 2.0)
    assert len(actions) == 1, f"Chỉ giải thích 1 lần / 30 giây, không lặp mỗi chu kỳ (nhận {len(actions)})"
    assert len([e for e in mgr.telemetry_events if e.type == "blocked_app"]) == 1, "Không ngập sự kiện blocked_app"
    title, message = popups[0]
    assert "game.exe" in message and "Lý do" in message and "Người đặt quy tắc" in message and "Phụ huynh" in message

    # hết 30 giây thì giải thích lại
    mgr._last_policy_block_mono["game.exe"] -= 31.0
    mgr.tick(2.0)
    assert len(actions) == 2 and wait_until(lambda: len(popups) == 2, 2.0)


def test_explanation_popup_never_blocks_the_tick_loop_or_stacks_up():
    popups: List[tuple] = []
    gate = threading.Event()                    # hộp thoại "đang mở", chưa bấm OK
    mgr, actions = _blocking_manager(popups, gate)
    started = time.monotonic()
    mgr.tick(2.0)
    assert time.monotonic() - started < 0.5, "Hộp thoại phải chạy ở luồng riêng, không chặn vòng đếm giờ"
    assert wait_until(lambda: len(popups) == 1, 2.0)
    # trong lúc hộp thoại còn mở, một ứng dụng khác bị chặn không mở thêm hộp thứ hai
    mgr.tracker.window = make_window("game2.exe", AppCategory.GAMES)
    mgr.tracker.classifier.replace_policy_rules([_rule("game.exe"), _rule("game2.exe")])
    mgr.tick(2.0)
    time.sleep(0.2)
    assert len(popups) == 1, "Chỉ một hộp thoại giải thích tại một thời điểm"
    gate.set()
    assert wait_until(lambda: mgr._popup_open is False, 3.0)


def test_popup_is_off_by_default_and_friendly_reasons():
    mgr = ScreenTimeManager(policy=ScreenTimePolicy(), tracker=FakeTracker(make_window("game.exe", AppCategory.GAMES)))
    assert mgr.enable_ui_popup is False, "Mặc định không hiện hộp thoại thật khi chạy test"
    why, owner = mgr._friendly_reason("APP_BUDGET_EXCEEDED")
    assert "dùng hết thời gian" in why and "Phụ huynh" in owner


# ------------------------------------------------------------------------------
# Lỗi 7: trang giải thích chặn web
# ------------------------------------------------------------------------------
# Lý do mà PolicyRuleEngine nêu cho tên miền nằm trong danh sách chặn riêng của phụ huynh
REASON = "Trang nằm trong danh sách hạn chế riêng do Phụ huynh thiết lập."


def _engine_blocking(domain: str) -> PolicyRuleEngine:
    eng = PolicyRuleEngine()
    eng.custom_blacklist = [domain]
    return eng


def _get(port: int, host: str, tls: bool) -> str:
    conn = (
        http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=ssl._create_unverified_context())
        if tls else http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    )
    try:
        conn.request("GET", "/", headers={"Host": host})
        resp = conn.getresponse()
        assert resp.status == 200, resp.status
        return resp.read().decode("utf-8")
    finally:
        conn.close()


def test_block_page_served_over_http_and_https_with_reason_and_owner():
    domain = "casino-sim-01.example.com"
    with _tmp() as tmp:
        cert, key = ensure_block_certificate(tmp)
        assert ensure_block_certificate(tmp) == (cert, key), "Chứng chỉ được dùng lại, không sinh lại mỗi lần"
        servers = [
            create_block_server(port=0, rule_engine=_engine_blocking(domain)),
            create_block_server(port=0, rule_engine=_engine_blocking(domain), certfile=cert, keyfile=key),
        ]
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
        for t in threads:
            t.start()
        try:
            for server, tls in zip(servers, (False, True)):
                port = server.server_address[1]
                body = _get(port, domain, tls)
                assert REASON in body and "Bố Mẹ (Phụ huynh)" in body, ("trang phải nêu lý do chặn + ai đặt luật", tls)
                assert "example.com" in body, "Chỉ hiện tên miền cấp hai (NT2), không lộ tên miền con / URL đầy đủ"
                assert domain not in body
            # Chrome mở sẵn kết nối rỗng: máy chủ đơn luồng sẽ đứng và mọi yêu cầu sau bị treo (lỗi tester)
            for server, tls in zip(servers, (False, True)):
                port = server.server_address[1]
                idle = socket.create_connection(("127.0.0.1", port), timeout=5)
                try:
                    started = time.monotonic()
                    _get(port, domain, tls)
                    assert time.monotonic() - started < 3.0, "Kết nối rỗng không được làm đứng máy chủ"
                finally:
                    idle.close()
            # bắt tay TLS lỗi (trình duyệt từ chối chứng chỉ tự ký) không làm hỏng máy chủ
            port = servers[1].server_address[1]
            bad = socket.create_connection(("127.0.0.1", port), timeout=5)
            bad.sendall(b"khong-phai-tls\r\n\r\n")
            bad.close()
            assert REASON in _get(port, domain, True)
        finally:
            for s in servers:
                s.shutdown()
                s.server_close()


def test_agent_starts_and_stops_block_pages_by_default_when_enabled():
    with _tmp() as tmp:
        agent = _agent(tmp, start_block_server=True, block_server_port=0, start_block_https=True, block_https_port=0)
        agent._start_block_server()
        try:
            assert agent._block_httpd is not None and agent._block_https_httpd is not None
            http_port = agent._block_httpd.server_address[1]
            https_port = agent._block_https_httpd.server_address[1]
            agent.dns_server.rule_engine.custom_blacklist = ["web-bi-chan.example.com"]
            assert REASON in _get(http_port, "web-bi-chan.example.com", False)
            assert REASON in _get(https_port, "web-bi-chan.example.com", True)
        finally:
            agent.stop()
        assert agent._block_httpd is None and agent._block_https_httpd is None
        for port in (http_port, https_port):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                raise AssertionError("Cổng phải được đóng khi dừng agent")
            except OSError:
                pass


def test_block_page_port_in_use_is_reported_not_fatal():
    with _tmp() as tmp:
        taken = socket.socket()
        taken.bind(("127.0.0.1", 0))
        taken.listen(1)
        try:
            agent = _agent(tmp, start_block_server=True, block_server_port=taken.getsockname()[1])
            agent._start_block_server()                      # không ném lỗi
            assert agent._block_httpd is None
        finally:
            taken.close()
            agent.stop()


# ------------------------------------------------------------------------------
# Lỗi 4: giờ giới nghiêm + chế độ thử
# ------------------------------------------------------------------------------
def _curfew_policy(enabled: bool = True, minutes_ago: int = 5, minutes_ahead: int = 60) -> Dict[str, Any]:
    now = datetime.datetime.now()
    return {
        "version": 2, "policy_id": "p2", "curfew_enabled": enabled,
        "curfew_start": (now - datetime.timedelta(minutes=minutes_ago)).strftime("%H:%M"),
        "curfew_end": (now + datetime.timedelta(minutes=minutes_ahead)).strftime("%H:%M"),
        "weekly_schedule": [[True] * 48 for _ in range(7)],
    }


def test_curfew_locks_when_enforcing_and_is_visible_when_not():
    with _tmp() as tmp:
        locks: List[int] = []
        agent = OGKAgentOrchestrator(db_path=os.path.join(tmp, "e.db"), enable_websocket=False, enforce=True,
                                     tracker=FakeTracker(make_window("winword.exe", AppCategory.STUDY)),
                                     lock_fn=lambda: locks.append(1) or True)
        agent.screen_time_manager.lock_cooldown_seconds = 0.0
        agent.sync_client._apply_verified_policy_to_engines(_curfew_policy())
        agent.screen_time_manager.tick(2.0)
        assert locks, "Đang trong giờ giới nghiêm và chạy --enforce thì phải khóa máy"
        assert agent.get_live_agent_status()["enforcing"] is True

        # tắt giờ giới nghiêm trên web (công tắc mới) thì không khóa
        locks.clear()
        agent.sync_client._apply_verified_policy_to_engines({**_curfew_policy(enabled=False), "version": 3})
        agent.screen_time_manager.tick(2.0)
        assert locks == [], "curfew_enabled=False thì không khóa theo giờ giới nghiêm"

        # chế độ thử (mặc định): không khóa thật nhưng giao diện và phụ huynh được báo
        locks.clear()
        probe = _agent(tmp, "p.db", window=make_window("winword.exe", AppCategory.STUDY))
        probe.screen_time_manager.lock_cooldown_seconds = 0.0
        probe.screen_time_manager._lock_fn = None
        probe.sync_client._apply_verified_policy_to_engines(_curfew_policy())
        probe.screen_time_manager.tick(2.0)
        assert probe.get_live_agent_status()["enforcing"] is False
        assert probe.sync_client.enforcing is False


def test_heartbeat_reports_enforcing_flag_and_child_ui_explains_test_mode():
    with _tmp() as tmp:
        for enforce in (True, False):
            agent = _agent(tmp, f"h{int(enforce)}.db", enforce=enforce)
            sent: List[Dict[str, Any]] = []

            def fake(method, path, payload=None, headers=None, **kw):
                if path == "/api/v1/heartbeat":
                    sent.append(payload)
                    return 200, {"sync_policy_required": False, "pending_commands": []}
                return 404, {}

            agent.sync_client._request_json = fake
            agent.sync_client.get_valid_auth_headers = lambda: {}
            agent.sync_client.send_heartbeat()
            assert sent and sent[0]["enforcing"] is enforce

    status = {"is_paired": True, "enforcing": False, "policy_version": 3}
    args = dict(my_day={}, blocked=[], audit=[], device_name="PC", local_requests=[], notice=None)
    on = build_view_state({**status, "enforcing": True}, **args)
    off = build_view_state(status, **args)
    unpaired = build_view_state({"is_paired": False, "enforcing": False}, **args)
    assert on["agent"]["notice"] is None and unpaired["agent"]["notice"] is None
    assert off["agent"]["notice"] and "chế độ thử" in off["agent"]["notice"]["text"]


def run_all() -> int:
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    print("=" * 72)
    print("🧪 TEST HỒI QUY CÁC LỖI DO TESTER BÁO (phần Agent)")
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
