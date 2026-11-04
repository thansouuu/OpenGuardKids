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

AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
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
            check("Đẩy lại không gửi trùng sự kiện", pushed2 == 0 and server_blocked() == count_before == 2, f"đẩy lại {pushed2} {pending2}, server {count_before} -> {server_blocked()}")
            st, summary = http("GET", f"{base}/api/v1/reports/{child_id}/summary?period=day", None, parent)
            reqs = summary.get("unlock_requests", []) if st == 200 else []
            check("Parent thấy yêu cầu xin giờ của trẻ trên server", {r["status"] for r in reqs if r["request_type"] == "TIME_EXTENSION"} == {"REJECTED", "APPROVED"}, f"{len(reqs)} yêu cầu: {[r['status'] for r in reqs]}")

            # ---------------- Thu hồi thiết bị ----------------
            st, _ = http("POST", f"{base}/api/v1/enroll/revoke/{device_id}", None, parent)
            gone = wait_until(lambda: not agent.get_live_agent_status()["websocket_connected"], 10)
            check("Thu hồi thiết bị: server đóng WebSocket", st in (200, 204) and gone is not None, f"HTTP {st}")
            st, _ = http("POST", base + "/api/v1/heartbeat", {"device_id": device_id, "child_id": child_id}, {"Authorization": "Bearer " + creds["access_token"]})
            check("Token thiết bị đã thu hồi không dùng được nữa", st in (401, 403), str(st))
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
