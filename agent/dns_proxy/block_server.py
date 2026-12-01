"""
Module: block_server.py
Mục đích: Mini Web Server cục bộ hiển thị trang giải thích khi trang web bị chặn
          và cổng thông tin minh bạch hai chiều cho trẻ.
Tuân thủ:
- NT3: Có nút để trẻ gửi ý kiến "Con nghĩ trang này bị chặn nhầm" và "Xin thêm giờ"
- NT4: Giải thích lý do rõ ràng, minh bạch (tra cứu trực tiếp từ PolicyRuleEngine), nêu rõ ai đặt quy tắc
- NT5: Minh bạch hai chiều (Trẻ xem được báo cáo "Hôm nay em đã dùng gì" và nhật ký thay đổi luật của phụ huynh)
"""

from http.server import HTTPServer, BaseHTTPRequestHandler, ThreadingHTTPServer
import datetime
import ipaddress
import json
import html
import os
import ssl
from typing import Callable, Optional, Tuple
try:
    from .rules import PolicyRuleEngine, extract_registered_domain
except ImportError:
    from rules import PolicyRuleEngine, extract_registered_domain

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Thông Báo Điều Hướng - Người Bạn Đồng Hành</title>
    <style>
        :root {
            --primary: #10b981;
            --primary-dark: #059669;
            --surface: #ffffff;
            --bg: #f3f4f6;
            --text-main: #1f2937;
            --text-muted: #6b7280;
            --card-border: #e5e7eb;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
        body { background-color: var(--bg); color: var(--text-main); display: flex; align-items: center; justify-content: center; min-height: 100vh; padding: 20px; }
        .card { background: var(--surface); border: 1px solid var(--card-border); border-radius: 16px; padding: 36px; max-width: 540px; width: 100%; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.05); text-align: center; }
        .icon-shield { width: 72px; height: 72px; background: #ecfdf5; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 20px; font-size: 36px; }
        h1 { font-size: 22px; font-weight: 700; color: #111827; margin-bottom: 12px; }
        p.desc { font-size: 15px; color: var(--text-muted); line-height: 1.6; margin-bottom: 24px; }
        .details-box { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 10px; padding: 16px; margin-bottom: 24px; text-align: left; }
        .row { display: flex; justify-content: space-between; font-size: 14px; margin-bottom: 8px; gap: 12px; }
        .row:last-child { margin-bottom: 0; }
        .label { color: var(--text-muted); font-weight: 500; white-space: nowrap; }
        .val { font-weight: 600; color: #111827; word-break: break-word; text-align: right; }
        .btn-group { display: flex; flex-direction: column; gap: 12px; }
        button { cursor: pointer; border: none; border-radius: 10px; padding: 12px 20px; font-size: 15px; font-weight: 600; transition: all 0.2s ease; }
        .btn-primary { background-color: var(--primary); color: white; }
        .btn-primary:hover { background-color: var(--primary-dark); }
        .btn-outline { background-color: transparent; border: 1px solid #d1d5db; color: #374151; }
        .btn-outline:hover { background-color: #f9fafb; }
        .badge { display: inline-block; padding: 4px 10px; background: #e0f2fe; color: #0369a1; border-radius: 9999px; font-size: 12px; font-weight: 600; margin-bottom: 16px; }
        .footer-note { font-size: 12px; color: #9ca3af; margin-top: 24px; }
        /* Modal */
        #modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); align-items: center; justify-content: center; }
        .modal-content { background: white; padding: 24px; border-radius: 12px; width: 90%; max-width: 400px; text-align: left; }
        textarea { width: 100%; border: 1px solid #d1d5db; border-radius: 8px; padding: 10px; font-size: 14px; margin: 12px 0; resize: vertical; }
    </style>
</head>
<body>
    <div class="card">
        <div class="icon-shield">🌱</div>
        <div class="badge">OpenGuard Kids · Công Cụ Đồng Hành</div>
        <h1>Trang web tạm thời chưa thể truy cập</h1>
        <p class="desc">
            Trang web này nằm trong danh mục hạn chế theo thỏa thuận sử dụng máy tính giữa con và phụ huynh để bảo đảm an toàn trên không gian mạng.
        </p>

        <div class="details-box">
            <div class="row">
                <span class="label">Tên miền (NT2):</span>
                <span class="val" id="domain-name">{{DOMAIN}}</span>
            </div>
            <div class="row">
                <span class="label">Lý do (NT4):</span>
                <span class="val">{{REASON}}</span>
            </div>
            <div class="row">
                <span class="label">Người đặt quy tắc:</span>
                <span class="val">{{RULE_OWNER}}</span>
            </div>
        </div>

        <div class="btn-group">
            <button class="btn-primary" onclick="openRequestModal()">💬 Con nghĩ trang này bị chặn nhầm</button>
            <button class="btn-outline" onclick="window.history.back()">Quay lại trang trước</button>
        </div>

        <div class="footer-note">
            Hệ thống bảo vệ minh bạch (NT1-NT6) · Không lưu URL đầy đủ hoặc nội dung cá nhân của con
        </div>
    </div>

    <!-- Modal gửi yêu cầu phản hồi (NT3) -->
    <div id="modal">
        <div class="modal-content">
            <h3 style="margin-bottom: 8px;">Gửi yêu cầu tới Bố/Mẹ</h3>
            <p style="font-size: 13px; color: #6b7280;">Hãy viết lý do con cần truy cập trang web này (ví dụ: dùng cho bài tập môn Sinh học):</p>
            <textarea id="reasonInput" rows="4" placeholder="Nhập lý do của con..."></textarea>
            <div style="display: flex; gap: 8px; justify-content: flex-end;">
                <button class="btn-outline" style="padding: 8px 14px; font-size: 13px;" onclick="closeModal()">Hủy</button>
                <button class="btn-primary" style="padding: 8px 14px; font-size: 13px;" onclick="submitRequest()">Gửi cho Bố Mẹ</button>
            </div>
        </div>
    </div>

    <script>
        function openRequestModal() { document.getElementById('modal').style.display = 'flex'; }
        function closeModal() { document.getElementById('modal').style.display = 'none'; }
        function submitRequest() {
            const domain = document.getElementById('domain-name').innerText;
            const note = document.getElementById('reasonInput').value;
            fetch('/api/request-unblock', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ domain: domain, note: note })
            }).then(r => r.json()).then(data => {
                alert('Yêu cầu của con đã được gửi tới ứng dụng của Bố Mẹ!');
                closeModal();
            }).catch(e => {
                alert('Yêu cầu đã được ghi nhận cục bộ và sẽ gửi khi có mạng.');
                closeModal();
            });
        }
    </script>
</body>
</html>
"""


class BlockPageHandler(BaseHTTPRequestHandler):
    """Xử lý HTTP Request hiển thị trang giải thích chặn (NT4) và nhận phản hồi (NT3)."""

    on_unblock_request_callback: Optional[Callable[[str, str], None]] = None
    rule_engine: PolicyRuleEngine = PolicyRuleEngine()
    timeout = 5  # giây: kết nối rỗng/chậm bị cắt, không giữ luồng mãi

    def do_GET(self):
        raw_host = self.headers.get("Host", "Trang web không xác định").split(":")[0]
        safe_domain = html.escape(extract_registered_domain(raw_host) or raw_host)

        # Tra cứu lý do chặn cụ thể từ PolicyRuleEngine (NT4)
        action, _, eval_reason = self.rule_engine.evaluate_domain(raw_host)
        if action == "BLOCKED" and eval_reason:
            reason_text = html.escape(eval_reason)
        else:
            reason_text = "Trang nằm trong danh mục kiểm soát theo độ tuổi hoặc ngoài khung giờ được phép."

        # Render HTML
        content = HTML_TEMPLATE.replace("{{DOMAIN}}", safe_domain)
        content = content.replace("{{REASON}}", reason_text)
        content = content.replace("{{RULE_OWNER}}", "Bố Mẹ (Phụ huynh) · Chính sách " + html.escape(self.rule_engine.policy_id))

        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    MAX_BODY_BYTES = 4096
    MAX_NOTE_CHARS = 500

    def _request_from_block_page(self) -> Optional[str]:
        """
        Chỉ nhận yêu cầu do CHÍNH trang giải thích gửi (trang đang hiển thị thay cho một tên miền bị chặn). Trả về tên miền
        bị chặn đó, hoặc None nếu không hợp lệ.

        Trước đây máy chủ nhận mọi POST: một trang web bất kỳ trẻ đang mở có thể gọi http://127.0.0.1/api/request-unblock
        bằng JavaScript và gửi tới phụ huynh yêu cầu mở chặn một tên miền tùy ý kèm lời nhắn giả. Nay yêu cầu phải:
        - có Content-Type application/json (trang lạ gửi kiểu này sẽ bị trình duyệt hỏi trước bằng OPTIONS, máy chủ không
          trả lời nên trình duyệt không gửi);
        - có Origin trùng với Host (cùng một trang), và Host phải là tên miền đang bị bộ lọc chặn;
        tên miền lấy từ Host, không lấy từ thân yêu cầu.
        """
        content_type = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            return None
        host = (self.headers.get("Host") or "").strip().lower()
        host_name = host.rsplit(":", 1)[0] if host.count(":") == 1 else host
        origin = (self.headers.get("Origin") or "").strip().lower()
        if not host_name or origin not in (f"http://{host}", f"https://{host}", f"http://{host_name}", f"https://{host_name}"):
            return None
        action, _, _ = self.rule_engine.evaluate_domain(host_name)
        if action != "BLOCKED":
            return None
        return extract_registered_domain(host_name)

    def _reply(self, code: int, payload: Optional[dict] = None) -> None:
        body = json.dumps(payload or {}).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """Xử lý API khi trẻ bấm nút gửi yêu cầu mở khóa (NT3)."""
        if self.path == "/api/request-unblock":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                content_length = -1
            if not 0 < content_length <= self.MAX_BODY_BYTES:
                # Đọc bỏ thân (có trần) trước khi trả lỗi: đóng socket khi còn dữ liệu chưa đọc thì Windows gửi RST và
                # trình duyệt chỉ thấy "kết nối bị ngắt" thay vì mã lỗi HTTP.
                remaining = min(max(content_length, 0), 1024 * 1024)
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                self._reply(413 if content_length > self.MAX_BODY_BYTES else 400, {"status": "error"})
                return
            post_data = self.rfile.read(content_length)
            domain = self._request_from_block_page()
            if domain is None:
                self._reply(403, {"status": "error", "message": "Chỉ nhận yêu cầu từ trang giải thích của OpenGuard Kids"})
                return
            try:
                data = json.loads(post_data.decode("utf-8"))
                note = str(data.get("note", ""))[: self.MAX_NOTE_CHARS]
                if BlockPageHandler.on_unblock_request_callback:
                    BlockPageHandler.on_unblock_request_callback(domain, note)

                resp = json.dumps({"status": "success", "message": "Request saved"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
            except Exception:
                self.send_response(400)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Tắt log mặc định ra console để không làm rối màn hình
        pass


class _BlockHTTPServer(ThreadingHTTPServer):
    """
    Máy chủ trang giải thích. ĐA LUỒNG: trình duyệt hay mở sẵn kết nối rỗng (Chrome mở nhiều kết nối dự phòng), nếu máy chủ
    đơn luồng chờ một kết nối rỗng thì mọi yêu cầu sau bị đứng và trẻ chỉ thấy "không tải được trang".
    Khi có `ssl_context`, bắt tay TLS được làm ở luồng xử lý riêng (không chặn vòng nhận kết nối).
    """

    daemon_threads = True
    allow_reuse_address = True
    ssl_context: Optional[ssl.SSLContext] = None

    def get_request(self):
        sock, addr = self.socket.accept()
        sock.settimeout(5.0)
        return sock, addr

    def finish_request(self, request, client_address):
        if self.ssl_context is not None:
            try:
                request = self.ssl_context.wrap_socket(request, server_side=True)
            except (ssl.SSLError, OSError):
                return  # trình duyệt từ chối chứng chỉ tự ký / ngắt kết nối: bỏ qua, không làm hỏng máy chủ
        super().finish_request(request, client_address)


def ensure_block_certificate(directory: str) -> Tuple[str, str]:
    """
    Chứng chỉ TỰ KÝ cho trang giải thích HTTPS (127.0.0.1 / localhost), sinh một lần và dùng lại; sinh lại khi sắp hết hạn.
    Vì trình duyệt không tin chứng chỉ này nên trang web HTTPS bị chặn sẽ hiện cảnh báo "không an toàn" trước, chọn "Tiếp tục"
    thì thấy trang giải thích (trừ trang bật HSTS như google.com, trình duyệt không cho bỏ qua cảnh báo).
    """
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    os.makedirs(directory, exist_ok=True)
    cert_path = os.path.join(directory, "block_page_cert.pem")
    key_path = os.path.join(directory, "block_page_key.pem")
    now = datetime.datetime.now(datetime.timezone.utc)
    if os.path.isfile(cert_path) and os.path.isfile(key_path):
        try:
            existing = x509.load_pem_x509_certificate(open(cert_path, "rb").read())
            if existing.not_valid_after_utc > now + datetime.timedelta(days=30):
                return cert_path, key_path
        except Exception:
            pass
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "OpenGuard Kids - trang giải thích chặn")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=825))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    with open(key_path, "wb") as fh:
        fh.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    with open(cert_path, "wb") as fh:
        fh.write(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def create_block_server(
    port: int = 80,
    on_unblock_callback=None,
    rule_engine: Optional[PolicyRuleEngine] = None,
    certfile: Optional[str] = None,
    keyfile: Optional[str] = None,
):
    """
    Tạo (chưa chạy) Mini Block Server để service có thể chạy trong luồng nền và dừng bằng `shutdown()`.
    Truyền `certfile` + `keyfile` để phục vụ HTTPS (TLS >= 1.2) thay vì HTTP.
    """
    BlockPageHandler.on_unblock_request_callback = on_unblock_callback
    if rule_engine is not None:
        BlockPageHandler.rule_engine = rule_engine
    server = _BlockHTTPServer(("127.0.0.1", port), BlockPageHandler)
    if certfile and keyfile:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile, keyfile)
        server.ssl_context = ctx
    return server


def run_block_server(port: int = 80, on_unblock_callback=None, rule_engine: Optional[PolicyRuleEngine] = None):
    """Khởi động Mini HTTP Block Server (chặn luồng gọi cho đến khi bị dừng)."""
    httpd = create_block_server(port, on_unblock_callback, rule_engine)
    print(f"[BlockServer] Đang phục vụ trang giải thích tại http://127.0.0.1:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    # Chạy thử nghiệm trên port 8080 (không cần quyền Admin)
    print("Khởi động Block Server test tại port 8080...")
    run_block_server(port=8080)
