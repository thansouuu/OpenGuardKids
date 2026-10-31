"""
Module: query_dns.py
Mục đích: Công cụ tương tác cho phép bạn gõ bất kỳ tên miền nào và tận mắt thấy
socket UDP cục bộ gửi - nhận - bắt gói tin DNS như thế nào.
Tuân thủ quy định kiểm thử: Chỉ sử dụng các tên miền mô phỏng an toàn, trung tính.
"""

import sys
import io
import time
import socket
from dnslib import DNSRecord, QTYPE
from dns_server import DNSProxyServer

# Cấu hình UTF-8 cho Windows Console
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

PORT = 10053


def query_domain(domain: str):
    """Mô phỏng trình duyệt: Tạo gói tin DNS gửi qua UDP socket."""
    # 1. Tạo gói tin truy vấn chuẩn DNS RFC 1035
    q = DNSRecord.question(domain)
    raw_bytes = q.pack()

    print(f"\n[CLIENT] Đang chuẩn bị gửi câu hỏi cho tên miền: {domain}")
    print(f"  └── Đóng gói UDP packet ({len(raw_bytes)} bytes): {raw_bytes[:20]}...")

    # 2. Mở Socket UDP và gửi tới 127.0.0.1:10053
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)
    try:
        start_time = time.time()
        sock.sendto(raw_bytes, ("127.0.0.1", PORT))

        # 3. Chờ nhận phản hồi
        resp_data, _ = sock.recvfrom(4096)
        elapsed = (time.time() - start_time) * 1000

        # 4. Giải mã gói tin nhận được
        response = DNSRecord.parse(resp_data)
        ips = [str(rr.rdata) for rr in response.rr if rr.rtype == QTYPE.A]

        print(f"[CLIENT] Nhận được phản hồi sau {elapsed:.2f} ms:")
        print(f"  └── Danh sách IP nhận được: {ips}")
        if "127.0.0.1" in ips:
            print("  └── 👉 KẾT LUẬN: Trang này ĐÃ BỊ CHẶN (Điều hướng về Block Page)!")
        elif any(ip in ["216.239.38.120", "216.239.38.119", "204.79.197.220", "52.142.124.215"] for ip in ips):
            print("  └── 👉 KẾT LUẬN: ĐÃ ÉP SAFESEARCH THÀNH CÔNG (Nội dung sạch)!")
        else:
            print("  └── 👉 KẾT LUẬN: ĐƯỢC PHÉP TRUY CẬP (IP thật từ Internet)!")
    except socket.timeout:
        print("[CLIENT] Lỗi: Hết thời gian chờ (Timeout) không nhận được phản hồi!")
    finally:
        sock.close()


def main():
    # Khởi động DNS Proxy Server ngầm
    def on_event(domain, action, reason):
        print(f"\n  ⚡ [SERVER ĐÃ BẮT ĐƯỢC GÓI TIN]")
        print(f"     ├── Tên miền: {domain}")
        print(f"     ├── Hành vi:  {action}")
        print(f"     └── Lý do:    {reason}")

    server = DNSProxyServer(
        listen_host="127.0.0.1",
        listen_port=PORT,
        on_dns_event=on_event
    )
    server.start()
    time.sleep(0.5)

    print("=" * 65)
    print("DEMO TRỰC QUAN: SOI GÓI TIN DNS QUA SOCKET DƯỚI LOCAL")
    print("=" * 65)

    try:
        if len(sys.argv) > 1:
            # Nếu truyền domain qua dòng lệnh: python query_dns.py adult-sim-01.example.com
            for dom in sys.argv[1:]:
                query_domain(dom)
        else:
            # Chạy thử các tên miền mẫu an toàn để xem quy trình
            sample_domains = ["adult-sim-01.example.com", "betting-sim-01.example.com", "google.com", "youtube.com", "chinhphu.vn"]
            for dom in sample_domains:
                query_domain(dom)
                time.sleep(0.5)
    finally:
        server.stop()


if __name__ == "__main__":
    main()
