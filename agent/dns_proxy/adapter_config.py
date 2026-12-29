"""
Module: adapter_config.py
Mục đích: Tự động cấu hình DNS của card mạng Windows trỏ về 127.0.0.1 và phục hồi khi tắt.
Kỹ thuật: netsh interface ipv4 / PowerShell WMI
"""

import subprocess
import re
from typing import List, Optional


_POWERSHELL_UP_ADAPTERS = (
    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
    "Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | ForEach-Object { $_.Name }"
)


def _adapters_from_powershell(runner=None) -> Optional[List[str]]:
    """
    Card mạng đang hoạt động theo `Get-NetAdapter`. Trường `Status` luôn là giá trị tiếng Anh ('Up') dù Windows dùng
    ngôn ngữ nào, nên cách này không phụ thuộc ngôn ngữ giao diện. Trả None nếu không chạy được PowerShell.
    """
    cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _POWERSHELL_UP_ADAPTERS]
    try:
        if runner is not None:
            code, output = runner(cmd)
        else:
            proc = subprocess.run(cmd, capture_output=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            code, output = proc.returncode, proc.stdout.decode("utf-8", errors="replace")
    except Exception:
        return None
    if code != 0:
        return None
    return [line.strip() for line in output.splitlines() if line.strip()]


def get_active_adapters(runner=None) -> List[str]:
    """
    Lấy danh sách các card mạng (Interface) đang hoạt động có kết nối Internet.

    Trước đây chỉ đọc bảng của `netsh` và tìm chữ "Connected" / "Đã kết nối": trên Windows ngôn ngữ khác (Pháp, Nhật...)
    hàm trả danh sách rỗng và DNS của máy không bao giờ được trỏ về bộ lọc. Nay dùng `Get-NetAdapter` trước; chỉ khi không
    chạy được PowerShell mới quay về cách đọc `netsh` cũ.
    """
    adapters = _adapters_from_powershell(runner)
    if adapters is not None:
        return adapters
    try:
        output = subprocess.check_output(
            ["netsh", "interface", "show", "interface"], 
            text=True, 
            encoding="utf-8", 
            errors="ignore",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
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
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if res.returncode == 0:
            print(f"[AdapterConfig] Đã khôi phục DNS tự động (DHCP) cho [{adapter_name}]")
            return True
        else:
            print(f"[AdapterConfig] Không thể khôi phục DHCP cho [{adapter_name}]: {res.stderr}")
            return False
    except Exception as e:
        print(f"[AdapterConfig] Lỗi: {e}")
        return False
