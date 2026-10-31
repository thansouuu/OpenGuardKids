"""
Module: run_live.py
Mục đích: Khởi chạy toàn bộ hệ thống DNS Proxy + Block Server thật trên máy tính.
Quy trình của lập trình viên khi Test thực tế:
1. Bật DNS Proxy ở cổng UDP 53
2. Bật Block Server ở cổng HTTP 80
3. Tự động đổi DNS card mạng (Wi-Fi/Ethernet) sang 127.0.0.1
4. Lập trình viên mở trình duyệt Chrome test thật
5. Khi bấm Ctrl + C: Tự động khôi phục DNS về bình thường (DHCP)
"""

import sys
import io
import time
import threading
import ctypes

# Cấu hình UTF-8 cho Console
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

from dns_server import DNSProxyServer
from block_server import run_block_server
import adapter_config


def is_admin():
    """Kiểm tra xem Terminal có đang chạy với quyền Administrator không."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def main():
    if not is_admin():
        print("=" * 65)
        print("⚠️  CẢNH BÁO: CẦN CHẠY VỚI QUYỀN ADMINISTRATOR!")
        print("=" * 65)
        print("Để mở cổng UDP 53 và đổi DNS của card mạng Windows:")
        print("1. Hãy đóng cửa sổ PowerShell hiện tại.")
        print("2. Chuột phải vào biểu tượng PowerShell / Terminal.")
        print("3. Chọn 'Run as Administrator'.")
        print("4. Chạy lại lệnh: python run_live.py")
        print("=" * 65)
        return

    active_adapters = adapter_config.get_active_adapters()
    print("=" * 65)
    print("🚀 ĐANG KHỞI CHẠY BẢO VỆ MẠNG CỤC BỘ (LIVE PROTECTION)")
    print(f"📡 Các card mạng phát hiện: {active_adapters}")
    print("=" * 65)

    # 1. Khởi động Block Server ở cổng 80 (chạy ngầm)
    block_thread = threading.Thread(target=run_block_server, kwargs={"port": 80}, daemon=True)
    block_thread.start()

    # 2. Khởi động DNS Proxy ở cổng 53
    dns_server = DNSProxyServer(listen_host="127.0.0.1", listen_port=53)
    dns_server.start()

    # 3. Đổi DNS của các card mạng đang kết nối về 127.0.0.1
    modified_adapters = []
    for adapter in active_adapters:
        if adapter_config.set_dns_to_localhost(adapter, "127.0.0.1"):
            modified_adapters.append(adapter)

    print("\n✅ HỆ THỐNG ĐÃ SẴN SÀNG ĐỂ TEST THỰC TẾ:")
    print("👉 Bây giờ bạn hãy mở Google Chrome lên và thử:")
    print("   1. Gõ: http://betting-sim-01.example.com  --> Sẽ bị chặn và hiện trang giải thích!")
    print("   2. Gõ: google.com        --> SafeSearch sẽ tự động bật nghiêm ngặt!")
    print("   3. Gõ: youtube.com       --> Chế độ hạn chế (Restricted) kích hoạt!")
    print("   4. Gõ: chinhphu.vn       --> Vào bình thường!")
    print("\n🛑 Nhấn Ctrl + C để dừng và tự động khôi phục cài đặt mạng ban đầu.\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n\n⏳ Đang dừng hệ thống và khôi phục lại mạng Wi-Fi/Ethernet...")
    finally:
        # Khôi phục DNS về DHCP tự động cho tất cả card mạng
        for adapter in modified_adapters:
            adapter_config.restore_dns_to_dhcp(adapter)
        dns_server.stop()
        print("✅ Đã khôi phục cài đặt mạng thành công. Máy tính trở lại bình thường!")


if __name__ == "__main__":
    main()
