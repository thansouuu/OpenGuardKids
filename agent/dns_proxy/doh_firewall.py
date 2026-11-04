"""
Module: agent/dns_proxy/doh_firewall.py
NC-10: Chặn DNS-over-HTTPS (DoH) / DNS-over-TLS (DoT) ở TẦNG MẠNG bằng Windows Firewall, để trình duyệt (Chrome, Edge,
Firefox) không vòng qua DNS proxy của agent.

Cách làm: kết nối RA tới địa chỉ IP của các điểm cuối DoH đã biết (cổng TCP/UDP 443) và mọi kết nối DoT (TCP 853) bị chặn.
Trình duyệt không tới được máy chủ DoH sẽ tự quay về DNS của hệ điều hành (chính là proxy của agent).

GIỚI HẠN (phải nêu trong báo cáo): đây là biện pháp GIẢM THIỂU theo danh sách điểm cuối đã biết, không phải bảo đảm tuyệt
đối: nhà cung cấp mới / địa chỉ IP đổi vẫn có thể lọt; một số nhà cung cấp dùng chung IP với dịch vụ khác nên có thể chặn
nhầm HTTPS tới chính IP đó (đã hạn chế bằng cách chỉ chặn các IP chuyên dụng cho DNS: dns.google, quad9, opendns...).
Bị tắt mặc định; chỉ bật bằng cờ `--block-doh` (cần Administrator). Luật có tiền tố `OGK-DoH-` để gỡ SẠCH khi dừng agent.
"""

import logging
import subprocess
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

logger = logging.getLogger("ogk.doh_firewall")

RULE_PREFIX = "OGK-DoH-"

# IP chuyên dụng của các dịch vụ DNS công cộng (không dùng chung với trang web thường)
KNOWN_DOH_IPS: Tuple[str, ...] = (
    "8.8.8.8", "8.8.4.4", "2001:4860:4860::8888", "2001:4860:4860::8844",   # Google Public DNS (dns.google)
    "1.1.1.1", "1.0.0.1", "2606:4700:4700::1111", "2606:4700:4700::1001",   # Cloudflare (cloudflare-dns.com)
    "9.9.9.9", "149.112.112.112", "2620:fe::fe", "2620:fe::9",              # Quad9
    "208.67.222.222", "208.67.220.220",                                     # OpenDNS
    "94.140.14.14", "94.140.15.15",                                         # AdGuard DNS
    "185.228.168.9", "185.228.169.9",                                       # CleanBrowsing
    "45.90.28.0", "45.90.30.0",                                             # NextDNS
)

# Nhà cung cấp có nhiều IP thay đổi: phân giải thêm từ DNS thượng nguồn TRƯỚC khi đổi DNS/tạo luật
UPSTREAM_RESOLVER = "1.1.1.1"

Runner = Callable[[List[str]], Tuple[int, str]]
Resolver = Callable[[str], List[str]]


def _default_runner(cmd: List[str]) -> Tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _default_resolver(host: str) -> List[str]:
    """Phân giải TRỰC TIẾP qua DNS thượng nguồn (không qua proxy của agent, vì proxy chặn các tên DoH)."""
    try:
        from dnslib import DNSRecord

        reply = DNSRecord.parse(DNSRecord.question(host).send(UPSTREAM_RESOLVER, 53, timeout=2.0))
        return [str(r.rdata) for r in reply.rr if r.rtype in (1, 28)]
    except Exception:
        return []


def _powershell(script: str) -> List[str]:
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script]


def is_admin() -> bool:
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class DohFirewall:
    """Tạo / gỡ luật Windows Firewall chặn DoH + DoT. `runner` và `resolver` thay được để test không đụng tường lửa thật."""

    def __init__(
        self,
        runner: Runner = _default_runner,
        resolver: Resolver = _default_resolver,
        hostnames: Optional[Iterable[str]] = None,
    ):
        self._run = runner
        self._resolve = resolver
        if hostnames is None:
            from .rules import DOH_ENDPOINT_DOMAINS

            hostnames = DOH_ENDPOINT_DOMAINS
        self.hostnames = list(hostnames)
        self.applied: List[str] = []

    # -- thu thập địa chỉ --
    def collect_addresses(self) -> List[str]:
        addrs = list(KNOWN_DOH_IPS)
        for host in self.hostnames:
            try:
                addrs.extend(self._resolve(host))
            except Exception:
                continue
        # Không bao giờ chặn địa chỉ nội bộ / vòng lặp (kẻo tự cắt đứt mạng LAN hay proxy)
        out: List[str] = []
        for a in addrs:
            a = a.strip()
            if not a or a in out:
                continue
            if a.startswith(("127.", "10.", "192.168.", "169.254.", "0.")) or a in ("::1", "::"):
                continue
            out.append(a)
        return out

    # -- áp dụng / gỡ --
    @staticmethod
    def _rule_script(name: str, protocol: str, port: str, addresses: Optional[Sequence[str]]) -> str:
        remote = f" -RemoteAddress {','.join(addresses)}" if addresses else ""
        return (
            f"New-NetFirewallRule -DisplayName '{name}' -Direction Outbound -Action Block "
            f"-Protocol {protocol} -RemotePort {port}{remote} -Profile Any -Description 'OpenGuard Kids chặn DoH/DoT' | Out-Null"
        )

    def apply(self) -> List[str]:
        """Xóa luật cũ rồi tạo luật mới. Trả danh sách tên luật đã tạo. Ném RuntimeError nếu lệnh đầu tiên thất bại."""
        self.remove()
        addresses = self.collect_addresses()
        plan: List[Tuple[str, str, str, Optional[List[str]]]] = [
            (f"{RULE_PREFIX}TCP443", "TCP", "443", addresses),
            (f"{RULE_PREFIX}UDP443", "UDP", "443", addresses),   # DoH3/QUIC
            (f"{RULE_PREFIX}DoT-TCP853", "TCP", "853", None),    # DNS-over-TLS tới bất kỳ máy chủ nào
            (f"{RULE_PREFIX}DoT-UDP853", "UDP", "853", None),    # DNS-over-QUIC
        ]
        created: List[str] = []
        for name, proto, port, addr in plan:
            rc, out = self._run(_powershell(self._rule_script(name, proto, port, addr)))
            if rc != 0:
                logger.error("Không tạo được luật tường lửa %s: %s", name, out.strip()[:200])
                if not created:
                    raise RuntimeError("Không tạo được luật tường lửa chặn DoH (cần quyền Administrator).")
                continue
            created.append(name)
        self.applied = created
        logger.info("Đã chặn DoH/DoT ở tầng mạng: %d luật, %d địa chỉ.", len(created), len(addresses))
        return created

    def remove(self) -> bool:
        """Gỡ MỌI luật có tiền tố OGK-DoH- (kể cả luật còn sót từ lần chạy trước bị tắt đột ngột)."""
        script = f"Get-NetFirewallRule -DisplayName '{RULE_PREFIX}*' -ErrorAction SilentlyContinue | Remove-NetFirewallRule"
        rc, _ = self._run(_powershell(script))
        self.applied = []
        return rc == 0
