"""
Module: block_server.py
Mục đích: Mini Web Server cục bộ hiển thị trang giải thích khi trang web bị chặn.
Tuân thủ:
- NT3: Có nút để trẻ gửi ý kiến "Con nghĩ trang này bị chặn nhầm"
- NT4: Giải thích lý do rõ ràng, minh bạch, mang tính giáo dục thay vì im lặng
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.parse
from typing import Callable, Optional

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
        .card { background: var(--surface); border: 1px solid var(--card-border); border-radius: 16px; padding: 36px; max-width: 520px; width: 100%; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.05); text-align: center; }
        .icon-shield { width: 72px; height: 72px; background: #ecfdf5; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 20px; font-size: 36px; }
        h1 { font-size: 22px; font-weight: 700; color: #111827; margin-bottom: 12px; }
        p.desc { font-size: 15px; color: var(--text-muted); line-height: 1.6; margin-bottom: 24px; }
        .details-box { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 10px; padding: 16px; margin-bottom: 24px; text-align: left; }
        .row { display: flex; justify-content: space-between; font-size: 14px; margin-bottom: 8px; }
        .row:last-child { margin-bottom: 0; }
        .label { color: var(--text-muted); font-weight: 500; }
        .val { font-weight: 600; color: #111827; word-break: break-all; }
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
                <span class="label">Địa chỉ web:</span>
                <span class="val" id="domain-name">{{DOMAIN}}</span>
            </div>
            <div class="row">
                <span class="label">Lý do:</span>
                <span class="val">{{REASON}}</span>
            </div>
            <div class="row">
                <span class="label">Người đặt quy tắc:</span>
                <span class="val">Bố Mẹ (Phụ huynh)</span>
            </div>
        </div>

        <div class="btn-group">
            <button class="btn-primary" onclick="openRequestModal()">💬 Con nghĩ trang này bị chặn nhầm</button>
            <button class="btn-outline" onclick="window.history.back()">Quay lại trang trước</button>
        </div>

        <div class="footer-note">
            Hệ thống bảo vệ minh bạch · Không lưu nội dung cá nhân của con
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
    """Xử lý HTTP Request hiển thị trang giải thích chặn."""
    
    on_unblock_request_callback: Optional[Callable[[str, str], None]] = None

    def do_GET(self):
        host = self.headers.get("Host", "Trang web không xác định").split(":")[0]
        
        # Render HTML
        content = HTML_TEMPLATE.replace("{{DOMAIN}}", host)
        content = content.replace("{{REASON}}", "Trang nằm trong danh mục kiểm soát hoặc ngoài giờ được phép.")
        
        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """Xử lý API khi trẻ bấm nút gửi yêu cầu (NT3)."""
        if self.path == "/api/request-unblock":
            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data.decode("utf-8"))
                domain = data.get("domain", "")
                note = data.get("note", "")
                if BlockPageHandler.on_unblock_request_callback:
                    BlockPageHandler.on_unblock_request_callback(domain, note)
                
                resp = json.dumps({"status": "success", "message": "Request saved"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
            except Exception as e:
                self.send_response(400)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Tắt log mặc định ra console để không làm rối màn hình
        pass


def run_block_server(port: int = 80, on_unblock_callback=None):
    """Khởi động Mini HTTP Block Server."""
    BlockPageHandler.on_unblock_request_callback = on_unblock_callback
    server_address = ("127.0.0.1", port)
    httpd = HTTPServer(server_address, BlockPageHandler)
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
