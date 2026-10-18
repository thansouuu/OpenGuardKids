"""
Module: adapter_config.py
Mục đích: Tự động cấu hình DNS của card mạng Windows trỏ về 127.0.0.1 và phục hồi khi tắt.
Kỹ thuật: netsh interface ipv4 / PowerShell WMI
"""

import subprocess
import re
from typing import List, Optional


def get_active_adapters() -> List[str]:
    """Lấy danh sách các card mạng (Interface) đang hoạt động có kết nối Internet."""
    try:
        output = subprocess.check_output(
            ["netsh", "interface", "show", "interface"], 
            text=True, 
            encoding="utf-8", 
            errors="ignore"
        )
        adapters = []
        for line in output.splitlines():
            line = line.strip()
            # Cột: Admin State | State | Type | Interface Name
            if "Connected" in line or "Đã kết nối" in line:
                parts = re.split(r"\s{2,}", line)
                if len(parts) >= 4:
                    adapters.append(parts[3])
        return adapters
    except Exception as e:
        print(f"[AdapterConfig] Lỗi khi quét card mạng: {e}")
        return ["Wi-Fi", "Ethernet"]


def set_dns_to_localhost(adapter_name: str, dns_ip: str = "127.0.0.1") -> bool:
    """
    Trỏ DNS của card mạng về localhost.
    Lưu ý: Cần quyền Administrator để thực thi lệnh netsh.
    """
    try:
        cmd = f'netsh interface ip set dns name="{adapter_name}" static {dns_ip} primary'
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            print(f"[AdapterConfig] Đã trỏ DNS của [{adapter_name}] về {dns_ip}")
            return True
        else:
            print(f"[AdapterConfig] Không thể gán DNS cho [{adapter_name}]: {res.stderr}")
            return False
    except Exception as e:
        print(f"[AdapterConfig] Lỗi: {e}")
        return False


def restore_dns_to_dhcp(adapter_name: str) -> bool:
    """
    Khôi phục cài đặt DNS của card mạng về tự động (DHCP).
    Thực hiện khi Service dừng để đảm bảo máy trẻ không bị rớt mạng.
    """
    try:
        cmd = f'netsh interface ip set dns name="{adapter_name}" dhcp'
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            print(f"[AdapterConfig] Đã khôi phục DNS tự động (DHCP) cho [{adapter_name}]")
            return True
        else:
            print(f"[AdapterConfig] Không thể khôi phục DHCP cho [{adapter_name}]: {res.stderr}")
            return False
    except Exception as e:
        print(f"[AdapterConfig] Lỗi: {e}")
        return False
