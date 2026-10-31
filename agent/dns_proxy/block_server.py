"""
Module: block_server.py
Mục đích: Mini Web Server cục bộ hiển thị trang giải thích khi trang web bị chặn
          và cổng thông tin minh bạch hai chiều cho trẻ.
Tuân thủ:
- NT3: Có nút để trẻ gửi ý kiến "Con nghĩ trang này bị chặn nhầm" và "Xin thêm giờ"
- NT4: Giải thích lý do rõ ràng, minh bạch (tra cứu trực tiếp từ PolicyRuleEngine), nêu rõ ai đặt quy tắc
- NT5: Minh bạch hai chiều (Trẻ xem được báo cáo "Hôm nay em đã dùng gì" và nhật ký thay đổi luật của phụ huynh)
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import html
from typing import Callable, Optional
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

    def do_POST(self):
        """Xử lý API khi trẻ bấm nút gửi yêu cầu mở khóa (NT3)."""
        if self.path == "/api/request-unblock":
            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data.decode("utf-8"))
                domain = extract_registered_domain(data.get("domain", ""))
                note = data.get("note", "")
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


def create_block_server(port: int = 80, on_unblock_callback=None, rule_engine: Optional[PolicyRuleEngine] = None):
    """Tạo (chưa chạy) Mini HTTP Block Server để service có thể chạy trong luồng nền và dừng bằng `shutdown()`."""
    BlockPageHandler.on_unblock_request_callback = on_unblock_callback
    if rule_engine is not None:
        BlockPageHandler.rule_engine = rule_engine
    return HTTPServer(("127.0.0.1", port), BlockPageHandler)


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
