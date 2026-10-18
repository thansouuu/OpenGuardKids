"""
Module: test_dns.py
Mục đích: Kiểm thử tự động (Unit Test / Integration Test) toàn bộ tính năng của DNS Proxy.
Kiểm tra:
1. Tên miền cấm (Blacklist) -> Trả về 127.0.0.1
2. Google / YouTube -> Ép SafeSearch VIP IP tương ứng
3. Tên miền Whitelist (111.vn) -> Phân giải IP thật qua 1.1.1.1
4. Tên miền thông thường (github.com) -> Phân giải bình thường qua 1.1.1.1
"""

import sys
import io
import time
import socket

# Cấu hình UTF-8 cho Windows Console tránh lỗi UnicodeEncodeError
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

from dnslib import DNSRecord, QTYPE
from dns_server import DNSProxyServer

TEST_PORT = 10053  # Dùng cổng 10053 để test tránh mDNS 5353 bị Windows chiếm dụng


def send_dns_query(domain: str, port: int = TEST_PORT) -> list:
    """Gửi một gói tin DNS Query tới DNS Proxy và lấy danh sách IP trả về."""
    q = DNSRecord.question(domain)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)
    try:
        sock.sendto(q.pack(), ("127.0.0.1", port))
        resp_data, _ = sock.recvfrom(4096)
        response = DNSRecord.parse(resp_data)
        ips = [str(rr.rdata) for rr in response.rr if rr.rtype == QTYPE.A]
        return ips
    finally:
        sock.close()


def run_tests():
    events_logged = []

    def on_event(domain, action, reason):
        events_logged.append((domain, action, reason))
        print(f"  [EVENT GHI NHẬN] {domain} -> {action} ({reason})")

    server = DNSProxyServer(
        listen_host="127.0.0.1", 
        listen_port=TEST_PORT,
        upstream_dns="1.1.1.1",
        on_dns_event=on_event
    )

    print("=" * 60)
    print("BẮT ĐẦU KIỂM THỬ MODULE DNS PROXY")
    print("=" * 60)
    
    server.start()
    time.sleep(0.5)

    try:
        # TEST 1: Domain cấm (Blacklist)
        print("\n[TEST 1] Kiểm tra tên miền cấm (pornhub.com)...")
        ips = send_dns_query("pornhub.com")
        print(f"  -> Kết quả IP: {ips}")
        assert "127.0.0.1" in ips, "Lỗi: Không trả về 127.0.0.1 cho tên miền cấm!"
        print("  -> PASSED: Đã chặn thành công và trỏ về 127.0.0.1")

        # TEST 2: Google SafeSearch
        print("\n[TEST 2] Kiểm tra Google SafeSearch (google.com)...")
        ips = send_dns_query("google.com")
        print(f"  -> Kết quả IP: {ips}")
        assert "216.239.38.120" in ips, "Lỗi: Chưa ép Google SafeSearch VIP!"
        print("  -> PASSED: Đã ép thành công Google SafeSearch VIP (216.239.38.120)")

        # TEST 3: YouTube Restricted Mode
        print("\n[TEST 3] Kiểm tra YouTube Restricted (youtube.com)...")
        ips = send_dns_query("youtube.com")
        print(f"  -> Kết quả IP: {ips}")
        assert "216.239.38.119" in ips, "Lỗi: Chưa ép YouTube Restricted VIP!"
        print("  -> PASSED: Đã ép thành công YouTube Restricted VIP (216.239.38.119)")

        # TEST 4: Danh mục miễn chặn vĩnh viễn (NT6: 111.vn)
        print("\n[TEST 4] Kiểm tra Whitelist bất khả xâm phạm (chinhphu.vn)...")
        ips = send_dns_query("chinhphu.vn")
        print(f"  -> Kết quả IP: {ips}")
        assert len(ips) > 0 and "127.0.0.1" not in ips, "Lỗi: Whitelist bị chặn nhầm!"
        print("  -> PASSED: Trang Whitelist được phân giải IP thật qua Upstream.")

        # TEST 5: Tên miền thông thường (github.com)
        print("\n[TEST 5] Kiểm tra tên miền thông thường (github.com)...")
        ips = send_dns_query("github.com")
        print(f"  -> Kết quả IP: {ips}")
        assert len(ips) > 0 and "127.0.0.1" not in ips, "Lỗi: Domain thông thường không phân giải được!"
        print("  -> PASSED: Phân giải bình thường qua 1.1.1.1.")

        print("\n" + "=" * 60)
        print("TẤT CẢ 5/5 TEST CASES ĐÃ VƯỢT QUA XUẤT SẮC!")
        print("=" * 60)

    finally:
        server.stop()


if __name__ == "__main__":
    run_tests()
