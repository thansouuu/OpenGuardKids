"""
Module: test_dns.py
Mục đích: Kiểm thử tự động (Unit Test / Integration Test) toàn bộ tính năng của DNS Proxy
          theo đúng các tiêu chí nghiệm thu của đặc tả đồ án (F2, F3, F4, NT2, NT4, NT6).
"""

import sys
import io
import os as _os
_AGENT_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, _AGENT_DIR)
sys.path.insert(0, _os.path.join(_AGENT_DIR, "dns_proxy"))
import time
import socket

# Cấu hình UTF-8 cho Windows Console tránh lỗi UnicodeEncodeError
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

from dnslib import DNSRecord, QTYPE, RCODE
from dns_server import DNSProxyServer
from rules import PolicyRuleEngine, extract_registered_domain

TEST_PORT = 10053  # Dùng cổng 10053 để test tránh mDNS 5353 bị Windows chiếm dụng


def send_dns_query(domain: str, port: int = TEST_PORT, qtype: int = QTYPE.A) -> DNSRecord:
    """Gửi một gói tin DNS Query tới DNS Proxy và trả về bản ghi DNS phản hồi."""
    q = DNSRecord.question(domain, qtype=QTYPE[qtype])
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(3.0)
    try:
        sock.sendto(q.pack(), ("127.0.0.1", port))
        resp_data, _ = sock.recvfrom(4096)
        return DNSRecord.parse(resp_data)
    finally:
        sock.close()


def get_a_records(domain: str, port: int = TEST_PORT) -> list:
    response = send_dns_query(domain, port=port, qtype=QTYPE.A)
    return [str(rr.rdata) for rr in response.rr if rr.rtype == QTYPE.A]


def run_tests():
    events_logged = []
    f3_events = []

    def on_event(domain, action, reason):
        events_logged.append((domain, action, reason))
        print(f"  [EVENT GHI NHẬN] {domain} -> {action} ({reason})")

    def on_f3(evt):
        f3_events.append(evt)

    server = DNSProxyServer(
        listen_host="127.0.0.1",
        listen_port=TEST_PORT,
        upstream_dns="1.1.1.1",
        on_dns_event=on_event,
        on_telemetry_event=on_f3,
    )

    print("=" * 65)
    print("BẮT ĐẦU KIỂM THỬ MODULE DNS PROXY (TUÂN THỦ F2, F3, F4, NT2, NT6)")
    print("=" * 65)

    server.start()
    time.sleep(0.5)

    try:
        # TEST 1: Domain cấm mô phỏng trung tính (Blacklist - Tuân thủ quy định dữ liệu kiểm thử F2)
        print("\n[TEST 1] Kiểm tra tên miền cấm mô phỏng an toàn (adult-sim-01.example.com & sub.betting-sim-01.example.com)...")
        ips_sim = get_a_records("adult-sim-01.example.com")
        ips_sub = get_a_records("sub.betting-sim-01.example.com")
        print(f"  -> Kết quả IP: {ips_sim}, subdomain: {ips_sub}")
        assert "127.0.0.1" in ips_sim, "Lỗi: Không trả về 127.0.0.1 cho tên miền mô phỏng cấm!"
        assert "127.0.0.1" in ips_sub, "Lỗi: Không chặn tên miền con (subdomain)!"
        print("  -> PASSED: Đã chặn thành công tên miền gốc & tên miền con, trỏ về 127.0.0.1")

        # TEST 2: Google SafeSearch
        print("\n[TEST 2] Kiểm tra Google SafeSearch (google.com)...")
        ips = get_a_records("google.com")
        print(f"  -> Kết quả IP: {ips}")
        assert "216.239.38.120" in ips, "Lỗi: Chưa ép Google SafeSearch VIP!"
        print("  -> PASSED: Đã ép thành công Google SafeSearch VIP (216.239.38.120)")

        # TEST 3: YouTube Restricted Mode
        print("\n[TEST 3] Kiểm tra YouTube Restricted (youtube.com)...")
        ips = get_a_records("youtube.com")
        print(f"  -> Kết quả IP: {ips}")
        assert "216.239.38.119" in ips, "Lỗi: Chưa ép YouTube Restricted VIP!"
        print("  -> PASSED: Đã ép thành công YouTube Restricted VIP (216.239.38.119)")

        # TEST 4: Danh mục miễn chặn vĩnh viễn & 0 Dương tính giả trên 20 tên miền giáo dục (NT6 & F2)
        print("\n[TEST 4] Kiểm tra 0 dương tính giả trên 20 tên miền Giáo dục & Cứu hộ (NT6 & F2)...")
        edu_20 = [
            "111.vn", "chinhphu.vn", "hcmus.edu.vn", "fit.hcmus.edu.vn", "moet.gov.vn",
            "vnuhcm.edu.vn", "vnu.edu.vn", "hust.edu.vn", "hcmut.edu.vn", "uit.edu.vn",
            "k12online.vn", "shub.edu.vn", "olm.vn", "vietjack.com", "hocmai.vn",
            "khanacademy.org", "coursera.org", "scratch.mit.edu", "wikipedia.org", "geogebra.org"
        ]
        for dom in edu_20:
            action, _, _ = server.rule_engine.evaluate_domain(dom)
            assert action in ("WHITELIST", "ALLOW"), f"Dương tính giả trên miền giáo dục: {dom}"
        print(f"  -> PASSED: 0/20 dương tính giả trên tập tên miền giáo dục & bảo vệ trẻ em.")

        # TEST 5: Hạ tầng phân loại >= 200 mục & Chính sách mặc định 6-11 tuổi (F2)
        print("\n[TEST 5] Kiểm tra danh mục phân loại >= 200 mục & Preset trẻ 6-11 tuổi (F2)...")
        catalog = server.rule_engine.get_all_classified_domains()
        print(f"  -> Tổng số mục trong bảng phân loại: {len(catalog)} mục")
        assert len(catalog) >= 200, f"Lỗi: Số lượng phân loại ({len(catalog)}) chưa đạt 200 mục!"
        engine_6_11 = PolicyRuleEngine()
        engine_6_11.apply_age_group_preset("6-11")
        assert engine_6_11.evaluate_domain("tiktok.com")[0] == "BLOCKED"
        assert engine_6_11.evaluate_domain("roblox.com")[0] == "BLOCKED"
        assert engine_6_11.evaluate_domain("pbskids.org")[0] == "ALLOW"
        print("  -> PASSED: Đạt >= 200 mục phân loại và chính sách mặc định 6-11 tuổi hoạt động chuẩn!")

        # TEST 6: Phát hiện và xử lý DNS-over-HTTPS (DoH Endpoints & Canary NXDOMAIN - Phụ lục)
        print("\n[TEST 6] Kiểm tra chặn DoH Endpoint (dns.google) & Canary (use-application-dns.net)...")
        doh_ips = get_a_records("dns.google")
        canary_resp = send_dns_query("use-application-dns.net")
        assert "127.0.0.1" in doh_ips, "Lỗi: Chưa chặn DoH endpoint dns.google!"
        assert canary_resp.header.rcode == RCODE.NXDOMAIN, "Lỗi: Canary DoH phải trả về NXDOMAIN!"
        print("  -> PASSED: Đã chặn DoH endpoint và trả về NXDOMAIN cho Canary domain!")

        # TEST 7: Chuẩn hóa tên miền cấp 2 & Lược đồ sự kiện F3/NT2
        print("\n[TEST 7] Kiểm tra chuẩn hóa tên miền cấp hai (SLD) và lược đồ sự kiện F3 (NT2)...")
        assert extract_registered_domain("portal.fit.hcmus.edu.vn") == "hcmus.edu.vn"
        assert extract_registered_domain("https://m.sub.facebook.com/login") == "facebook.com"
        assert len(f3_events) > 0
        sample_evt = f3_events[0]
        expected_keys = {"ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}
        assert set(sample_evt.keys()) == expected_keys, f"Lược đồ sự kiện F3 sai chuẩn: {sample_evt.keys()}"
        print(f"  -> Bản ghi F3 mẫu: {sample_evt}")
        print("  -> PASSED: Tuân thủ tuyệt đối lược đồ 7 trường F3 và rút gọn tên miền cấp hai!")

        # TEST 8: Kiểm tra chữ ký toàn vẹn HMAC-SHA256 và phiên bản chính sách (F4)
        print("\n[TEST 8] Kiểm tra xác thực chữ ký HMAC-SHA256 và chống hạ cấp phiên bản chính sách (F4)...")
        secret = "ogk_shared_secret_key_2026"
        new_policy = {
            "version": 2,
            "policy_id": "policy_v2",
            "safesearch_enabled": True,
            "active_categories": {"social": True},
        }
        valid_sig = PolicyRuleEngine.compute_policy_hmac(new_policy, secret)
        # Thử chữ ký giả mạo -> phải bị từ chối
        assert server.rule_engine.verify_and_update_policy(new_policy, "tampered_sig", secret) is False
        # Chữ ký hợp lệ -> cập nhật thành công lên version 2
        assert server.rule_engine.verify_and_update_policy(new_policy, valid_sig, secret) is True
        assert server.rule_engine.policy_version == 2
        # Thử phát lại policy version 1 (rollback attack) -> phải bị từ chối
        old_policy = {"version": 1, "policy_id": "policy_v1"}
        old_sig = PolicyRuleEngine.compute_policy_hmac(old_policy, secret)
        assert server.rule_engine.verify_and_update_policy(old_policy, old_sig, secret) is False
        print("  -> PASSED: Xác thực HMAC-SHA256 và chống rollback version chính xác!")

        print("\n" + "=" * 65)
        print("TẤT CẢ 8/8 TEST CASES ĐÃ VƯỢT QUA XUẤT SẮC!")
        print("=" * 65)

    finally:
        server.stop()


if __name__ == "__main__":
    run_tests()
