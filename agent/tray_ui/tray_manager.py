"""
Module: agent/tray_ui.py
Mục đích: Giao diện Khay hệ thống (Tray UI), Màn hình Minh bạch cho Trẻ ("Hôm nay em đã dùng gì")
          và Kênh giao tiếp IPC cục bộ (HTTP 127.0.0.1 có xác thực Local Token) giữa Service và User Session.
Tuân thủ nghiêm ngặt đặc tả đồ án (Mục 1 NT1-NT5, Mục 2.2, F1, F3, F4, F5):
1. NT1: Biểu tượng luôn hiển thị khi Agent chạy; phát thông báo minh bạch ngay khi Agent khởi động
        và cảnh báo trước 10, 5, 1 phút + ân hạn 60 giây lưu bài.
2. NT3: Nút 'Xin thêm giờ' và 'Con nghĩ trang này bị chặn nhầm' gửi yêu cầu trực tiếp tới phụ huynh.
3. NT4: Hiển thị rõ lý do khi ứng dụng/trang web bị chặn và ai đặt ra quy tắc đó.
4. NT5 & F3: Màn hình 'Hôm nay em đã dùng gì' và bảng 'Nhật ký thay đổi luật của phụ huynh' (Audit Log).
5. F5 (Chống lạm dụng - Anti-Stealth): Sản phẩm TUYỆT ĐỐI KHÔNG có chế độ ẩn.
   Nếu không thể hiển thị biểu tượng/giao diện minh bạch, Agent bắt buộc phải tự dừng ngay lập tức!
6. Mục 2.2: Giao tiếp giữa Service (LocalSystem) và Tray UI (User Session) qua HTTP 127.0.0.1 có token cục bộ.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import logging
import mimetypes
import os
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

logger = logging.getLogger("ogk.agent.ipc")


class AntiAbuseVisibilityError(RuntimeError):
    """
    Ngoại lệ bắn ra theo quy định Chống lạm dụng (Mục F5 BẮT BUỘC):
    'Sản phẩm không được có chế độ ẩn. Nếu không thể hiển thị biểu tượng, agent phải tự dừng.'
    """


# ==============================================================================
# 1. MÁY CHỦ & CLIENT GIAO TIẾP IPC CỤC BỘ CÓ TOKEN BẢO VỆ (MỤC 2.2)
# ==============================================================================

class LocalIPCServer:
    """
    Máy chủ IPC cục bộ chạy tại `127.0.0.1` trong tiến trình OGK-Agent.
    - Mọi endpoint `/ipc/*` yêu cầu Header `X-Local-IPC-Token` (Mục 2.2).
    - Đa luồng (`ThreadingHTTPServer`) và có timeout socket: một kết nối treo không làm nghẽn các yêu cầu khác (AG-08).
    - Từ chối yêu cầu có `Host` lạ (chống DNS rebinding từ trang web bên ngoài).
    - Phục vụ bản build giao diện trẻ (React của TV3) từ `static_dir` tại `/` và `/assets/*` (không cần token,
      chỉ chứa file tĩnh; dữ liệu nhạy cảm luôn nằm sau `/ipc/*`).

    Endpoint:
      GET  /ipc/status                       trạng thái agent (đồng hồ, khóa, phiên bản chính sách...)
      GET  /ipc/my-day                       "Hôm nay con đã dùng gì" + nhật ký đổi luật (NT5, F3)
      POST /ipc/request                      trẻ gửi yêu cầu xin thêm giờ / báo chặn nhầm (NT3)
      POST /ipc/pair                         nhập mã ghép đôi 8 ký tự lúc cài đặt (chỉ khi chưa ghép đôi)
      GET  /ipc/notifications?since=<ts>     thông báo cho trẻ (cảnh báo 10/5/1 phút, lý do bị chặn, lệnh từ phụ huynh)
      GET  /ipc/audit                        nhật ký thay đổi luật của phụ huynh (NT5)
      GET  /ipc/blocked                      các mục vừa bị chặn kèm lý do và người đặt luật (NT4)
      GET  /ipc/requests                     yêu cầu của trẻ + trạng thái + lời nhắn của phụ huynh (NT3)
      GET  /ipc/reminders                    nhắc nhở của Bố/Mẹ và do trẻ tự đặt, kèm đếm ngược (NC-4)
      POST /ipc/reminders                    trẻ tự đặt nhắc nhở {title, minutes}, chỉ lưu trên máy này (NC-4)
      POST /ipc/reminders/{id}/done          trẻ bấm "Con đã xong" (NC-4)
      GET  /ipc/tasks                        nhiệm vụ thưởng giờ (NC-7)
      POST /ipc/tasks/claim                  trẻ báo "Con đã xong" nhiệm vụ {task_id, note} (NC-7)
      POST /ipc/focus                        trẻ tự bắt đầu giờ tập trung {minutes} (NC-6)
      POST /ipc/focus/stop                   trẻ dừng giờ tập trung do chính mình đặt (NC-6)
      POST /ipc/tray-status                  tray báo biểu tượng đã hiển thị hay không (F5 chống chạy ẩn)
    """

    MAX_BODY_BYTES = 64 * 1024
    REQUEST_TIMEOUT_SECONDS = 5.0

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 18153,
        ipc_token: Optional[str] = None,
        get_status_cb: Optional[Callable[[], Dict[str, Any]]] = None,
        get_my_day_cb: Optional[Callable[[], Dict[str, Any]]] = None,
        submit_request_cb: Optional[Callable[[str, str, str], Dict[str, Any]]] = None,
        pair_cb: Optional[Callable[[str, str], Dict[str, Any]]] = None,
        get_notifications_cb: Optional[Callable[[int], List[Dict[str, Any]]]] = None,
        get_audit_cb: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        get_blocked_cb: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        get_requests_cb: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        get_reminders_cb: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        add_reminder_cb: Optional[Callable[[str, Any], Dict[str, Any]]] = None,
        done_reminder_cb: Optional[Callable[[Any], Dict[str, Any]]] = None,
        get_tasks_cb: Optional[Callable[[], List[Dict[str, Any]]]] = None,
        claim_task_cb: Optional[Callable[[Any, str], Dict[str, Any]]] = None,
        focus_start_cb: Optional[Callable[[Any], Dict[str, Any]]] = None,
        focus_stop_cb: Optional[Callable[[], Dict[str, Any]]] = None,
        tray_status_cb: Optional[Callable[[bool], Dict[str, Any]]] = None,
        static_dir: Optional[str] = None,
    ):
        self.host = host
        self.port = port
        self.ipc_token = ipc_token or secrets.token_hex(24)
        self.get_status_cb = get_status_cb
        self.get_my_day_cb = get_my_day_cb
        self.submit_request_cb = submit_request_cb
        self.pair_cb = pair_cb
        self.get_notifications_cb = get_notifications_cb
        self.get_audit_cb = get_audit_cb
        self.get_blocked_cb = get_blocked_cb
        self.get_requests_cb = get_requests_cb
        self.get_reminders_cb = get_reminders_cb
        self.add_reminder_cb = add_reminder_cb
        self.done_reminder_cb = done_reminder_cb
        self.get_tasks_cb = get_tasks_cb
        self.claim_task_cb = claim_task_cb
        self.focus_start_cb = focus_start_cb
        self.focus_stop_cb = focus_stop_cb
        self.tray_status_cb = tray_status_cb
        self.static_dir = static_dir

        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.is_running = False

    def start(self) -> int:
        parent_server = self

        class _IPCHandler(BaseHTTPRequestHandler):
            # Socket timeout cho mỗi kết nối: kết nối treo/chậm bị cắt, không giữ luồng mãi
            timeout = LocalIPCServer.REQUEST_TIMEOUT_SECONDS

            # ---------------- tiện ích ----------------
            def _send_json(self, status_code: int, data: Any) -> None:
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(raw)

            def _host_ok(self) -> bool:
                host_header = (self.headers.get("Host") or "").strip().lower()
                allowed = {
                    f"127.0.0.1:{parent_server.port}",
                    f"localhost:{parent_server.port}",
                    "127.0.0.1",
                    "localhost",
                }
                return host_header in allowed

            def _check_auth(self) -> bool:
                client_token = self.headers.get("X-Local-IPC-Token", "")
                if not client_token or not hmac.compare_digest(client_token, parent_server.ipc_token):
                    self._send_json(401, {"error": "Unauthorized Local IPC Token"})
                    return False
                return True

            def _read_json_body(self) -> Optional[Dict[str, Any]]:
                """Đọc body JSON an toàn. Trả None (đã gửi lỗi 400/413) nếu không hợp lệ."""
                raw_len = self.headers.get("Content-Length", "0") or "0"
                try:
                    length = int(raw_len)
                except (TypeError, ValueError):
                    self._send_json(400, {"error": "Content-Length không hợp lệ"})
                    return None
                if length < 0:
                    self._send_json(400, {"error": "Content-Length không hợp lệ"})
                    return None
                if length > LocalIPCServer.MAX_BODY_BYTES:
                    self._send_json(413, {"error": "Nội dung yêu cầu quá lớn"})
                    return None
                try:
                    body = self.rfile.read(length).decode("utf-8") if length else "{}"
                    payload = json.loads(body or "{}")
                except (UnicodeDecodeError, ValueError):
                    self._send_json(400, {"error": "Body không phải JSON hợp lệ"})
                    return None
                if not isinstance(payload, dict):
                    self._send_json(400, {"error": "Body phải là một đối tượng JSON"})
                    return None
                return payload

            def _serve_static(self, url_path: str) -> None:
                root = parent_server.static_dir
                if not root or not os.path.isdir(root):
                    self._send_json(404, {"error": "Chưa có bản build giao diện trẻ (agent/tray_ui/web/)."})
                    return
                rel = url_path.lstrip("/") or "index.html"
                root_real = os.path.realpath(root)
                target = os.path.realpath(os.path.join(root_real, rel))
                # Chống path traversal: file phải nằm trong thư mục static
                if target != root_real and not target.startswith(root_real + os.sep):
                    self._send_json(404, {"error": "Not Found"})
                    return
                if os.path.isdir(target):
                    target = os.path.join(target, "index.html")
                if not os.path.isfile(target):
                    self._send_json(404, {"error": "Not Found"})
                    return
                ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
                with open(target, "rb") as fh:
                    raw = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or ctype.endswith("javascript") else ""))
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(raw)

            def _run(self, fn: Callable[[], None]) -> None:
                try:
                    fn()
                except (BrokenPipeError, ConnectionError, TimeoutError):
                    pass  # client đã đóng kết nối
                except Exception:
                    logger.exception("IPC xử lý %s %s thất bại", self.command, self.path)
                    try:
                        self._send_json(500, {"error": "Lỗi nội bộ của OGK-Agent"})
                    except Exception:
                        pass

            # ---------------- GET ----------------
            def do_GET(self):
                self._run(self._handle_get)

            def _handle_get(self):
                if not self._host_ok():
                    self._send_json(403, {"error": "Host không được phép"})
                    return
                parsed = urlparse(self.path)
                path = parsed.path
                if not path.startswith("/ipc/"):
                    self._serve_static(path)
                    return
                if not self._check_auth():
                    return
                query = parse_qs(parsed.query)

                if path == "/ipc/status":
                    self._send_json(200, parent_server.get_status_cb() if parent_server.get_status_cb else {})
                elif path == "/ipc/my-day":
                    self._send_json(200, parent_server.get_my_day_cb() if parent_server.get_my_day_cb else {})
                elif path == "/ipc/notifications":
                    try:
                        since = int((query.get("since") or ["0"])[0])
                    except ValueError:
                        since = 0
                    items = parent_server.get_notifications_cb(since) if parent_server.get_notifications_cb else []
                    self._send_json(200, {"items": items})
                elif path == "/ipc/audit":
                    items = parent_server.get_audit_cb() if parent_server.get_audit_cb else []
                    self._send_json(200, {"items": items})
                elif path == "/ipc/blocked":
                    items = parent_server.get_blocked_cb() if parent_server.get_blocked_cb else []
                    self._send_json(200, {"items": items})
                elif path == "/ipc/requests":
                    items = parent_server.get_requests_cb() if parent_server.get_requests_cb else []
                    self._send_json(200, {"items": items})
                elif path == "/ipc/reminders":
                    items = parent_server.get_reminders_cb() if parent_server.get_reminders_cb else []
                    self._send_json(200, {"items": items})
                elif path == "/ipc/tasks":
                    items = parent_server.get_tasks_cb() if parent_server.get_tasks_cb else []
                    self._send_json(200, {"items": items})
                else:
                    self._send_json(404, {"error": "IPC Endpoint Not Found"})

            # ---------------- POST ----------------
            def do_POST(self):
                self._run(self._handle_post)

            def _handle_post(self):
                if not self._host_ok():
                    self._send_json(403, {"error": "Host không được phép"})
                    return
                path = urlparse(self.path).path
                if not path.startswith("/ipc/"):
                    self._send_json(404, {"error": "IPC Endpoint Not Found"})
                    return
                if not self._check_auth():
                    return
                payload = self._read_json_body()
                if payload is None:
                    return

                if path == "/ipc/request":
                    req_type = str(payload.get("request_type", "TIME_EXTENSION"))
                    subject = str(payload.get("subject", "15"))
                    reason = str(payload.get("reason", "Con xin thêm giờ học bài"))
                    if parent_server.submit_request_cb:
                        res = parent_server.submit_request_cb(req_type, subject, reason)
                    else:
                        res = {"status": "queued", "request_type": req_type, "subject": subject}
                    self._send_json(201, res)
                elif path == "/ipc/pair":
                    if not parent_server.pair_cb:
                        self._send_json(404, {"error": "Ghép đôi chưa được hỗ trợ"})
                        return
                    try:
                        res = parent_server.pair_cb(
                            str(payload.get("code", "")),
                            str(payload.get("device_name", "")),
                        )
                    except (ValueError, RuntimeError) as exc:
                        self._send_json(400, {"error": str(exc)})
                        return
                    self._send_json(201, res)
                elif path in ("/ipc/reminders", "/ipc/tasks/claim", "/ipc/focus", "/ipc/focus/stop") or path.startswith("/ipc/reminders/"):
                    self._handle_feature_post(path, payload)
                elif path == "/ipc/tray-status":
                    visible = bool(payload.get("visible", False))
                    res = parent_server.tray_status_cb(visible) if parent_server.tray_status_cb else {"ok": True}
                    self._send_json(200, res)
                else:
                    self._send_json(404, {"error": "IPC Endpoint Not Found"})

            def _handle_feature_post(self, path: str, payload: Dict[str, Any]) -> None:
                """Tính năng nâng cao (NC-4, NC-6, NC-7). ValueError -> 400, PermissionError -> 403 (thông điệp thân thiện)."""
                try:
                    if path == "/ipc/reminders" and parent_server.add_reminder_cb:
                        self._send_json(201, parent_server.add_reminder_cb(str(payload.get("title", "")), payload.get("minutes")))
                    elif path.startswith("/ipc/reminders/") and path.endswith("/done") and parent_server.done_reminder_cb:
                        rid = path[len("/ipc/reminders/"):-len("/done")]
                        self._send_json(200, parent_server.done_reminder_cb(rid))
                    elif path == "/ipc/tasks/claim" and parent_server.claim_task_cb:
                        self._send_json(200, parent_server.claim_task_cb(payload.get("task_id"), str(payload.get("note", ""))))
                    elif path == "/ipc/focus" and parent_server.focus_start_cb:
                        self._send_json(201, parent_server.focus_start_cb(payload.get("minutes")))
                    elif path == "/ipc/focus/stop" and parent_server.focus_stop_cb:
                        self._send_json(200, parent_server.focus_stop_cb())
                    else:
                        self._send_json(404, {"error": "IPC Endpoint Not Found"})
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})

            def log_message(self, format, *args):
                pass

        class _Server(ThreadingHTTPServer):
            daemon_threads = True

        self._httpd = _Server((self.host, self.port), _IPCHandler)
        self.port = self._httpd.server_port
        self.is_running = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="ogk-ipc-server", daemon=True)
        self._thread.start()
        return self.port

    def stop(self) -> None:
        self.is_running = False
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread:
            self._thread.join(timeout=2.0)


class LocalIPCClient:
    """Client trong phiên người dùng (Tray UI) gọi sang Service qua `127.0.0.1` kèm `X-Local-IPC-Token`."""

    def __init__(self, port: int, ipc_token: str, host: str = "127.0.0.1"):
        self.base_url = f"http://{host}:{port}"
        self.ipc_token = ipc_token

    def _call(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Tuple[int, Any]:
        headers = {
            "X-Local-IPC-Token": self.ipc_token,
            "Content-Type": "application/json",
        }
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                return (resp.status, json.loads(resp.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            return (e.code, {"error": e.read().decode("utf-8", errors="ignore")})
        except Exception as e:
            return (0, {"error": str(e)})

    def get_status(self) -> Dict[str, Any]:
        code, data = self._call("GET", "/ipc/status")
        return data if code == 200 else {}

    def get_my_day_report(self) -> Dict[str, Any]:
        code, data = self._call("GET", "/ipc/my-day")
        return data if code == 200 else {}

    def send_child_request(self, request_type: str, subject: str, reason: str) -> Tuple[int, Any]:
        return self._call(
            "POST",
            "/ipc/request",
            payload={"request_type": request_type, "subject": subject, "reason": reason},
        )

    def get_notifications(self, since: int = 0) -> List[Dict[str, Any]]:
        code, data = self._call("GET", f"/ipc/notifications?since={int(since)}")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_audit(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/audit")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_blocked(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/blocked")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_requests(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/requests")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_reminders(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/reminders")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def add_reminder(self, title: str, minutes: int) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/reminders", payload={"title": title, "minutes": minutes})

    def finish_reminder(self, reminder_id: Any) -> Tuple[int, Any]:
        return self._call("POST", f"/ipc/reminders/{int(reminder_id)}/done", payload={})

    def get_tasks(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/tasks")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def claim_task(self, task_id: Any, note: str = "") -> Tuple[int, Any]:
        return self._call("POST", "/ipc/tasks/claim", payload={"task_id": task_id, "note": note})

    def start_focus(self, minutes: int) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/focus", payload={"minutes": minutes})

    def stop_focus(self) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/focus/stop", payload={})

    def pair(self, code: str, device_name: str = "") -> Tuple[int, Any]:
        return self._call("POST", "/ipc/pair", payload={"code": code, "device_name": device_name})

    def report_tray_status(self, visible: bool) -> Tuple[int, Any]:
        """Tray báo cho service biết biểu tượng khay đã hiển thị hay chưa (F5)."""
        return self._call("POST", "/ipc/tray-status", payload={"visible": bool(visible)})


# ==============================================================================
# 2. TRÌNH QUẢN LÝ BIỂU TƯỢNG KHAY HỆ THỐNG & CHỐNG LẠM DỤNG (NT1, NT3, NT4, NT5, F5)
# ==============================================================================

class TrayUIManager:
    """
    Quản lý biểu tượng khay hệ thống (Tray Icon), thông báo minh bạch (NT1),
    nút xin thêm giờ / báo chặn nhầm (NT3), và cơ chế tự dừng khi không hiển thị được biểu tượng (F5).
    """

    def __init__(
        self,
        ipc_client: Optional[LocalIPCClient] = None,
        hidden_mode: bool = False,
        can_display_icon: bool = True,
        on_self_stop_callback: Optional[Callable[[str], None]] = None,
    ):
        self.ipc_client = ipc_client
        self.hidden_mode = hidden_mode
        self.can_display_icon = can_display_icon
        self.on_self_stop_callback = on_self_stop_callback

        self.is_icon_visible: bool = False
        self.startup_notification_shown: bool = False
        self.notifications_history: List[Dict[str, Any]] = []

    def enforce_anti_stealth_and_start(self) -> bool:
        """
        Kiểm tra nghiêm ngặt điều kiện hiển thị minh bạch theo Mục F5 & Nguyên tắc NT1:
        'Sản phẩm không được có chế độ ẩn. Nếu không thể hiển thị biểu tượng, agent phải tự dừng.'
        """
        if self.hidden_mode or not self.can_display_icon:
            self.is_icon_visible = False
            stop_reason = (
                "Chống lạm dụng (Mục F5): OpenGuard Kids cấm tuyệt đối chế độ chạy ẩn! "
                "Không thể hiển thị biểu tượng khay hệ thống nên Agent tự động dừng hoạt động."
            )
            if self.on_self_stop_callback:
                self.on_self_stop_callback(stop_reason)
            raise AntiAbuseVisibilityError(stop_reason)

        self.is_icon_visible = True
        self.notify(
            title="🛡️ OpenGuard Kids đang đồng hành cùng con (NT1)",
            message=(
                "Hệ thống hỗ trợ quản lý thời gian và lọc web an toàn đã khởi động minh bạch. "
                "Ứng dụng chỉ tính thời gian sử dụng thực tế, tuyệt đối không chụp màn hình hay ghi phím gõ."
            ),
            category="STARTUP_NT1",
        )
        self.startup_notification_shown = True
        return True

    def notify(self, title: str, message: str, category: str = "INFO") -> Dict[str, Any]:
        """Ghi nhận và hiển thị thông báo minh bạch cho trẻ trên khay hệ thống."""
        item = {
            "ts": int(time.time()),
            "title": title,
            "message": message,
            "category": category,
        }
        self.notifications_history.append(item)
        # Giữ tối đa 200 thông báo gần nhất để không phình RAM khi agent chạy nhiều ngày
        if len(self.notifications_history) > 200:
            del self.notifications_history[: len(self.notifications_history) - 200]
        return item

    def get_notifications_since(self, since_ts: int = 0) -> List[Dict[str, Any]]:
        """Thông báo có ts > since_ts (cho GET /ipc/notifications)."""
        return [dict(n) for n in self.notifications_history if int(n.get("ts", 0)) > int(since_ts)]

    def notify_quota_warning(self, remaining_minutes: int, warning_type: str = "BUDGET_LOW") -> Dict[str, Any]:
        """Cảnh báo trước 10, 5 và 1 phút hoặc thông báo ân hạn 60 giây lưu bài (NT1 & F1)."""
        if warning_type == "CURFEW_APPROACHING":
            msg = f"Chỉ còn {remaining_minutes} phút nữa là đến khung giờ nghỉ ngơi. Con nhớ chuẩn bị lưu bài nhé!"
        elif remaining_minutes <= 1:
            msg = (
                "Chỉ còn 1 phút giải trí! Hệ thống sẽ dành thêm 60 giây ân hạn "
                "để con kịp lưu tài liệu hoặc bấm 'Xin thêm giờ' nếu đang làm dở bài."
            )
        else:
            msg = f"Thời gian giải trí hôm nay còn {remaining_minutes} phút. Con có thể bấm 'Xin thêm giờ' nếu cần nhé!"

        return self.notify(
            title=f"⏰ Thông báo thời gian (Còn {remaining_minutes} phút)",
            message=msg,
            category="QUOTA_WARNING_NT1",
        )

    def notify_explainable_block(self, target_subject: str, reason: str, rule_owner: str = "Phụ huynh") -> Dict[str, Any]:
        """
        Thông báo giải thích rõ lý do khi chặn ứng dụng hoặc trang web (NT4 BẮT BUỘC):
        'Khi chặn ứng dụng hoặc trang web, hiển thị lý do và ai đặt ra luật đó; không im lặng.'
        """
        return self.notify(
            title=f"🌱 Giải thích quy tắc hạn chế: {target_subject}",
            message=f"Lý do: {reason} | Người đặt quy tắc: {rule_owner}. Con có thể gửi ý kiến nếu bị chặn nhầm.",
            category="EXPLAINABLE_BLOCK_NT4",
        )

    def request_more_time(self, minutes: int = 15, reason: str = "Con xin thêm 15 phút để hoàn thành bài tập") -> Tuple[int, Any]:
        """Nút 'Xin thêm giờ' dành cho trẻ trên Tray UI (NT3)."""
        if not self.ipc_client:
            raise RuntimeError("Chưa kết nối kênh IPC cục bộ tới OGK-Agent Service.")
        return self.ipc_client.send_child_request("TIME_EXTENSION", str(minutes), reason)

    def report_misblocked_domain(self, domain: str, reason: str = "Trang web này phục vụ bài học ở trường của con") -> Tuple[int, Any]:
        """Nút 'Con nghĩ trang này bị chặn nhầm' dành cho trẻ trên Tray UI (NT3)."""
        if not self.ipc_client:
            raise RuntimeError("Chưa kết nối kênh IPC cục bộ tới OGK-Agent Service.")
        return self.ipc_client.send_child_request("UNBLOCK_DOMAIN", domain, reason)
