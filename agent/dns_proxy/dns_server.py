"""
Module: dns_server.py
Mục đích: Lắng nghe và điều hướng các gói tin DNS (UDP Port 53)
Kỹ thuật mạng:
- Phân tích gói tin DNS wire format (dnslib)
- Đánh chặn Blacklist -> trả về A record 127.0.0.1
- Ép SafeSearch VIP cho Google / YouTube
- Chuyển tiếp (Forward) các truy vấn hợp lệ lên Upstream DNS (1.1.1.1 / 8.8.8.8)
- Ghi nhận sự kiện ẩn danh theo nguyên tắc NT2
"""

import socket
import threading
import time
from typing import Callable, Optional
from dnslib import DNSRecord, DNSHeader, RR, A, QTYPE, PTR
from rules import PolicyRuleEngine


class DNSProxyServer:
    def __init__(
        self, 
        listen_host: str = "127.0.0.1", 
        listen_port: int = 53, 
        upstream_dns: str = "1.1.1.1", 
        upstream_port: int = 53,
        redirect_ip: str = "127.0.0.1",
        on_dns_event: Optional[Callable[[str, str, str], None]] = None
    ):
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.upstream_dns = upstream_dns
        self.upstream_port = upstream_port
        self.redirect_ip = redirect_ip
        self.on_dns_event = on_dns_event
        
        self.rule_engine = PolicyRuleEngine()
        self.sock: Optional[socket.socket] = None
        self.is_running = False
        self._thread: Optional[threading.Thread] = None

    def _forward_upstream(self, data: bytes) -> Optional[bytes]:
        """Chuyển tiếp gói tin DNS truy vấn lên Upstream DNS (1.1.1.1) qua UDP."""
        upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        upstream_sock.settimeout(2.0)
        try:
            upstream_sock.sendto(data, (self.upstream_dns, self.upstream_port))
            resp_data, _ = upstream_sock.recvfrom(4096)
            return resp_data
        except (socket.timeout, Exception) as e:
            # Gặp sự cố kết nối tới upstream (rớt mạng ngoài)
            return None
        finally:
            upstream_sock.close()

    def _handle_packet(self, data: bytes, client_addr: tuple):
        """Xử lý từng gói tin DNS nhận được từ máy tính."""
        try:
            request = DNSRecord.parse(data)
        except Exception:
            # Gói tin không đúng định dạng chuẩn DNS -> bỏ qua
            return

        qname = str(request.q.qname).rstrip(".")
        qtype = QTYPE[request.q.qtype]

        # Xử lý nhanh truy vấn ngược PTR (cho nslookup trên Windows)
        if request.q.qtype == QTYPE.PTR:
            reply = request.reply()
            reply.add_answer(
                RR(
                    rname=request.q.qname,
                    rtype=QTYPE.PTR,
                    rclass=1,
                    ttl=300,
                    rdata=PTR("openguard.local.")
                )
            )
            self.sock.sendto(reply.pack(), client_addr)
            return

        # Đánh giá tên miền qua Policy Engine
        action, target_ip, reason = self.rule_engine.evaluate_domain(qname)

        # Ghi nhận log sự kiện (NT2: Chỉ lưu tên miền, thời gian, hành vi)
        if self.on_dns_event:
            self.on_dns_event(qname, action, reason)

        # TRƯỜNG HỢP 1: BỊ CHẶN (BLOCKED)
        if action == "BLOCKED":
            reply = request.reply()
            # Trả về bản ghi A trỏ về IP của máy cục bộ (Block Page)
            reply.add_answer(
                RR(
                    rname=request.q.qname,
                    rtype=QTYPE.A,
                    rclass=1,
                    ttl=60,
                    rdata=A(self.redirect_ip)
                )
            )
            self.sock.sendto(reply.pack(), client_addr)
            return

        # TRƯỜNG HỢP 2: SAFESEARCH / YOUTUBE RESTRICTED (ÉP VIP IP)
        if action == "SAFESEARCH" and target_ip:
            reply = request.reply()
            reply.add_answer(
                RR(
                    rname=request.q.qname,
                    rtype=QTYPE.A,
                    rclass=1,
                    ttl=300,
                    rdata=A(target_ip)
                )
            )
            self.sock.sendto(reply.pack(), client_addr)
            return

        # TRƯỜNG HỢP 3: WHITELIST HOẶC ALLOW (CHUYỂN TIẾP CHO UPSTREAM)
        upstream_resp = self._forward_upstream(data)
        if upstream_resp:
            self.sock.sendto(upstream_resp, client_addr)
        else:
            # Trả về lỗi Server Failure nếu không kết nối được upstream (ví dụ mất mạng)
            reply = request.reply()
            reply.header.rcode = 2  # SERVFAIL
            self.sock.sendto(reply.pack(), client_addr)

    def _serve_loop(self):
        """Vòng lặp nhận gói tin UDP."""
        while self.is_running:
            try:
                data, addr = self.sock.recvfrom(4096)
                # Xử lý nhanh trên luồng riêng để tránh nghẽn hàng đợi DNS
                threading.Thread(target=self._handle_packet, args=(data, addr), daemon=True).start()
            except socket.timeout:
                continue
            except Exception as e:
                if not self.is_running:
                    break

    def start(self):
        """Khởi động DNS Proxy Server."""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1.0)
        try:
            self.sock.bind((self.listen_host, self.listen_port))
        except OSError as e:
            raise RuntimeError(
                f"Không thể bind cổng UDP {self.listen_host}:{self.listen_port}. "
                f"Lưu ý: Cổng 53 cần quyền Administrator (hoặc đã bị chiếm dụng). Lỗi: {e}"
            )

        self.is_running = True
        self._thread = threading.Thread(target=self._serve_loop, daemon=True)
        self._thread.start()
        print(f"[DNSProxy] Đã kích hoạt lắng nghe tại UDP {self.listen_host}:{self.listen_port}")
        print(f"[DNSProxy] Upstream DNS: {self.upstream_dns}:{self.upstream_port}")

    def stop(self):
        """Dừng DNS Proxy Server."""
        self.is_running = False
        if self.sock:
            self.sock.close()
        if self._thread:
            self._thread.join(timeout=2.0)
        print("[DNSProxy] Đã dừng DNS Proxy.")


if __name__ == "__main__":
    import sys
    import io
    import time

    # Cấu hình UTF-8 cho Windows Console tránh lỗi font tiếng Việt
    if sys.platform == "win32":
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
        except Exception:
            pass

    def on_live_packet(domain, action, reason):
        print(f"\n📥 [SOCKET BẮT ĐƯỢC GÓI TIN DNS]")
        print(f"   ├── Tên miền hỏi: \033[93m{domain}\033[0m")
        if action == "BLOCKED":
            print(f"   ├── Hành vi:      \033[91m{action} (Chặn -> 127.0.0.1)\033[0m")
        elif action == "SAFESEARCH":
            print(f"   ├── Hành vi:      \033[96m{action} (Ép IP VIP SafeSearch)\033[0m")
        else:
            print(f"   ├── Hành vi:      \033[92m{action} (Chuyển tiếp 1.1.1.1)\033[0m")
        print(f"   └── Chi tiết:     {reason}")

    PORT = 10053
    print("=" * 65)
    print("🚀 ĐANG KHỞI CHẠY DNS PROXY Ở CHẾ ĐỘ SOI GÓI TIN TRỰC TIẾP")
    print(f"📍 Socket đang mở và lắng nghe tại: UDP 127.0.0.1:{PORT}")
    print("=" * 65)
    print("Mở một cửa sổ Terminal khác và gõ lệnh sau để thử nghiệm:")
    print(f"  nslookup -port={PORT} pornhub.com 127.0.0.1")
    print(f"  nslookup -port={PORT} google.com 127.0.0.1")
    print(f"  nslookup -port={PORT} youtube.com 127.0.0.1")
    print(f"  nslookup -port={PORT} chinhphu.vn 127.0.0.1")
    print("-----------------------------------------------------------------")
    print("⏳ Đang trực tổng đài... Hãy gửi gói tin từ terminal khác!")
    print("   (Nhấn Ctrl + C để dừng server)")

    server = DNSProxyServer(
        listen_host="127.0.0.1",
        listen_port=PORT,
        on_dns_event=on_live_packet
    )
    server.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()

