"""
Module: agent/test_child_view.py
Mục đích: test cửa sổ "Góc của con" (tray_ui/child_view.py + Desktop_ui/) với LocalIPCServer THẬT.
Không cần pywebview, không khóa máy, không đụng backend.

Chạy:  python test_child_view.py   (hoặc pytest test_child_view.py)
"""

import json
import os
import re
import sys
import tempfile
import time
from typing import Any, Dict, List

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AGENT_DIR)

from tray_ui import LocalIPCClient, LocalIPCServer
from tray_ui.child_view import (
    ChildWindowController,
    build_view_state,
    connect_client,
    load_ipc_endpoint,
)
from tray_ui.Desktop_ui.main_desktop_view import build_pywebview_html
from tray_ui.Desktop_ui.agent_controller import DesktopAgentController, TrayBridgeAPI
from tray_ui.Desktop_ui.agent_state import INITIAL_AGENT_STATE

STATUS = {
    "is_paired": True,
    "websocket_connected": True,
    "is_locked_by_parent": False,
    "lock_reason": "",
    "remaining_entertainment_seconds": 25 * 60,
    "entertainment_used_seconds": 35 * 60,
    "study_used_seconds": 90 * 60,
    "grace_period_seconds": 0,
    "policy_version": 4,
    "offline_expired": False,
}


class FakeAgent:
    """Gom các callback IPC và ghi lại những gì trẻ gửi tới."""

    def __init__(self, paired: bool = True):
        self.status = dict(STATUS, is_paired=paired)
        self.requests: List[tuple] = []
        self.agent_requests: List[dict] = []  # nội dung GET /ipc/requests (NT3)
        self.pairs: List[tuple] = []
        self.blocked = [{"ts": int(time.time()), "kind": "domain", "subject": "casino-sim-01.example.com",
                         "reason": "Danh mục cờ bạc", "rule_owner": "Phụ huynh"}]
        self.audit = [{"id": 1, "actor_name": "Mẹ", "ip_address": "10.0.0.2", "action": "UPDATE_POLICY",
                       "old_value": {"weekday_limit": 60}, "new_value": {"weekday_limit": 45},
                       "timestamp": "2026-11-01 20:00"}]

    def server(self) -> LocalIPCServer:
        def pair_cb(code, name):
            if code != "OGKGOOD1":
                raise ValueError("Mã ghép đôi không đúng hoặc đã hết hạn")
            self.pairs.append((code, name))
            self.status["is_paired"] = True
            return {"ok": True, "device_id": "dev_x", "child_id": 1}

        def request_cb(kind, subject, reason):
            self.requests.append((kind, subject, reason))
            self.agent_requests.insert(0, {"id": len(self.requests), "request_type": kind, "subject": subject,
                                           "reason": reason, "created_ts": int(time.time()), "synced": 1,
                                           "status": "PENDING", "parent_note": ""})
            return {"ok": True}

        srv = LocalIPCServer(
            port=0,
            get_status_cb=lambda: dict(self.status),
            get_my_day_cb=lambda: {"top_apps": [], "top_domains": [{"subject": "wikipedia.org", "queries": 3, "blocked_count": 0}]},
            submit_request_cb=request_cb,
            pair_cb=pair_cb,
            get_audit_cb=lambda: self.audit,
            get_blocked_cb=lambda: self.blocked,
            get_requests_cb=lambda: self.agent_requests,
        )
        srv.start()
        return srv


def _write_ipc_file(tmp: str, srv: LocalIPCServer) -> str:
    path = os.path.join(tmp, "public", "ipc.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"host": "127.0.0.1", "port": srv.port, "token": srv.ipc_token}, fh)
    return path


# ------------------------------------------------------------------------------
def test_load_ipc_endpoint_handles_missing_corrupt_and_stale_files():
    with tempfile.TemporaryDirectory() as tmp:
        assert load_ipc_endpoint(os.path.join(tmp, "none.json")) is None
        bad = os.path.join(tmp, "bad.json")
        open(bad, "w").write("{not json")
        assert load_ipc_endpoint(bad) is None
        incomplete = os.path.join(tmp, "inc.json")
        json.dump({"port": 99999, "token": "x"}, open(incomplete, "w"))
        assert load_ipc_endpoint(incomplete) is None, "cổng ngoài khoảng phải bị từ chối"
        # File cũ trỏ tới cổng đã chết (agent bị kết thúc cứng): connect_client phải trả None, không treo/không lỗi
        agent = FakeAgent()
        srv = agent.server()
        path = _write_ipc_file(tmp, srv)
        assert connect_client(path) is not None
        srv.stop()
        assert connect_client(path) is None


def test_view_state_comes_only_from_agent_data():
    agent = FakeAgent()
    state = build_view_state(
        status=agent.status,
        my_day={"top_domains": [{"subject": "wikipedia.org", "queries": 3, "blocked_count": 0}]},
        blocked=agent.blocked,
        audit=agent.audit,
        device_name="PC-An",
        local_requests=[],
        notice=None,
    )
    st = state["child"]["screenTime"]
    assert st["entertainmentUsedMinutes"] == 35 and st["entertainmentLimitMinutes"] == 60 and st["studyUsedMinutes"] == 90
    assert state["agent"]["device"]["deviceName"] == "PC-An" and state["agent"]["wsConnected"] is True
    actions = {(e["domain"], e["action"]) for e in state["dnsRecentEvents"]}
    assert ("casino-sim-01.example.com", "BLOCKED") in actions and ("wikipedia.org", "ALLOWED") in actions
    blocked = next(e for e in state["dnsRecentEvents"] if e["action"] == "BLOCKED")
    assert blocked["ruleBy"] == "Phụ huynh" and blocked["reason"] == "Danh mục cờ bạc", "NT4: phải có lý do và người đặt luật"
    log = state["policyChangeLogs"][0]["action"]
    assert "UPDATE_POLICY" in log and "60" in log and "45" in log, log
    assert ("be" + "t88") not in json.dumps(state), "Không có dữ liệu mẫu cờ bạc thật"


def test_view_state_warns_about_parent_lock_and_grace_period():
    locked = build_view_state(dict(STATUS, is_locked_by_parent=True, lock_reason="Đến giờ ăn tối"), {}, [], [], "pc", [], None)
    assert locked["agent"]["notice"]["type"] == "warning" and "ăn tối" in locked["agent"]["notice"]["text"]
    grace = build_view_state(dict(STATUS, grace_period_seconds=42, remaining_entertainment_seconds=0), {}, [], [], "pc", [], None)
    assert "42" in grace["agent"]["notice"]["text"]
    assert grace["allowedSchedules"][1]["status"] == "Đang đóng"
    unpaired = build_view_state(dict(STATUS, is_paired=False), {}, [], [], "pc", [], None)
    assert unpaired["agent"]["device"] is None, "Chưa ghép đôi: giao diện phải hiện form nhập mã"


def test_controller_reads_live_state_over_real_ipc():
    agent = FakeAgent()
    srv = agent.server()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctl = ChildWindowController(ipc_file=_write_ipc_file(tmp, srv), device_name="PC-An")
            state = ctl.get_state()
            assert state["agent"]["reachable"] is True
            assert state["child"]["screenTime"]["entertainmentLimitMinutes"] == 60
            # Dữ liệu đổi ở agent thì lần làm mới sau phải thấy ngay
            agent.status["remaining_entertainment_seconds"] = 5 * 60
            assert ctl.refresh_state()["state"]["allowedSchedules"][1]["status"] == "Sắp hết"
    finally:
        srv.stop()


def test_pairing_goes_through_ipc_and_surfaces_errors():
    agent = FakeAgent(paired=False)
    srv = agent.server()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctl = ChildWindowController(ipc_file=_write_ipc_file(tmp, srv))
            assert ctl.get_state()["agent"]["device"] is None
            short = ctl.pair_device("123", "pc")
            assert short["ok"] is False and agent.pairs == [], "Mã sai độ dài: không được gọi agent"
            wrong = ctl.pair_device("OGKWRONG", "pc")
            assert wrong["ok"] is False and "không đúng" in wrong["message"], wrong
            ok = ctl.pair_device("ogkgood1", "PC-An")
            assert ok["ok"] is True and agent.pairs == [("OGKGOOD1", "PC-An")]
            assert ok["state"]["agent"]["device"]["deviceName"] == "PC-An"
    finally:
        srv.stop()


def test_requests_are_forwarded_to_agent_with_ipc_types():
    agent = FakeAgent()
    srv = agent.server()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctl = ChildWindowController(ipc_file=_write_ipc_file(tmp, srv))
            r1 = ctl.send_child_request("TIME_EXTENSION", "15 phút", "Làm nốt bài")
            r2 = ctl.send_child_request("UNBLOCK_WEB", "scratch.mit.edu", "Bài lập trình")
            assert r1["ok"] and r2["ok"]
            assert agent.requests == [
                ("TIME_EXTENSION", "15", "Làm nốt bài"),
                ("UNBLOCK_DOMAIN", "scratch.mit.edu", "Bài lập trình"),
            ], agent.requests
            history = r2["state"]["requestsHistory"]
            assert [h["status"] for h in history] == ["PENDING", "PENDING"] and history[0]["value"] == "scratch.mit.edu"
            empty = ctl.send_child_request("UNBLOCK_WEB", "  ", "")
            assert empty["ok"] is False and len(agent.requests) == 2, "Không gửi yêu cầu rỗng"
    finally:
        srv.stop()


def test_parent_reply_from_agent_is_shown_in_request_history():
    """NT3: trạng thái + lời nhắn của phụ huynh lấy từ /ipc/requests, không luôn 'Đang chờ'."""
    agent = FakeAgent()
    srv = agent.server()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ctl = ChildWindowController(ipc_file=_write_ipc_file(tmp, srv))
            ctl.send_child_request("TIME_EXTENSION", "15", "Làm nốt bài")
            ctl.send_child_request("UNBLOCK_WEB", "scratch.mit.edu", "Bài lập trình")
            agent.agent_requests[0].update(status="REJECTED", parent_note="Để mai nhé con")
            agent.agent_requests[1].update(status="APPROVED", parent_note="Ok, 15 phút thôi")
            hist = ctl.get_state()["requestsHistory"]
            by_val = {h["value"]: h for h in hist}
            assert by_val["scratch.mit.edu"]["status"] == "REJECTED" and by_val["scratch.mit.edu"]["parentReply"] == "Để mai nhé con"
            assert by_val["15"]["status"] == "APPROVED" and by_val["15"]["parentReply"] == "Ok, 15 phút thôi"
    finally:
        srv.stop()


def test_agent_down_gives_clear_message_and_recovers_after_restart():
    agent = FakeAgent()
    srv = agent.server()
    with tempfile.TemporaryDirectory() as tmp:
        path = _write_ipc_file(tmp, srv)
        ctl = ChildWindowController(ipc_file=path)
        assert ctl.get_state()["agent"]["reachable"] is True
        srv.stop()  # agent dừng
        down = ctl.refresh_state()["state"]
        assert down["agent"]["reachable"] is False and down["agent"]["notice"]["type"] == "error"
        res = ctl.send_child_request("TIME_EXTENSION", "15", "")
        assert res["ok"] is False and "OpenGuard" in res["message"], "Không được báo 'đã gửi' khi chưa gửi được"
        # Agent chạy lại với cổng + token MỚI; ipc.json được ghi mới -> controller tự nối lại
        srv2 = agent.server()
        try:
            _write_ipc_file(tmp, srv2)
            assert ctl.refresh_state()["state"]["agent"]["reachable"] is True
        finally:
            srv2.stop()


def test_desktop_ui_has_no_fake_agent_no_unpair_no_direct_backend():
    ui_dir = os.path.join(AGENT_DIR, "tray_ui", "Desktop_ui")
    sources = {}
    for name in os.listdir(ui_dir):
        if name.endswith(".py"):
            sources[name] = open(os.path.join(ui_dir, name), encoding="utf-8").read()
    # Tên miền cờ bạc thật không được xuất hiện (ghép chuỗi để chính test không chứa chúng)
    real = ["be" + "t88", "fu" + "n88", "w8" + "8.com", "ku" + "bet"]
    for name, text in sources.items():
        for banned in real:
            assert banned not in text.lower(), f"{name} còn tên miền cờ bạc thật"
        for banned in ("simulate_activity", "handleSimulateActivity", "unpair_device", "handleUnpair", "Nguyễn Thị Mai", "Bé An"):
            assert banned not in text, f"{name} còn '{banned}' (dữ liệu giả hoặc cho trẻ tự ngắt ghép đôi)"
    # Giao diện chỉ đi qua IPC của agent: không gọi thẳng backend, không tự dựng máy chủ IPC giả
    for name in ("agent_controller.py", "desktop_ui.py"):
        text = sources[name]
        for banned in ("urllib.request", "/enroll/pair", "_call_backend", "LocalIPCServer", "load_device_credentials", "LocalAgentCache"):
            assert banned not in text, f"{name} không được dùng '{banned}'"


def test_initial_state_is_empty_not_sample_data():
    st = INITIAL_AGENT_STATE
    assert st["agent"]["device"] is None
    for key in ("allowedSchedules", "dnsRecentEvents", "webCategories", "policyChangeLogs", "requestsHistory"):
        assert st[key] == [], f"{key} phải rỗng khi chưa có dữ liệu từ agent"
    assert st["child"]["screenTime"]["entertainmentUsedMinutes"] == 0


def test_controller_wrapper_uses_ipc_and_no_unpair_or_simulate():
    agent = FakeAgent()
    srv = agent.server()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_ipc_file(tmp, srv)
            ctl = DesktopAgentController(ipc_file=path)
            assert not hasattr(ctl, "unpair_device") and not hasattr(ctl, "simulate_activity")
            res = ctl.get_latest_state()
            assert res["ok"] and res["state"]["agent"]["reachable"] is True
            assert res["state"]["child"]["screenTime"]["entertainmentUsedMinutes"] == 35
            sent = ctl.send_child_request("TIME_EXTENSION", "15 phút", "Con cần làm xong bài")
            assert sent["ok"] is True and agent.requests[-1][0] == "TIME_EXTENSION"
            assert ctl.report_tray_visible(True) is True
            summary = TrayBridgeAPI(ctl, lambda c: {"ok": True}).get_tray_summary()
            assert summary["reachable"] is True and summary["remaining"] == 25
    finally:
        srv.stop()


def test_main_view_escapes_untrusted_text_and_state_json():
    page = build_pywebview_html(
        {"child": {"name": "<img onerror=x>", "device": {"name": "PC"}, "screenTime": {}}, "agent": {"device": None, "notice": None},
         "policies": {}, "x": "</script><script>alert(1)</script>"}
    )
    assert "</script><script>alert(1)" not in page, "Phải thoát '</' trong JSON nhúng"
    assert "function esc(" in page
    for risky in ("${item.domain}", "${item.reason}", "${item.ruleBy}", "${s.title}", "${r.reason}", "${l.action}", "${cat.name}"):
        assert risky not in page, f"Chưa escape: {risky}"
    assert "openUnblockModal('${" not in page, "Không được chèn tên miền vào chuỗi JavaScript trong onclick"


def test_pywebview_and_pystray_are_declared():
    reqs = open(os.path.join(AGENT_DIR, "requirements.txt"), encoding="utf-8").read().lower()
    assert "pywebview" in reqs and "pystray" in reqs and "pillow" in reqs


def run_all():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    print("=" * 72)
    print("TEST CỬA SỔ 'GÓC CỦA CON' (tray_ui/child_view.py)")
    print("=" * 72)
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
    print("=" * 72)
    print(("TẤT CẢ %d TEST ĐẠT" % len(tests)) if not failed else f"{failed}/{len(tests)} TEST LỖI")
    return failed


if __name__ == "__main__":
    sys.exit(1 if run_all() else 0)
