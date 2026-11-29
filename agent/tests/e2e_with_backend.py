"""
Module: agent/e2e_with_backend.py
Mục đích: kiểm thử TÍCH HỢP agent THẬT + OGK-Server THẬT (HTTP + WebSocket + UDP DNS + IPC), sau khi TV2 xong BE-01..03.

Tự khởi chạy backend bằng uvicorn trên cổng trống, với CSDL tạm và khóa bí mật ngẫu nhiên đặt qua biến môi trường
(KHÔNG đọc/ghi backend/.env). Agent chạy ở chế độ an toàn: `lock_fn` giả, không khóa máy, không đổi DNS card mạng,
DNS ở cổng cao.

Yêu cầu: cài thư viện backend (xem backend/readme.md mục 4) và agent (agent/requirements.txt) vào cùng một Python.
Chạy:  python e2e_with_backend.py            (thêm --verbose để xem log agent)
Mã thoát 0 = tất cả phép thử đạt.
"""

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(os.path.dirname(AGENT_DIR), "backend")
sys.path.insert(0, AGENT_DIR)

RESULTS: List[Tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(f"   {'OK ' if ok else 'LỖI'} {name}" + (f"  [{detail}]" if detail else ""))
    return bool(ok)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_until(cond: Callable[[], bool], timeout: float, step: float = 0.02) -> Optional[float]:
    """Trả số giây đã chờ nếu cond đạt, None nếu hết giờ."""
    start = time.time()
    while time.time() - start < timeout:
        if cond():
            return time.time() - start
        time.sleep(step)
    return time.time() - start if cond() else None


def http(method: str, url: str, body: Any = None, headers: Optional[Dict[str, str]] = None) -> Tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, raw


def start_backend(tmp: str, port: int, verbose: bool) -> subprocess.Popen:
    env = dict(os.environ)
    env.update(
        {
            "OGK_ENV": "prod",  # không cho server tự sinh khóa vào backend/.env
            "OGK_JWT_SECRET": secrets.token_urlsafe(48),
            "OGK_MASTER_AES_KEY": secrets.token_urlsafe(48),
            "OGK_DEFAULT_POLICY_HMAC_SECRET": secrets.token_urlsafe(48),
            "OGK_DATABASE_URL": "sqlite:///" + os.path.join(tmp, "e2e_server.db").replace("\\", "/"),
            "OGK_COOKIE_SECURE": "0",
            "PYTHONUTF8": "1",
        }
    )
    out = None if verbose else subprocess.DEVNULL
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=BACKEND_DIR, env=env, stdout=out, stderr=out,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    import logging

    logging.basicConfig(level=logging.INFO if args.verbose else logging.CRITICAL)

    from dnslib import DNSRecord

    from service import OGKAgentOrchestrator
    from tray_ui import LocalIPCClient

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:  # Windows: SQLite có thể còn giữ file thêm chút
        os.environ["OGK_AGENT_DATA_DIR"] = os.path.join(tmp, "agent")
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        print("=" * 72)
        print(f"E2E agent thật + backend thật ({base})")
        print("=" * 72)
        backend = start_backend(tmp, port, args.verbose)
        agent = None
        try:
            def healthy() -> bool:
                if backend.poll() is not None:
                    return False
                try:
                    return http("GET", base + "/api/v1/health")[0] == 200
                except OSError:  # server chưa mở cổng
                    return False

            up = wait_until(healthy, 30, step=0.25)
            if not check("Backend khởi động và /health trả 200", up is not None):
                return 1

            # ---------------- Phụ huynh ----------------
            email = f"e2e{secrets.token_hex(3)}@example.com"
            pw = "MatKhauE2E@2026"
            st, reg = http("POST", base + "/api/v1/auth/register", {"email": email, "password": pw, "full_name": "Phụ huynh E2E"})
            st2, login = http("POST", base + "/api/v1/auth/login", {"email": email, "password": pw})
            if not check("Phụ huynh đăng ký + đăng nhập", st in (200, 201) and st2 == 200, f"{st}/{st2}"):
                return 1
            parent = {"Authorization": f"Bearer {login['access_token']}", "X-CSRF-Token": login["csrf_token"]}
            child_id = reg["default_child_id"]
            st, code = http("POST", base + "/api/v1/enroll/generate-code", {"child_id": child_id, "consent_confirmed": True}, parent)
            check("Sinh mã ghép đôi", st == 201, str(st))

            # ---------------- Agent ----------------
            locks: List[float] = []
            dns_port = free_udp_port()
            agent = OGKAgentOrchestrator(
                server_url=base, db_path=os.path.join(tmp, "agent.db"), dns_port=dns_port,
                lock_fn=lambda: locks.append(time.time()) or True,
            )
            agent.start()
            ipc = LocalIPCClient(port=agent.ipc_server.port, ipc_token=agent.ipc_server.ipc_token)

            st, _ = LocalIPCClient(port=agent.ipc_server.port, ipc_token="sai-token")._call("GET", "/ipc/status")
            check("IPC từ chối khi sai token", st == 401, str(st))

            pst, pbody = ipc.pair(code["code"], "PC-E2E")
            check("Ghép đôi qua /ipc/pair (agent gọi backend)", pst == 201 and pbody.get("ok"), f"{pst} {pbody}")
            check("Kết quả ghép đôi không lộ token/khóa", "token" not in json.dumps(pbody).lower() and "secret" not in json.dumps(pbody).lower())

            # ---------------- WebSocket có xác thực ----------------
            t = wait_until(lambda: agent.get_live_agent_status()["websocket_connected"], 15)
            check("WebSocket kết nối (token trong header Authorization)", t is not None, f"{t:.2f}s" if t else "hết giờ")
            creds = agent.cache.load_device_credentials()
            device_id = creds["device_id"]
            from websockets.sync.client import connect

            try:
                with connect(f"ws://127.0.0.1:{port}/ws/device/{device_id}", open_timeout=5):
                    refused = False
            except Exception:
                refused = True
            check("Server từ chối WebSocket không có token (BE-02)", refused)

            # ---------------- Lệnh khẩn ----------------
            t0 = time.time()
            st, _ = http("POST", f"{base}/api/v1/commands/{child_id}/urgent", {"type": "LOCK_NOW", "payload": {"reason": "E2E"}}, parent)
            lat = wait_until(lambda: agent.sync_client.is_locked_by_parent, 5)
            check("LOCK_NOW tới agent < 5 giây (F4)", st == 200 and lat is not None, f"{lat:.2f}s" if lat is not None else f"HTTP {st}")
            check("lock_fn được gọi (giả lập khóa máy)", wait_until(lambda: len(locks) >= 1, 12) is not None)

            http("POST", f"{base}/api/v1/commands/{child_id}/urgent", {"type": "UNLOCK", "payload": {}}, parent)
            check("UNLOCK mở khóa < 5 giây", wait_until(lambda: not agent.sync_client.is_locked_by_parent, 5) is not None)

            before = agent.get_live_agent_status()["remaining_entertainment_seconds"]
            http("POST", f"{base}/api/v1/commands/{child_id}/urgent", {"type": "ADD_TIME", "payload": {"minutes": 15}}, parent)
            lat = wait_until(lambda: agent.get_live_agent_status()["remaining_entertainment_seconds"] >= before + 14 * 60, 5)
            check("ADD_TIME +15 phút cộng vào hạn mức < 5 giây", lat is not None, f"{lat:.2f}s" if lat is not None else "không đổi")

            st, bad = http("POST", f"{base}/api/v1/commands/{child_id}/urgent", {"type": "ADD_TIME", "payload": {"minutes": "abc"}}, parent)
            check("Server từ chối ADD_TIME sai kiểu (BE-04)", st == 422, str(st))

            # ---------------- Chính sách ----------------
            v0 = agent.get_live_agent_status()["policy_version"]
            st, _ = http("PUT", f"{base}/api/v1/policy/{child_id}", {"weekday_limit_minutes": 45, "custom_blacklist": ["casino-sim-09.example.com"]}, parent)
            lat = wait_until(lambda: agent.get_live_agent_status()["policy_version"] != v0, 10)
            check("Chính sách mới tới agent (qua WebSocket) và qua kiểm HMAC", st == 200 and lat is not None, f"{lat:.2f}s" if lat is not None else str(st))
            q = DNSRecord.question("casino-sim-09.example.com").send("127.0.0.1", dns_port, timeout=3)
            ans = DNSRecord.parse(q)
            check("DNS chặn tên miền vừa thêm vào blacklist", any(str(r.rdata) == "127.0.0.1" for r in ans.rr), str([str(r.rdata) for r in ans.rr]))

            # ---------------- Yêu cầu của trẻ + sự kiện ----------------
            rst, _ = ipc.send_child_request("TIME_EXTENSION", "15", "Làm nốt bài")
            check("Trẻ xin thêm giờ qua /ipc/request", rst == 201, str(rst))

            # NT3: phụ huynh trả lời -> trẻ thấy trạng thái + lời nhắn qua /ipc/requests (không còn luôn 'Đang chờ')
            def first_req() -> Optional[Dict[str, Any]]:
                items = ipc.get_requests()
                return items[0] if items else None

            check("Yêu cầu của trẻ được gửi lên server (có id phía server)",
                  wait_until(lambda: (first_req() or {}).get("server_id") is not None, 8) is not None)
            req1 = first_req() or {}
            st, _ = http("POST", f"{base}/api/v1/requests/{req1.get('server_id')}/review",
                         {"status": "REJECTED", "parent_response_note": "Để mai nhé con"}, parent)
            lat = wait_until(lambda: (first_req() or {}).get("status") == "REJECTED", 5)
            check("Phụ huynh TỪ CHỐI -> trẻ thấy trạng thái + lời nhắn < 5 giây (NT3)",
                  st == 200 and lat is not None and (first_req() or {}).get("parent_note") == "Để mai nhé con",
                  f"HTTP {st} {first_req()}")
            ipc.send_child_request("TIME_EXTENSION", "10", "Thêm chút")
            check("Yêu cầu thứ hai có id phía server",
                  wait_until(lambda: (first_req() or {}).get("server_id") not in (None, req1.get("server_id")), 8) is not None)
            req2 = first_req() or {}
            st, _ = http("POST", f"{base}/api/v1/requests/{req2.get('server_id')}/review",
                         {"status": "APPROVED", "parent_response_note": "Ok 10 phút", "extra_minutes": 10}, parent)
            lat = wait_until(lambda: (first_req() or {}).get("status") == "APPROVED", 5)
            check("Phụ huynh DUYỆT -> trẻ thấy 'Đã duyệt' + lời nhắn < 5 giây (NT3)",
                  st == 200 and lat is not None and (first_req() or {}).get("parent_note") == "Ok 10 phút",
                  f"HTTP {st} {first_req()}")
            # Tạo sự kiện thật: truy vấn DNS tên miền bị chặn -> sự kiện blocked_domain đi qua bộ ghi nền -> lô lên server
            DNSRecord.question("casino-sim-09.example.com").send("127.0.0.1", dns_port, timeout=3)
            agent.event_writer.flush()
            pushed = agent.sync_client.flush_offline_events()
            left = len(agent.cache.get_unsynced_events(10_000))

            def server_blocked() -> int:
                s_, summ = http("GET", f"{base}/api/v1/reports/{child_id}/summary?period=day", None, parent)
                return summ["blocked_summary"]["blocked_domains_count"] if s_ == 200 else -1

            seen = wait_until(lambda: server_blocked() >= 2, 5)  # 2 truy vấn tới tên miền bị chặn: bước chính sách + bước này
            count_before = server_blocked()
            check("Sự kiện chặn tên miền lên tới server (hàng đợi cục bộ trống)", seen is not None and left == 0, f"đẩy {pushed}, còn {left}, server thấy {server_blocked()}")
            pending2 = [(e["type"], e["subject"]) for e in agent.cache.get_unsynced_events(50)]
            pushed2 = agent.sync_client.flush_offline_events()
            # Bộ theo dõi cửa sổ trong e2e là bản THẬT: cửa sổ đang mở trên máy đổi thì phát sinh app_start hợp lệ (không phải gửi lặp).
            # Điều cần kiểm: sự kiện DNS đã gửi không bao giờ bị gửi lại và server không đếm trùng.
            resent_dns = [e for e in pending2 if e[0] in ("blocked_domain", "domain_query")]
            check("Đẩy lại không gửi trùng sự kiện", not resent_dns and server_blocked() == count_before == 2, f"còn chờ {pending2}, đẩy lại {pushed2}, server {count_before} -> {server_blocked()}")
            st, summary = http("GET", f"{base}/api/v1/reports/{child_id}/summary?period=day", None, parent)
            reqs = summary.get("unlock_requests", []) if st == 200 else []
            check("Parent thấy yêu cầu xin giờ của trẻ trên server", {r["status"] for r in reqs if r["request_type"] == "TIME_EXTENSION"} == {"REJECTED", "APPROVED"}, f"{len(reqs)} yêu cầu: {[r['status'] for r in reqs]}")

            # ================= TÍNH NĂNG NÂNG CAO (NC-1, 4, 5, 6, 7) với backend THẬT =================
            def items_of(data: Any) -> List[Dict[str, Any]]:
                return data.get("items", []) if isinstance(data, dict) else (data or [])

            # NC-1 + NC-4: 4 trường chính sách mới nằm trong chữ ký HMAC do backend thật tạo ra
            v_before = agent.get_live_agent_status()["policy_version"]
            st, _ = http("PUT", f"{base}/api/v1/policy/{child_id}", {
                "offline_weekday_limit_minutes": 12, "offline_weekend_limit_minutes": 20,
                "break_reminder_minutes": 25, "break_length_minutes": 6}, parent)
            lat = wait_until(lambda: agent.get_live_agent_status()["policy_version"] != v_before, 10)
            cached = agent.cache.load_cached_policy() or {}
            pol_mgr = agent.screen_time_manager.policy
            check("NC-1/NC-4: chính sách có 4 trường mới, chữ ký HMAC thật được agent chấp nhận",
                  st == 200 and lat is not None and cached.get("offline_weekday_limit_minutes") == 12
                  and cached.get("offline_weekend_limit_minutes") == 20 and pol_mgr.break_reminder_minutes == 25
                  and pol_mgr.break_length_minutes == 6,
                  f"HTTP {st}, v{v_before}->{agent.get_live_agent_status()['policy_version']}")
            check("NC-1: trạng thái cho giao diện trẻ nêu mức an toàn khi mất kết nối",
                  agent.get_live_agent_status()["offline_limit_minutes"] in (12, 20))

            # NC-4: nhắc nhở của phụ huynh tới máy trẻ qua WebSocket < 5 giây, xóa thì hủy
            st, rem = http("POST", f"{base}/api/v1/reminders/{child_id}",
                           {"title": "Làm bài Toán", "due_in_minutes": 20, "remind_before_minutes": [10, 5, 1]}, parent)
            lat = wait_until(lambda: any(r["title"] == "Làm bài Toán" for r in agent.reminders.snapshot()), 5)
            check("NC-4: nhắc nhở của phụ huynh tới máy trẻ < 5 giây", st == 201 and lat is not None,
                  f"{lat:.2f}s" if lat is not None else f"HTTP {st}")
            snap = [r for r in agent.reminders.snapshot() if r["title"] == "Làm bài Toán"]
            check("NC-4: đếm ngược đúng (~20 phút) và là loại của phụ huynh, trẻ không xóa được",
                  bool(snap) and 17 * 60 < snap[0]["remaining_seconds"] <= 20 * 60 and snap[0]["source"] == "PARENT"
                  and snap[0]["can_delete"] is False)
            http("DELETE", f"{base}/api/v1/reminders/{child_id}/{rem['id']}", None, parent)
            lat = wait_until(lambda: not any(r["title"] == "Làm bài Toán" for r in agent.reminders.snapshot()), 5)
            check("NC-4: phụ huynh xóa nhắc nhở thì máy trẻ cũng hủy < 5 giây", lat is not None)

            # NC-6: giờ tập trung
            t0 = time.time()
            st, _ = http("POST", f"{base}/api/v1/commands/{child_id}/urgent",
                         {"type": "FOCUS_START", "payload": {"minutes": 10, "reason": "E2E"}}, parent)
            lat = wait_until(lambda: agent.get_live_agent_status()["focus"]["active"], 5)
            focus = agent.get_live_agent_status()["focus"]
            check("NC-6: FOCUS_START tới agent < 5 giây, phiên do Bố/Mẹ đặt", st == 200 and lat is not None
                  and focus["started_by"] == "PARENT" and 590 <= focus["remaining_seconds"] <= 600, f"{lat:.2f}s" if lat is not None else f"HTTP {st}")
            code_s, body_s = ipc.stop_focus()
            check("NC-6: trẻ KHÔNG dừng được phiên do Bố/Mẹ đặt (403)", code_s == 403 and agent.focus.is_active(), str(code_s))
            http("POST", f"{base}/api/v1/commands/{child_id}/urgent", {"type": "FOCUS_STOP", "payload": {}}, parent)
            lat = wait_until(lambda: not agent.get_live_agent_status()["focus"]["active"], 5)
            check("NC-6: FOCUS_STOP tới agent < 5 giây", lat is not None, f"{lat:.2f}s" if lat is not None else "chưa dừng")

            # NC-7: nhiệm vụ -> trẻ báo xong -> phụ huynh duyệt -> ADD_TIME kèm task_id
            st, task = http("POST", f"{base}/api/v1/tasks/{child_id}", {"title": "Dọn phòng", "reward_minutes": 15}, parent)
            lat = wait_until(lambda: any(x["title"] == "Dọn phòng" for x in agent.cache.list_tasks()), 5)
            check("NC-7: nhiệm vụ tới máy trẻ < 5 giây", st == 201 and lat is not None, f"{lat:.2f}s" if lat is not None else f"HTTP {st}")
            task_id = task["id"] if isinstance(task, dict) else None
            code_c, _ = ipc._call("POST", "/ipc/tasks/claim", {"task_id": task_id, "note": "Con dọn xong rồi ạ"})
            st_l, lst = http("GET", f"{base}/api/v1/tasks/{child_id}", None, parent)
            claimed = wait_until(lambda: any(x["id"] == task_id and x["status"] == "CLAIMED"
                                             for x in items_of(http("GET", f"{base}/api/v1/tasks/{child_id}", None, parent)[1])), 8)
            check("NC-7: trẻ báo 'Con đã xong' lên tới server (gửi nền)", code_c == 200 and claimed is not None, f"IPC {code_c}")
            before = agent.get_live_agent_status()["remaining_entertainment_seconds"]
            st_r, _ = http("POST", f"{base}/api/v1/tasks/{child_id}/{task_id}/review",
                           {"status": "APPROVED", "note": "Giỏi lắm"}, parent)
            lat = wait_until(lambda: agent.get_live_agent_status()["remaining_entertainment_seconds"] >= before + 14 * 60, 5)
            check("NC-7: duyệt nhiệm vụ cộng đúng 15 phút vào hạn mức < 5 giây", st_r == 200 and lat is not None,
                  f"{lat:.2f}s" if lat is not None else f"HTTP {st_r}")
            tk = agent.cache.get_task(task_id) or {}
            check("NC-7: trẻ thấy 'Đã duyệt' kèm lời nhắn của phụ huynh", tk.get("status") == "APPROVED" and tk.get("parent_note") == "Giỏi lắm", str(tk))
            st_r2, _ = http("POST", f"{base}/api/v1/tasks/{child_id}/{task_id}/review", {"status": "APPROVED", "note": "lần hai"}, parent)
            check("NC-7: duyệt hai lần bị từ chối (409), không cộng giờ hai lần", st_r2 == 409, str(st_r2))

            # Chống chỉnh giờ: đối chiếu với giờ máy chủ thật qua nhịp tim
            manager = agent.screen_time_manager
            agent.sync_client.send_heartbeat()
            check("Giờ đúng: nhịp tim không làm đồng hồ tin cậy bị chỉnh (không báo nhầm)",
                  abs(manager.get_trusted_timestamp() - time.time()) < 5)
            manager._anchor_wall_time += 26 * 3600  # như khi chỉnh tới hơn một ngày rồi khởi động lại
            agent.sync_client.send_heartbeat()
            drift = abs(manager.get_trusted_timestamp() - time.time())
            check("Đồng hồ tin cậy bị đẩy tới 26 giờ được nhịp tim đưa về giờ máy chủ", drift < 5, f"lệch còn {drift:.1f}s")

            # Lời nhắn khẩn: phụ huynh -> máy con (qua WebSocket) -> trẻ trả lời -> phụ huynh thấy
            def server_message():
                rows = items_of(http("GET", f"{base}/api/v1/messages/{child_id}", None, parent)[1])
                return rows[0] if rows else {}

            st, _ = http("POST", f"{base}/api/v1/messages/{child_id}", {"text": "Xuống ăn cơm nhé con"}, parent)
            lat = wait_until(lambda: any(m["text"] == "Xuống ăn cơm nhé con" for m in ipc.get_messages()), 5)
            check("Lời nhắn khẩn tới máy con < 5 giây", st == 201 and lat is not None, f"{lat:.2f}s" if lat is not None else f"HTTP {st}")
            unread = ipc.get_messages()
            check("Lời nhắn khẩn: trẻ được thông báo, phụ huynh thấy 'đã tới máy'",
                  any(n.get("category") == "PARENT_MESSAGE_NT" for n in agent.tray_ui.get_notifications_since(0))
                  and bool(server_message().get("delivered_at")) and not server_message().get("read_at"))
            code_m, _ = ipc.ack_message(unread[0]["id"] if unread else 0, "ON_IT")
            seen_reply = wait_until(lambda: server_message().get("reply_code") == "ON_IT", 5)
            check("Lời nhắn khẩn: câu trả lời của trẻ lên tới phụ huynh < 5 giây", code_m == 200 and seen_reply is not None,
                  f"{seen_reply:.2f}s" if seen_reply is not None else f"IPC {code_m}")

            # Mục 1.1 backend: agent lỡ lệnh lúc ngoại tuyến vẫn nhận kết quả duyệt qua GET /device/requests
            with agent.cache._connect() as conn:
                conn.execute("UPDATE offline_requests SET status = 'PENDING', parent_note = '', resolved_ts = NULL")
                conn.commit()
            applied = agent.sync_client.fetch_and_apply_request_decisions()
            statuses = {r["status"] for r in agent.cache.list_requests()}
            check("Mục 1.1: kết quả duyệt/từ chối lấy lại qua /device/requests khi lỡ lệnh WebSocket",
                  applied >= 2 and statuses == {"APPROVED", "REJECTED"}, f"áp dụng {applied}, {sorted(statuses)}")
            check("Mục 1.1: chạy lại không áp dụng lặp (idempotent)", agent.sync_client.fetch_and_apply_request_decisions() == 0)

            # ---------------- Thu hồi thiết bị ----------------
            st, _ = http("POST", f"{base}/api/v1/enroll/revoke/{device_id}", None, parent)
            gone = wait_until(lambda: not agent.get_live_agent_status()["websocket_connected"], 10)
            check("Thu hồi thiết bị: server đóng WebSocket", st in (200, 204) and gone is not None, f"HTTP {st}")
            st, _ = http("POST", base + "/api/v1/heartbeat", {"device_id": device_id, "child_id": child_id}, {"Authorization": "Bearer " + creds["access_token"]})
            check("Token thiết bị đã thu hồi không dùng được nữa", st in (401, 403), str(st))

            # 2.2: AGENT phải nhận biết bị thu hồi, ngừng đồng bộ, nói rõ với trẻ, rồi ghép đôi lại được bằng mã mới
            agent.cache.save_device_credentials(  # ép token hết hạn để agent phải làm mới (như thực tế sau 15 phút)
                device_id=creds["device_id"], child_id=creds["child_id"], device_name=creds["device_name"],
                access_token=creds["access_token"], refresh_token=creds["refresh_token"], hmac_secret=creds["hmac_secret"],
                expires_in=0, child_view_token=creds.get("child_view_token", ""))
            result = agent.sync_client.send_heartbeat()
            check("2.2: agent nhận biết bị thu hồi (ngừng heartbeat, đặt cờ revoked)",
                  result is None and agent.sync_client.revoked is True and agent.get_live_agent_status()["device_revoked"] is True)
            check("2.2: trẻ được báo rõ bằng thông báo (không im lặng)",
                  any(n["category"] == "REVOKED_NT4" for n in agent.tray_ui.notifications_history))
            check("2.2: sau khi bị thu hồi agent không gọi server nữa", agent.sync_client.send_heartbeat() is None)
            st, code2 = http("POST", base + "/api/v1/enroll/generate-code", {"child_id": child_id, "consent_confirmed": True}, parent)
            pst2, pbody2 = ipc.pair(code2["code"], "PC-E2E-2")
            hb = wait_until(lambda: agent.sync_client.revoked is False and agent.sync_client.send_heartbeat() is not None, 10)
            check("2.2: ghép đôi lại bằng mã mới gỡ trạng thái thu hồi và đồng bộ lại",
                  pst2 == 201 and hb is not None and agent.get_live_agent_status()["is_paired"], f"{pst2} {pbody2}")
        finally:
            if agent is not None:
                agent.stop()
            backend.terminate()
            try:
                backend.wait(timeout=10)
            except subprocess.TimeoutExpired:
                backend.kill()

    failed = [r for r in RESULTS if not r[1]]
    print("=" * 72)
    print(f"KẾT QUẢ: {len(RESULTS) - len(failed)}/{len(RESULTS)} đạt")
    for name, _, detail in failed:
        print(f"   - LỖI: {name} {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
