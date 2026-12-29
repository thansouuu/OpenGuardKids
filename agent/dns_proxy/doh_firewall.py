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

DNS thường qua cổng 53 (G1 #4): ứng dụng tự hỏi máy chủ DNS ngoài (`nslookup x 8.8.8.8`, DNS IPv6 của router mà agent
không đổi) thì đi vòng qua proxy. Khi `block_plain_dns` bật, thêm luật chặn RA cổng 53 TCP/UDP tới mọi địa chỉ TRỪ DNS
thượng nguồn của agent và vùng vòng lặp. Windows Firewall cho luật chặn thắng luật cho phép, nên phần "trừ" được viết
thành các dải địa chỉ bù. Chỉ bật khi DNS của máy đã trỏ về agent, nếu không cả máy mất DNS.
"""

import ipaddress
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
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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


def complement_ranges(excluded: Iterable[str], version: int) -> List[str]:
    """Các dải địa chỉ (dạng Windows Firewall "a-b" hoặc "a") phủ TOÀN BỘ không gian IPv4/IPv6 trừ `excluded`.

    `excluded` nhận địa chỉ đơn hoặc mạng CIDR; mục không hợp lệ hoặc khác phiên bản IP thì bỏ qua.
    """
    cls = ipaddress.IPv4Address if version == 4 else ipaddress.IPv6Address
    top = int(cls(2 ** (32 if version == 4 else 128) - 1))
    holes = []
    for item in excluded:
        try:
            net = ipaddress.ip_network(str(item).strip(), strict=False)
        except ValueError:
            continue
        if net.version == version:
            holes.append((int(net.network_address), int(net.broadcast_address)))
    out: List[str] = []
    cursor = 0
    for lo, hi in sorted(holes):
        if lo > cursor:
            out.append(_range_text(cls, cursor, lo - 1))
        cursor = max(cursor, hi + 1)
    if cursor <= top:
        out.append(_range_text(cls, cursor, top))
    return out


def _range_text(cls, lo: int, hi: int) -> str:
    return str(cls(lo)) if lo == hi else f"{cls(lo)}-{cls(hi)}"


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
        block_plain_dns: bool = False,
        upstream_ips: Sequence[str] = (UPSTREAM_RESOLVER,),
    ):
        self._run = runner
        self._resolve = resolver
        self.block_plain_dns = block_plain_dns
        self.upstream_ips = list(upstream_ips)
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
    def plain_dns_block_ranges(self) -> List[str]:
        """Địa chỉ đích của luật chặn cổng 53: mọi nơi trừ DNS thượng nguồn của agent và vùng vòng lặp."""
        keep = [ip for ip in self.upstream_ips if ip]
        valid = []
        for ip in keep:
            try:
                valid.append(str(ipaddress.ip_address(ip.strip())))
            except ValueError:
                continue
        if not valid:
            return []  # không biết thượng nguồn thì không chặn (kẻo chính agent mất DNS)
        return complement_ranges(valid + ["127.0.0.0/8"], 4) + complement_ranges(valid + ["::1"], 6)

    @staticmethod
    def _rule_script(name: str, protocol: str, port: str, addresses: Optional[Sequence[str]],
                     description: str = "OpenGuard Kids chặn DoH/DoT") -> str:
        remote = f" -RemoteAddress {','.join(addresses)}" if addresses else ""
        return (
            f"New-NetFirewallRule -DisplayName '{name}' -Direction Outbound -Action Block "
            f"-Protocol {protocol} -RemotePort {port}{remote} -Profile Any -Description '{description}' | Out-Null"
        )

    def apply(self) -> List[str]:
        """Xóa luật cũ rồi tạo luật mới. Trả danh sách tên luật đã tạo. Ném RuntimeError nếu lệnh đầu tiên thất bại."""
        self.remove()
        addresses = self.collect_addresses()
        doh_desc = "OpenGuard Kids chặn DoH/DoT"
        plan: List[Tuple[str, str, str, Optional[List[str]], str]] = [
            (f"{RULE_PREFIX}TCP443", "TCP", "443", addresses, doh_desc),
            (f"{RULE_PREFIX}UDP443", "UDP", "443", addresses, doh_desc),   # DoH3/QUIC
            (f"{RULE_PREFIX}DoT-TCP853", "TCP", "853", None, doh_desc),    # DNS-over-TLS tới bất kỳ máy chủ nào
            (f"{RULE_PREFIX}DoT-UDP853", "UDP", "853", None, doh_desc),    # DNS-over-QUIC
        ]
        if self.block_plain_dns:
            ranges = self.plain_dns_block_ranges()
            if ranges:
                dns_desc = "OpenGuard Kids chặn DNS ngoài (chỉ cho phép DNS qua bộ lọc)"
                plan += [
                    (f"{RULE_PREFIX}DNS53-UDP", "UDP", "53", ranges, dns_desc),
                    (f"{RULE_PREFIX}DNS53-TCP", "TCP", "53", ranges, dns_desc),
                ]
            else:
                logger.warning("Bỏ qua chặn DNS cổng 53: DNS thượng nguồn không phải địa chỉ IP (%s).", self.upstream_ips)
        created: List[str] = []
        for name, proto, port, addr, desc in plan:
            rc, out = self._run(_powershell(self._rule_script(name, proto, port, addr, desc)))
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
