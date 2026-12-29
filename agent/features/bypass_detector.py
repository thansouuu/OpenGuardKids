"""
Module: agent/features/bypass_detector.py
NC-9: Phát hiện trẻ lách luật chặn bằng VPN, proxy hoặc đổi DNS.

Ba tín hiệu (mỗi tín hiệu có một mã `code`, đi lên server dưới dạng sự kiện `quota_warning` với subject = `bypass_<code>`):
  - vpn   : card mạng ảo của VPN đang bật (TAP-Windows, WireGuard, Wintun, OpenVPN, NordLynx...) hoặc tiến trình
            VPN / proxy-tunnel đã biết đang chạy (openvpn.exe, tor.exe, psiphon3.exe...).
  - proxy : proxy hệ thống của Windows đang bật (ProxyEnable=1, đọc ở mọi hồ sơ người dùng đang nạp trong HKEY_USERS,
            vì agent chạy bằng SYSTEM nên HKCU của nó không phải của trẻ) hoặc có tệp PAC (AutoConfigURL).
  - dns   : khi agent đang quản lý DNS (--manage-dns) mà card mạng đang hoạt động không còn trỏ về 127.0.0.1.
  - admin : tài khoản đang đăng nhập thuộc nhóm Administrators (F5 yêu cầu tài khoản của trẻ KHÔNG thuộc nhóm này).
            Chỉ kiểm tra được khi agent chạy bằng SYSTEM (cài dạng dịch vụ); chạy tay khi phát triển thì bỏ qua.

GIỚI HẠN (phải nêu trong báo cáo): đây là phát hiện theo dấu hiệu đã biết, không phải bảo đảm tuyệt đối. VPN đặt tên lạ,
VPN chạy hoàn toàn trong trình duyệt (tiện ích mở rộng) hoặc proxy cấu hình riêng trong từng ứng dụng sẽ không bị phát
hiện. Mô-đun chỉ BÁO (cho phụ huynh và cho trẻ biết), không tự gỡ VPN hay chặn mạng.

Mọi hàm đọc hệ thống đều tiêm được (runner / registry reader) để kiểm thử không cần quyền hay VPN thật.
"""

import logging
import subprocess
import threading
import time
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

logger = logging.getLogger("ogk.bypass")

# Từ khóa trong tên / mô tả card mạng ảo của VPN (so khớp không phân biệt hoa thường)
VPN_ADAPTER_KEYWORDS: Tuple[str, ...] = (
    "tap-windows", "wintun", "wireguard", "openvpn", "nordlynx", "nordvpn", "expressvpn", "protonvpn", "surfshark",
    "mullvad", "windscribe", "cyberghost", "hotspot shield", "fortinet", "cisco anyconnect", "pulse secure",
    "globalprotect", "softether", "zerotier", "tailscale", "hamachi", "vpn client adapter", "wan miniport (pptp)",
    "wan miniport (l2tp)", "wan miniport (sstp)", "wan miniport (ikev2)",
)
# Card ảo hợp lệ của Windows, không phải VPN
ADAPTER_IGNORE_KEYWORDS: Tuple[str, ...] = ("hyper-v", "vethernet", "vmware", "virtualbox", "loopback", "bluetooth")

# Tên tiến trình VPN / proxy-tunnel phổ biến
VPN_PROCESS_NAMES: Set[str] = {
    "openvpn.exe", "openvpn-gui.exe", "openvpnserv.exe", "wireguard.exe", "nordvpn.exe", "nordvpn-service.exe",
    "expressvpn.exe", "expressvpnd.exe", "protonvpn.exe", "protonvpn.client.exe", "surfshark.exe", "mullvad-vpn.exe",
    "windscribe.exe", "cyberghost.exe", "hotspotshield.exe", "psiphon3.exe", "lantern.exe", "tor.exe", "obfs4proxy.exe",
    "v2ray.exe", "xray.exe", "clash.exe", "clash-verge.exe", "shadowsocks.exe", "sslocal.exe", "outline.exe",
    "tailscale.exe", "tailscaled.exe", "zerotier-one_x64.exe", "hamachi-2-ui.exe",
}

CODE_LABELS = {
    "vpn": "đang bật VPN",
    "proxy": "đang bật proxy hệ thống",
    "dns": "đã đổi máy chủ DNS ra khỏi bộ lọc của OpenGuard Kids",
    "admin": "đang dùng tài khoản có quyền quản trị (Administrators)",
}

ADMINISTRATORS_SID = "S-1-5-32-544"

Runner = Callable[[List[str]], Tuple[int, str]]
ProxyReader = Callable[[], List[str]]


def _default_runner(cmd: List[str]) -> Tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return proc.returncode, proc.stdout or ""


def _default_proxy_reader() -> List[str]:
    """Đọc cài đặt proxy của mọi hồ sơ người dùng đang nạp. Trả danh sách mô tả (rỗng = không có proxy)."""
    try:
        import winreg
    except ImportError:  # không phải Windows
        return []
    found: List[str] = []
    try:
        root = winreg.OpenKey(winreg.HKEY_USERS, "")
    except OSError:
        return []
    index = 0
    while True:
        try:
            sid = winreg.EnumKey(root, index)
        except OSError:
            break
        index += 1
        if sid.endswith("_Classes") or sid in (".DEFAULT", "S-1-5-18", "S-1-5-19", "S-1-5-20"):
            continue
        try:
            key = winreg.OpenKey(winreg.HKEY_USERS, sid + r"\Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        except OSError:
            continue
        try:
            try:
                if int(winreg.QueryValueEx(key, "ProxyEnable")[0]) == 1:
                    found.append("manual")
            except OSError:
                pass
            try:
                if str(winreg.QueryValueEx(key, "AutoConfigURL")[0]).strip():
                    found.append("pac")
            except OSError:
                pass
        finally:
            winreg.CloseKey(key)
    winreg.CloseKey(root)
    return found


def _default_admin_check() -> bool:
    """
    True nếu người đang đăng nhập thuộc nhóm Administrators. Đọc danh sách nhóm trong token (kể cả token bị UAC lọc,
    khi đó nhóm quản trị vẫn có mặt ở dạng "chỉ để từ chối"). WTSQueryUserToken cần quyền SYSTEM; không có quyền hoặc
    chưa ai đăng nhập thì ném lỗi, và nơi gọi coi là "không xác định".
    """
    import win32security
    import win32ts

    token = win32ts.WTSQueryUserToken(win32ts.WTSGetActiveConsoleSessionId())
    groups = win32security.GetTokenInformation(token, win32security.TokenGroups)
    return any(win32security.ConvertSidToStringSid(sid) == ADMINISTRATORS_SID for sid, _attributes in groups)


def dns_changed_away(adapters: Iterable[str], runner: Optional[Runner] = None) -> bool:
    """True nếu một trong các card `adapters` (đã được agent đặt DNS = 127.0.0.1) nay trỏ tới máy chủ DNS khác."""
    run = runner or _default_runner
    for name in adapters:
        safe = name.replace("'", "''")
        script = (
            f"(Get-DnsClientServerAddress -InterfaceAlias '{safe}' -AddressFamily IPv4)."
            "ServerAddresses -join ','"
        )
        code, out = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
        servers = [s.strip() for s in out.strip().split(",") if s.strip()]
        if code == 0 and servers and any(s != "127.0.0.1" for s in servers):
            return True
    return False


class BypassDetector:
    """
    `scan()` trả tập mã đang vi phạm. `poll()` so với lần trước và chỉ trả các mã MỚI xuất hiện (hoặc đã biến mất rồi
    quay lại), để agent báo đúng một lần mỗi lần trẻ bật, không báo lặp mỗi chu kỳ.
    """

    def __init__(
        self,
        runner: Optional[Runner] = None,
        proxy_reader: Optional[ProxyReader] = None,
        check_dns: Callable[[], bool] = lambda: False,
        min_interval: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
        admin_check: Optional[Callable[[], bool]] = None,
    ):
        self.admin_check = admin_check or _default_admin_check
        self.runner = runner or _default_runner
        self.proxy_reader = proxy_reader or _default_proxy_reader
        self.check_dns = check_dns  # True = DNS đã bị đổi (chỉ có ý nghĩa khi agent đang quản lý DNS)
        self.min_interval = min_interval
        self._clock = clock
        self._last_poll: Optional[float] = None
        self._worker: Optional[threading.Thread] = None  # lượt quét nền đang chạy / chờ lấy kết quả
        self._result: Optional[Dict[str, str]] = None
        self.active: Dict[str, str] = {}  # code -> chi tiết ngắn (chỉ ở RAM, hiển thị cho trẻ / nhật ký cục bộ)

    # -- tín hiệu -----------------------------------------------------------------
    def _vpn_adapters(self) -> List[str]:
        script = "Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | ForEach-Object { $_.Name + '|' + $_.InterfaceDescription }"
        code, out = self.runner(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
        if code != 0:
            return []
        hits = []
        for line in out.splitlines():
            text = line.strip().lower()
            if not text or any(word in text for word in ADAPTER_IGNORE_KEYWORDS):
                continue
            if any(word in text for word in VPN_ADAPTER_KEYWORDS):
                hits.append(line.strip().split("|")[0])
        return hits

    def _vpn_processes(self) -> List[str]:
        code, out = self.runner(["tasklist", "/FO", "CSV", "/NH"])
        if code != 0:
            return []
        names = set()
        for line in out.splitlines():
            first = line.split(",", 1)[0].strip().strip('"').lower()
            if first in VPN_PROCESS_NAMES:
                names.add(first)
        return sorted(names)

    def scan(self) -> Dict[str, str]:
        found: Dict[str, str] = {}
        try:
            adapters, procs = self._vpn_adapters(), self._vpn_processes()
            if adapters or procs:
                found["vpn"] = ", ".join((adapters + procs)[:3])
        except Exception:
            logger.exception("Không quét được dấu hiệu VPN")
        try:
            proxies = self.proxy_reader()
            if proxies:
                found["proxy"] = "PAC" if proxies == ["pac"] else "thủ công"
        except Exception:
            logger.exception("Không đọc được cấu hình proxy")
        try:
            if self.check_dns():
                found["dns"] = "không trỏ về 127.0.0.1"
        except Exception:
            logger.exception("Không kiểm tra được DNS card mạng")
        try:
            if self.admin_check():
                found["admin"] = "thuộc nhóm Administrators"
        except Exception:
            logger.debug("Không xác định được quyền của tài khoản đang đăng nhập", exc_info=True)
        return found

    def _due(self, force: bool = False) -> bool:
        """Đủ `min_interval` giây kể từ lần bắt đầu quét trước thì ghi nhận lượt mới và trả True."""
        now = self._clock()
        if not force and self._last_poll is not None and now - self._last_poll < self.min_interval:
            return False
        self._last_poll = now
        return True

    def _apply(self, current: Dict[str, str]) -> List[str]:
        new_codes = [code for code in current if code not in self.active]
        self.active = current
        return new_codes

    def poll(self, force: bool = False) -> List[str]:
        """Quét ĐỒNG BỘ, trả các mã mới phát hiện kể từ lần quét trước. Vòng tick dùng `poll_background`."""
        return self._apply(self.scan()) if self._due(force) else []

    def poll_background(self) -> List[str]:
        """
        Như `poll` nhưng không bao giờ chờ lệnh hệ thống: `scan()` chạy ở luồng phụ, lần gọi sau khi quét xong mới trả
        kết quả. Luồng phụ chỉ đọc; `active` và danh sách mã mới được cập nhật ở luồng gọi. Mỗi lúc tối đa một lượt quét.
        """
        worker = self._worker
        if worker is not None:
            if worker.is_alive():
                return []
            self._worker = None
            current, self._result = self._result, None
            return [] if current is None else self._apply(current)
        if self._due():
            self._worker = threading.Thread(target=self._scan_into_result, name="ogk-bypass-scan", daemon=True)
            self._worker.start()
        return []

    def _scan_into_result(self) -> None:
        self._result = self.scan()

    def wait_scan(self, timeout: Optional[float] = None) -> None:
        """Chờ lượt quét nền hiện tại xong (dùng cho kiểm thử)."""
        if self._worker is not None:
            self._worker.join(timeout)
