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

from http.server import BaseHTTPRequestHandler, HTTPServer
import hmac
import json
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple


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
    Máy chủ IPC cục bộ chạy tại `127.0.0.1` trong tiến trình OGK-Agent Service.
    Xác thực mọi yêu cầu từ Tray UI bằng Header `X-Local-IPC-Token` (Mục 2.2).
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 18153,
        ipc_token: Optional[str] = None,
        get_status_cb: Optional[Callable[[], Dict[str, Any]]] = None,
        get_my_day_cb: Optional[Callable[[], Dict[str, Any]]] = None,
        submit_request_cb: Optional[Callable[[str, str, str], Dict[str, Any]]] = None,
    ):
        self.host = host
        self.port = port
        self.ipc_token = ipc_token or secrets.token_hex(24)
        self.get_status_cb = get_status_cb
        self.get_my_day_cb = get_my_day_cb
        self.submit_request_cb = submit_request_cb

        self._httpd: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.is_running = False

    def start(self) -> int:
        parent_server = self

        class _IPCHandler(BaseHTTPRequestHandler):
            def _check_auth(self) -> bool:
                client_token = self.headers.get("X-Local-IPC-Token", "")
                if not client_token or not hmac.compare_digest(client_token, parent_server.ipc_token):
                    self._send_json(401, {"error": "Unauthorized Local IPC Token"})
                    return False
                return True

            def _send_json(self, status_code: int, data: Any) -> None:
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                if not self._check_auth():
                    return
                if self.path == "/ipc/status":
                    status_data = parent_server.get_status_cb() if parent_server.get_status_cb else {}
                    self._send_json(200, status_data)
                elif self.path == "/ipc/my-day":
                    report_data = parent_server.get_my_day_cb() if parent_server.get_my_day_cb else {}
                    self._send_json(200, report_data)
                else:
                    self._send_json(404, {"error": "IPC Endpoint Not Found"})

            def do_POST(self):
                if not self._check_auth():
                    return
                if self.path == "/ipc/request":
                    length = int(self.headers.get("Content-Length", 0))
                    raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
                    try:
                        payload = json.loads(raw_body)
                        req_type = str(payload.get("request_type", "TIME_EXTENSION"))
                        subject = str(payload.get("subject", "15"))
                        reason = str(payload.get("reason", "Con xin thêm giờ học bài"))
                        if parent_server.submit_request_cb:
                            res = parent_server.submit_request_cb(req_type, subject, reason)
                        else:
                            res = {"status": "queued", "request_type": req_type, "subject": subject}
                        self._send_json(201, res)
                    except Exception as e:
                        self._send_json(400, {"error": str(e)})
                else:
                    self._send_json(404, {"error": "IPC Endpoint Not Found"})

            def log_message(self, format, *args):
                pass

        self._httpd = HTTPServer((self.host, self.port), _IPCHandler)
        self.port = self._httpd.server_port
        self.is_running = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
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
        return item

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
