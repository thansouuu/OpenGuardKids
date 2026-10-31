"""
Module: dns_server.py
Mục đích: Lắng nghe và điều hướng các gói tin DNS (UDP + TCP Port 53)
Kỹ thuật mạng & Tuân thủ quy tắc:
- Phân tích gói tin DNS wire format (dnslib)
- Đánh chặn Blacklist -> trả về A record 127.0.0.1 (và chặn rò rỉ IPv6 AAAA)
- Xử lý Canary DoH (trả về NXDOMAIN cho use-application-dns.net để trình duyệt tắt DoH)
- Ép SafeSearch VIP cho Google / YouTube / Bing / DuckDuckGo
- Chuyển tiếp (Forward) các truy vấn hợp lệ lên Upstream DNS (1.1.1.1 / 8.8.8.8)
- Ghi nhận sự kiện ẩn danh theo nguyên tắc NT2 & F3 (chỉ lưu tên miền cấp hai, không lưu URL đầy đủ)
"""

import logging
import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, Optional, Any
from dnslib import DNSRecord, DNSHeader, RR, A, QTYPE, PTR, RCODE
try:
    from .rules import PolicyRuleEngine, extract_registered_domain, DOH_CANARY_DOMAINS
except ImportError:
    from rules import PolicyRuleEngine, extract_registered_domain, DOH_CANARY_DOMAINS

logger = logging.getLogger("ogk.agent.dns")


class DNSProxyServer:
    """
    DNS proxy cục bộ nghe UDP **và TCP** (Windows tự thử lại bằng TCP khi phản hồi bị cắt - cờ TC).
    Xử lý bằng nhóm luồng có giới hạn (`max_workers`) và hàng chờ có trần (`max_pending`):
    khi quá tải, gói UDP vượt trần bị bỏ (client sẽ tự gửi lại) thay vì sinh thêm luồng vô hạn.
    """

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
        max_workers: int = 32,
        max_pending: int = 512,
        enable_tcp: bool = True,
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
        self.max_workers = max_workers
        self.enable_tcp = enable_tcp

        self.rule_engine = PolicyRuleEngine()
        self.sock: Optional[socket.socket] = None
        self.tcp_sock: Optional[socket.socket] = None
        self.is_running = False
        self.dropped_packets = 0
        self._thread: Optional[threading.Thread] = None
        self._tcp_thread: Optional[threading.Thread] = None
        self._pool: Optional[ThreadPoolExecutor] = None
        self._pending = threading.BoundedSemaphore(max_pending)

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

    # ------------------------------------------------------------------
    # Chuyển tiếp upstream
    # ------------------------------------------------------------------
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

    def _forward_upstream_tcp(self, data: bytes) -> Optional[bytes]:
        """Chuyển tiếp qua TCP (dùng khi client hỏi bằng TCP, thường vì phản hồi UDP bị cắt)."""
        try:
            with socket.create_connection((self.upstream_dns, self.upstream_port), timeout=3.0) as s:
                s.sendall(struct.pack("!H", len(data)) + data)
                header = self._recv_exact(s, 2)
                if not header:
                    return None
                (length,) = struct.unpack("!H", header)
                return self._recv_exact(s, length)
        except Exception:
            return None

    @staticmethod
    def _recv_exact(sock: socket.socket, n: int) -> Optional[bytes]:
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf += chunk
        return buf

    def _safe_send(self, data: bytes, client_addr: tuple) -> None:
        """Gửi phản hồi UDP; bỏ qua lỗi khi socket đã đóng (agent đang dừng) thay vì in traceback từ luồng nền."""
        sock = self.sock
        if sock is None:
            return
        try:
            sock.sendto(data, client_addr)
        except OSError:
            pass

    # ------------------------------------------------------------------
    # Lõi xử lý: dùng chung cho UDP và TCP, trả về bytes phản hồi (hoặc None để bỏ qua)
    # ------------------------------------------------------------------
    def _process(self, data: bytes, via_tcp: bool = False) -> Optional[bytes]:
        try:
            request = DNSRecord.parse(data)
            qname = str(request.q.qname).rstrip(".")
        except Exception:
            # Gói tin không đúng định dạng chuẩn DNS (hoặc không có câu hỏi) -> bỏ qua
            return None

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
            return reply.pack()

        # Đánh giá tên miền qua Policy Engine
        action, target_ip, reason = self.rule_engine.evaluate_domain(qname)

        # Ghi nhận log sự kiện (NT2 & F3: Chuẩn hóa tên miền cấp hai)
        try:
            if self.on_dns_event:
                self.on_dns_event(qname, action, reason)
            if self.on_telemetry_event:
                self.on_telemetry_event(self.build_f3_event(qname, action))
        except Exception:
            logger.exception("Callback sự kiện DNS thất bại")

        # TRƯỜNG HỢP 1: BỊ CHẶN (BLOCKED)
        if action == "BLOCKED":
            reply = request.reply()
            # Nếu là Canary Domain của DoH (VD: use-application-dns.net), trả về NXDOMAIN (rcode=3)
            # để Firefox/trình duyệt tự động tắt DoH và dùng DNS hệ thống
            if qname.lower() in DOH_CANARY_DOMAINS:
                reply.header.rcode = RCODE.NXDOMAIN
                return reply.pack()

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
            return reply.pack()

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
            return reply.pack()

        # TRƯỜNG HỢP 3: WHITELIST HOẶC ALLOW (CHUYỂN TIẾP CHO UPSTREAM)
        upstream_resp = self._forward_upstream_tcp(data) if via_tcp else self._forward_upstream(data)
        if upstream_resp:
            return upstream_resp
        # Trả về lỗi Server Failure nếu không kết nối được upstream (ví dụ mất mạng)
        reply = request.reply()
        reply.header.rcode = RCODE.SERVFAIL
        return reply.pack()

    def _handle_packet(self, data: bytes, client_addr: tuple):
        """Xử lý một gói UDP: tính phản hồi rồi gửi lại."""
        try:
            resp = self._process(data, via_tcp=False)
            if resp is not None:
                self._safe_send(resp, client_addr)
        except Exception:
            logger.exception("Xử lý gói DNS UDP thất bại")

    def _run_udp(self, data: bytes, client_addr: tuple) -> None:
        try:
            self._handle_packet(data, client_addr)
        finally:
            self._pending.release()

    # ------------------------------------------------------------------
    # Vòng nhận
    # ------------------------------------------------------------------
    def _serve_loop(self):
        """Vòng nhận gói tin UDP; đẩy vào nhóm luồng có giới hạn."""
        while self.is_running:
            try:
                data, addr = self.sock.recvfrom(4096)
            except socket.timeout:
                continue
            except Exception:
                if not self.is_running:
                    break
                continue
            if not self._pending.acquire(blocking=False):
                self.dropped_packets += 1  # quá tải: bỏ gói, client sẽ tự gửi lại
                continue
            try:
                self._pool.submit(self._run_udp, data, addr)
            except RuntimeError:  # pool đã đóng khi đang dừng
                self._pending.release()
                break

    def _tcp_accept_loop(self):
        while self.is_running:
            try:
                conn, _ = self.tcp_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self.is_running:
                    break
                continue
            try:
                self._pool.submit(self._handle_tcp_connection, conn)
            except RuntimeError:
                conn.close()
                break

    def _handle_tcp_connection(self, conn: socket.socket) -> None:
        """DNS qua TCP: mỗi thông điệp có tiền tố 2 byte độ dài; cho phép vài truy vấn trên một kết nối."""
        try:
            conn.settimeout(5.0)
            for _ in range(16):
                header = self._recv_exact(conn, 2)
                if not header:
                    break
                (length,) = struct.unpack("!H", header)
                if length == 0 or length > 4096:
                    break
                data = self._recv_exact(conn, length)
                if not data:
                    break
                resp = self._process(data, via_tcp=True)
                if resp is None:
                    break
                conn.sendall(struct.pack("!H", len(resp)) + resp)
        except Exception:
            pass  # kết nối bị ngắt / hết thời gian: bỏ qua
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def start(self):
        """Khởi động DNS Proxy Server (UDP + TCP)."""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1.0)
        try:
            self.sock.bind((self.listen_host, self.listen_port))
        except OSError as e:
            self.sock.close()
            self.sock = None
            raise RuntimeError(
                f"Không thể bind cổng UDP {self.listen_host}:{self.listen_port}. "
                f"Lưu ý: Cổng 53 cần quyền Administrator (hoặc đã bị chiếm dụng). Lỗi: {e}"
            )
        # Cổng 0 = hệ điều hành chọn: ghi lại cổng thật để TCP dùng cùng số cổng
        self.listen_port = self.sock.getsockname()[1]

        self._pool = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="ogk-dns")
        self.is_running = True

        if self.enable_tcp:
            try:
                self.tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.tcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self.tcp_sock.settimeout(1.0)
                self.tcp_sock.bind((self.listen_host, self.listen_port))
                self.tcp_sock.listen(64)
                self._tcp_thread = threading.Thread(target=self._tcp_accept_loop, name="ogk-dns-tcp", daemon=True)
                self._tcp_thread.start()
            except OSError as e:
                logger.warning("Không mở được DNS qua TCP %s:%s (%s); chỉ phục vụ UDP.", self.listen_host, self.listen_port, e)
                if self.tcp_sock:
                    self.tcp_sock.close()
                self.tcp_sock = None

        self._thread = threading.Thread(target=self._serve_loop, name="ogk-dns-udp", daemon=True)
        self._thread.start()
        print(f"[DNSProxy] Đã kích hoạt lắng nghe tại UDP{'+TCP' if self.tcp_sock else ''} {self.listen_host}:{self.listen_port}")
        print(f"[DNSProxy] Upstream DNS: {self.upstream_dns}:{self.upstream_port}")

    def stop(self):
        """Dừng DNS Proxy Server."""
        self.is_running = False
        for s in (self.sock, self.tcp_sock):
            if s:
                try:
                    s.close()
                except OSError:
                    pass
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._tcp_thread:
            self._tcp_thread.join(timeout=2.0)
        if self._pool:
            self._pool.shutdown(wait=False, cancel_futures=True)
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
    print(f"  nslookup -port={PORT} betting-sim-01.example.com 127.0.0.1")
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
