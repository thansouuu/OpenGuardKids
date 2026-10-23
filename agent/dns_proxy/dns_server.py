"""
Module: dns_server.py
Mục đích: Lắng nghe và điều hướng các gói tin DNS (UDP Port 53)
Kỹ thuật mạng & Tuân thủ quy tắc:
- Phân tích gói tin DNS wire format (dnslib)
- Đánh chặn Blacklist -> trả về A record 127.0.0.1 (và chặn rò rỉ IPv6 AAAA)
- Xử lý Canary DoH (trả về NXDOMAIN cho use-application-dns.net để trình duyệt tắt DoH)
- Ép SafeSearch VIP cho Google / YouTube / Bing / DuckDuckGo
- Chuyển tiếp (Forward) các truy vấn hợp lệ lên Upstream DNS (1.1.1.1 / 8.8.8.8)
- Ghi nhận sự kiện ẩn danh theo nguyên tắc NT2 & F3 (chỉ lưu tên miền cấp hai, không lưu URL đầy đủ)
"""

import socket
import threading
import time
from typing import Callable, Dict, Optional, Any
from dnslib import DNSRecord, DNSHeader, RR, A, QTYPE, PTR, RCODE
try:
    from .rules import PolicyRuleEngine, extract_registered_domain, DOH_CANARY_DOMAINS
except ImportError:
    from rules import PolicyRuleEngine, extract_registered_domain, DOH_CANARY_DOMAINS


class DNSProxyServer:
    def __init__(
        self,
        listen_host: str = "127.0.0.1",
        listen_port: int = 53,
        upstream_dns: str = "1.1.1.1",
        upstream_port: int = 53,
        redirect_ip: str = "127.0.0.1",
        device_id: str = "dev_local",
        child_id: str = "child_local",
        on_dns_event: Optional[Callable[[str, str, str], None]] = None,
        on_telemetry_event: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.upstream_dns = upstream_dns
        self.upstream_port = upstream_port
        self.redirect_ip = redirect_ip
        self.device_id = device_id
        self.child_id = child_id
        self.on_dns_event = on_dns_event
        self.on_telemetry_event = on_telemetry_event

        self.rule_engine = PolicyRuleEngine()
        self.sock: Optional[socket.socket] = None
        self.is_running = False
        self._thread: Optional[threading.Thread] = None

    def build_f3_event(self, qname: str, action: str) -> Dict[str, Any]:
        """
        Tạo bản ghi sự kiện chuẩn F3 & NT2:
        - Chỉ gồm 7 trường: ts, device_id, child_id, type, subject, duration_sec, policy_id
        - type thuộc {'domain_query', 'blocked_domain'}
        - subject bắt buộc là tên miền cấp hai (Second-level domain), không lưu đường dẫn hay subdomain nhạy cảm.
        """
        event_type = "blocked_domain" if action == "BLOCKED" else "domain_query"
        return {
            "ts": int(time.time()),
            "device_id": self.device_id,
            "child_id": self.child_id,
            "type": event_type,
            "subject": extract_registered_domain(qname),
            "duration_sec": 0,
            "policy_id": self.rule_engine.policy_id,
        }

    def _forward_upstream(self, data: bytes) -> Optional[bytes]:
        """Chuyển tiếp gói tin DNS truy vấn lên Upstream DNS (1.1.1.1) qua UDP."""
        upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        upstream_sock.settimeout(2.0)
        try:
            upstream_sock.sendto(data, (self.upstream_dns, self.upstream_port))
            resp_data, _ = upstream_sock.recvfrom(4096)
            return resp_data
        except (socket.timeout, Exception):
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

        # Ghi nhận log sự kiện (NT2 & F3: Chuẩn hóa tên miền cấp hai)
        if self.on_dns_event:
            self.on_dns_event(qname, action, reason)
        if self.on_telemetry_event:
            self.on_telemetry_event(self.build_f3_event(qname, action))

        # TRƯỜNG HỢP 1: BỊ CHẶN (BLOCKED)
        if action == "BLOCKED":
            reply = request.reply()
            # Nếu là Canary Domain của DoH (VD: use-application-dns.net), trả về NXDOMAIN (rcode=3)
            # để Firefox/trình duyệt tự động tắt DoH và dùng DNS hệ thống
            if qname.lower() in DOH_CANARY_DOMAINS:
                reply.header.rcode = RCODE.NXDOMAIN
                self.sock.sendto(reply.pack(), client_addr)
                return

            # Chỉ trả về bản ghi A (IPv4) trỏ về Block Server (127.0.0.1).
            # Với truy vấn AAAA (IPv6) hoặc HTTPS/SVCB, trả về gói rỗng (NODATA) để chống rò rỉ qua IPv6.
            if request.q.qtype == QTYPE.A:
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
            # Chỉ trả về IPv4 VIP cho truy vấn A; chặn AAAA để trình duyệt bắt buộc đi qua IPv4 SafeSearch VIP
            if request.q.qtype == QTYPE.A:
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
            reply.header.rcode = RCODE.SERVFAIL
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
            except Exception:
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

    # Cấu hình UTF-8 cho Windows Console tránh lỗi font tiếng Việt
    if sys.platform == "win32":
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
        except Exception:
            pass

    def on_live_packet(domain, action, reason):
        sld = extract_registered_domain(domain)
        print(f"\n📥 [SOCKET BẮT ĐƯỢC GÓI TIN DNS]")
        print(f"   ├── Tên miền hỏi:          \033[93m{domain}\033[0m")
        print(f"   ├── Tên miền lưu (NT2/F3): \033[95m{sld}\033[0m")
        if action == "BLOCKED":
            print(f"   ├── Hành vi:               \033[91m{action} (Chặn -> 127.0.0.1)\033[0m")
        elif action == "SAFESEARCH":
            print(f"   ├── Hành vi:               \033[96m{action} (Ép IP VIP SafeSearch)\033[0m")
        else:
            print(f"   ├── Hành vi:               \033[92m{action} (Chuyển tiếp 1.1.1.1)\033[0m")
        print(f"   └── Chi tiết (NT4):        {reason}")

    PORT = 10053
    print("=" * 65)
    print("🚀 ĐANG KHỞI CHẠY DNS PROXY Ở CHẾ ĐỘ SOI GÓI TIN TRỰC TIẾP")
    print(f"📍 Socket đang mở và lắng nghe tại: UDP 127.0.0.1:{PORT}")
    print("=" * 65)
    print("Mở một cửa sổ Terminal khác và gõ lệnh sau để thử nghiệm (an toàn):")
    print(f"  nslookup -port={PORT} adult-sim-01.example.com 127.0.0.1")
    print(f"  nslookup -port={PORT} bet88.com 127.0.0.1")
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
