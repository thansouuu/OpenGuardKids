"""
Module: rules.py
Mục đích: Định nghĩa và kiểm tra các luật lọc tên miền (DNS Rules)
Tuân thủ tuyệt đối các nguyên tắc trong đặc tả đồ án:
- NT2 & F3: Rút gọn tên miền cấp hai (Second-level / Registrable domain) khi ghi nhận sự kiện
- NT4: Mọi hành động phải giải thích được
- NT6: Danh sách an toàn miễn chặn vĩnh viễn (Bypass Whitelist)
- F2: Phân loại 6 nhóm (Giáo dục, Giải trí, Mạng xã hội, Trò chơi, Không phù hợp lứa tuổi, Chưa phân loại),
      chính sách mặc định cho trẻ 6-11 tuổi, danh mục >= 200 tên miền an toàn (không chứa tên miền người lớn thật)
- F4: Kiểm tra phiên bản và chữ ký toàn vẹn HMAC-SHA256 của chính sách
"""

import fnmatch
import hashlib
import hmac
import json
from typing import Any, Dict, List, Optional, Tuple

# 1. DANH SÁCH MIỄN CHẶN VĨNH VIỄN (NT6: Whitelist bất khả xâm phạm)
# Bất kể phụ huynh cấu hình thế nào, các domain này luôn được phép phân giải.
PERMANENT_WHITELIST = [
    # Cứu hộ, bảo vệ trẻ em & dịch vụ công khẩn cấp
    "111.vn",
    "tongdai111.vn",
    "treem.gov.vn",
    "chinhphu.vn",
    "bocongan.gov.vn",
    "moh.gov.vn",
    "dichvucong.gov.vn",
    # Cổng giáo dục học đường
    "*.edu.vn",
    "*.moet.gov.vn",
    "*.hcmus.edu.vn",
    "*.vnuhcm.edu.vn",
    "*.vnu.edu.vn",
    "k12online.vn",
    "shub.edu.vn",
    "olm.vn",
    "vietjack.com",
    "violet.vn",
    "hocmai.vn",
    "vndoc.com",
    "loigiaihay.com",
    # Hạ tầng thiết yếu của hệ điều hành: chỉ đồng bộ giờ và Windows Update. Trước đây là cả `*.microsoft.com`, nên phụ
    # huynh không chặn được xbox.microsoft.com hay các trang giải trí khác dưới tên miền Microsoft.
    "time.windows.com",
    "*.windowsupdate.com",
    "*.update.microsoft.com",
    "*.delivery.mp.microsoft.com",
]
# Danh sách này PHẢI trùng với PERMANENT_WHITELIST_NT6 trong backend/app/schemas.py (kiểm bằng test), để server từ chối
# ngay luật chặn mà agent sẽ bỏ qua, thay vì nhận rồi phụ huynh tưởng đã chặn.

# 2. BẢN ĐỒ SAFESEARCH & YOUTUBE RESTRICTED MODE (F2)
# Ép buộc các công cụ tìm kiếm trả về nội dung đã lọc an toàn
# Sử dụng VIP (Virtual IP) chính thức của Google, Microsoft, DuckDuckGo
SAFESEARCH_MAP = {
    # Google SafeSearch VIP IP: 216.239.38.120 (forcesafesearch.google.com)
    # Chỉ liệt kê đúng các tên miền TÌM KIẾM (khớp chính xác, không khớp tên miền con như mail./docs./classroom.)
    "google_domains": [
        "google.com", "www.google.com", "google.com.vn", "www.google.com.vn",
        "google.co.uk", "www.google.co.uk", "google.fr", "www.google.fr",
        "google.de", "www.google.de", "google.co.jp", "www.google.co.jp",
        "google.jp", "www.google.jp",
    ],
    "google_vip": "216.239.38.120",

    # YouTube Restricted Mode VIP IP: 216.239.38.119 (restrict.youtube.com)
    "youtube_domains": [
        "youtube.com", "www.youtube.com", "m.youtube.com",
        "youtubei.googleapis.com", "youtube.googleapis.com",
        "youtube-nocookie.com", "www.youtube-nocookie.com", "youtu.be"
    ],
    "youtube_vip": "216.239.38.119",

    # Bing Strict SafeSearch VIP IP: 204.79.197.220 (strict.bing.com)
    "bing_domains": [
        "bing.com", "www.bing.com"
    ],
    "bing_vip": "204.79.197.220",

    # DuckDuckGo SafeSearch VIP IP: 52.142.124.215 (safe.duckduckgo.com)
    "duckduckgo_domains": [
        "duckduckgo.com", "www.duckduckgo.com", "start.duckduckgo.com"
    ],
    "duckduckgo_vip": "52.142.124.215",
}

# Tên miền Canary của trình duyệt (Firefox/Chrome) dùng để kiểm tra DoH.
# Khi trả về NXDOMAIN cho canary domain này, trình duyệt tự động tắt DoH và tôn trọng DNS hệ thống.
DOH_CANARY_DOMAINS = [
    "use-application-dns.net",
    "mask.icloud.com",
    "mask-h2.icloud.com",
]

# 3. HẠ TẦNG PHÂN LOẠI 6 NHÓM THEO ĐỘ TUỔI (F2 & Phụ lục: >= 200 mục an toàn)
# LƯU Ý QUAN TRỌNG THEO ĐỀ BÀI:
# "Tuyệt đối không sử dụng, truy cập hay đính kèm tên miền có nội dung người lớn thật để thử nghiệm.
#  Bắt buộc dùng tên miền thử nghiệm trung tính (RFC 2606: .example.com, .test, .invalid)."
EDUCATION_DOMAINS = [
    "hcmus.edu.vn", "vnuhcm.edu.vn", "vnu.edu.vn", "hust.edu.vn", "hcmut.edu.vn",
    "uit.edu.vn", "ussh.edu.vn", "uel.edu.vn", "hcmiu.edu.vn", "ueh.edu.vn",
    "ftu.edu.vn", "neu.edu.vn", "hnue.edu.vn", "hcmue.edu.vn", "ute.udn.vn",
    "dut.udn.vn", "ctu.edu.vn", "ptit.edu.vn", "hvnh.edu.vn", "hanu.edu.vn",
    "moet.gov.vn", "k12online.vn", "shub.edu.vn", "olm.vn", "vietjack.com",
    "hocmai.vn", "vndoc.com", "loigiaihay.com", "violet.vn", "tuyensinh247.com",
    "khanacademy.org", "coursera.org", "edx.org", "udemy.com", "duolingo.com",
    "scratch.mit.edu", "code.org", "wikipedia.org", "wiktionary.org", "britannica.com",
    "geogebra.org", "desmos.com", "wolframalpha.com", "archive.org", "scholar.google.com",
    "ProjectGutenberg.org", "openstax.org", "quizlet.com", "kahoot.com", "ted.com",
]

ENTERTAINMENT_DOMAINS = [
    "pbskids.org", "kids.nationalgeographic.com", "nasa.gov", "spaceplace.nasa.gov",
    "cartoonnetwork.com", "nickjr.com", "disneyplus.com", "disneyjunior.com",
    "crayola.com", "funbrain.com", "starfall.com", "abcya.com", "highlightskids.com",
    "storylineonline.net", "timeforkids.com", "howstuffworks.com", "dkfindout.com",
    "sesamestreet.org", "lego.com", "marvelhq.com", "pokemon.com", "sanrio.com",
    "nhac.vn", "zingmp3.vn", "nhaccuatui.com", "spotify.com", "soundcloud.com",
    "vtvgo.vn", "vtv.vn", "thieunhivietnam.vn", "nxbtre.com.vn", "nxbkimdong.com.vn",
]

SOCIAL_DOMAINS = [
    "facebook.com", "*.facebook.com", "fb.com", "messenger.com",
    "tiktok.com", "*.tiktok.com", "instagram.com", "*.instagram.com",
    "twitter.com", "x.com", "*.x.com", "threads.net", "*.threads.net",
    "snapchat.com", "*.snapchat.com", "pinterest.com", "reddit.com", "*.reddit.com",
    "tumblr.com", "discord.com", "*.discord.com", "discordapp.com",
    "telegram.org", "web.telegram.org", "zalo.me", "chat.zalo.me",
    "weibo.com", "line.me", "vk.com", "9gag.com", "bereal.com", "twitch.tv",
    "omegle-sim.example.com", "chat-stranger-sim.example.com",
]

GAMES_DOMAINS = [
    "roblox.com", "*.roblox.com", "poki.com", "*.poki.com",
    "y8.com", "*.y8.com", "friv.com", "*.friv.com",
    "crazygames.com", "*.crazygames.com", "miniclip.com", "*.miniclip.com",
    "kongregate.com", "addictinggames.com", "armorgames.com", "newgrounds.com",
    "coolmathgames.com", "agame.com", "kizi.com", "lagged.com",
    "steampowered.com", "store.steampowered.com", "steamcommunity.com",
    "epicgames.com", "riotgames.com", "leagueoflegends.com", "playvalorant.com",
    "minecraft.net", "ea.com", "blizzard.com", "battle.net", "garena.vn",
    "genshin.hoyoverse.com", "hoyoverse.com", "itch.io", "chess.com",
]

# Tên miền mô phỏng nội dung không phù hợp lứa tuổi (Tuyệt đối dùng miền trung tính theo quy định F2)
INAPPROPRIATE_SIM_DOMAINS = [
    f"adult-sim-{i:02d}.example.com" for i in range(1, 26)
] + [
    f"unsafe-content-{i:02d}.test" for i in range(1, 16)
] + [
    f"age-restricted-{i:02d}.invalid" for i in range(1, 11)
] + [
    "badsite-demo.example.org", "restricted-portal.example.net",
    "mature-content-sim.example.com", "nsfw-filter-test.example.org",
    "explicit-sim.example.net", "harmful-challenge-sim.test",
    "cyberbullying-sim.test", "selfharm-prevention-test.invalid",
    "violence-game-sim.example.com", "phishing-malware-sim.test",
]

# Tên miền cờ bạc / cá cược (dùng cho kiểm thử danh mục không phù hợp / cờ bạc)
GAMBLING_SIM_DOMAINS = [
    # Chỉ dùng tên miền mô phỏng trung tính (RFC 2606), KHÔNG dùng tên miền cờ bạc thật.
    "betting-sim-01.example.com", "*.betting-sim-01.example.com",
    "betting-sim-02.example.com", "*.betting-sim-02.example.com",
    "betting-sim-03.example.com", "*.betting-sim-03.example.com",
    "betting-sim-04.example.com", "*.betting-sim-04.example.com",
    "casino-sim-01.example.com", "casino-sim-02.example.com",
    "lottery-scam-sim.test", "poker-bet-sim.example.org",
    "slot-machine-sim.test", "sportsbet-sim.example.net",
]

# Điểm cuối DNS-over-HTTPS (DoH) cần phát hiện và chặn để tránh vượt rào DNS Proxy (Phụ lục đề bài)
DOH_ENDPOINT_DOMAINS = [
    "dns.google", "dns.google.com", "8888.google",
    "cloudflare-dns.com", "mozilla.cloudflare-dns.com", "one.one.one.one",
    "dns.quad9.net", "dns9.quad9.net", "dns10.quad9.net",
    "doh.opendns.com", "doh.familyshield.opendns.com",
    "dns.adguard.com", "dns.adguard-dns.com",
    "doh.cleanbrowsing.org", "dns.nextdns.io",
]

# NC-6: nhóm tên miền bị chặn thêm trong giờ tập trung
FOCUS_BLOCK_CATEGORIES = ("entertainment", "social", "games")

DEFAULT_CATEGORIES = {
    "education": {
        "name": "Giáo dục & Học tập",
        "description": "Cổng thông tin trường học, thư viện số, từ điển, nền tảng học trực tuyến.",
        "domains": EDUCATION_DOMAINS,
    },
    "entertainment": {
        "name": "Giải trí phù hợp lứa tuổi",
        "description": "Kênh video thiếu nhi, trang truyện tranh giáo dục, khám phá khoa học.",
        "domains": ENTERTAINMENT_DOMAINS,
    },
    "social": {
        "name": "Mạng xã hội & Video ngắn",
        "description": "Các mạng xã hội gây xao nhãng việc học tập hoặc chưa phù hợp độ tuổi 6-11.",
        "domains": SOCIAL_DOMAINS,
    },
    "games": {
        "name": "Trò chơi trực tuyến",
        "description": "Các nền tảng web game và cổng phát hành trò chơi trực tuyến.",
        "domains": GAMES_DOMAINS,
    },
    "inappropriate": {
        "name": "Nội dung không phù hợp lứa tuổi",
        "description": "Các trang web mô phỏng nội dung nhạy cảm, bạo lực, độc hại không phù hợp với trẻ.",
        "domains": INAPPROPRIATE_SIM_DOMAINS,
    },
    # Giữ tương thích ngược với khóa 'adult' và 'gambling'
    "adult": {
        "name": "Nội dung không phù hợp lứa tuổi (Mô phỏng an toàn)",
        "description": "Các tên miền mô phỏng trung tính phục vụ kiểm thử lọc nội dung nhạy cảm.",
        "domains": INAPPROPRIATE_SIM_DOMAINS,
    },
    "gambling": {
        "name": "Cờ bạc & Cá cược",
        "description": "Các trang web cá độ, casino trực tuyến nguy cơ lừa đảo cao.",
        "domains": GAMBLING_SIM_DOMAINS,
    },
    "doh": {
        "name": "Điểm cuối DNS-over-HTTPS (Chống vượt rào DNS)",
        "description": "Các máy chủ phân giải DoH công cộng cần chặn để đảm bảo tuân thủ DNS cục bộ.",
        "domains": DOH_ENDPOINT_DOMAINS,
    },
}

# Đuôi tên miền cấp 2 phổ biến (ccTLD 2 tầng) dùng để rút trích đúng tên miền cấp hai theo F3/NT2
MULTI_PART_TLDS = {
    "edu.vn", "gov.vn", "com.vn", "org.vn", "net.vn", "int.vn", "ac.vn", "pro.vn", "info.vn", "health.vn",
    "co.uk", "org.uk", "ac.uk", "gov.uk", "co.jp", "ne.jp", "or.jp", "com.au", "edu.au", "gov.au",
    "com.sg", "edu.sg", "com.my", "co.kr", "com.br", "com.cn", "edu.cn",
}


def extract_registered_domain(domain: str) -> str:
    """
    Rút trích tên miền cấp hai (Registrable / Second-Level Domain) theo đúng yêu cầu F3 & NT2:
    'Trường subject là tên ứng dụng hoặc tên miền cấp hai, không phải URL đầy đủ.'
    Ví dụ:
      - 'www.sub.facebook.com' -> 'facebook.com'
      - 'portal.fit.hcmus.edu.vn' -> 'hcmus.edu.vn'
      - 'https://mail.google.com/mail/u/0' -> 'google.com'
    """
    if not domain:
        return ""
    cleaned = domain.strip().lower()
    if "://" in cleaned:
        cleaned = cleaned.split("://", 1)[1]
    cleaned = cleaned.split("/", 1)[0].split("?", 1)[0].split(":", 1)[0].rstrip(".")

    parts = [p for p in cleaned.split(".") if p]
    if len(parts) <= 2:
        return cleaned

    last_two = ".".join(parts[-2:])
    if last_two in MULTI_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


class PolicyRuleEngine:
    """
    Bộ máy kiểm tra chính sách DNS dựa trên cấu hình hiện hành.
    Hỗ trợ phân loại 6 nhóm, chính sách mặc định cho trẻ 6-11 tuổi,
    kiểm tra chữ ký toàn vẹn HMAC-SHA256 (F4) và chống vượt rào DoH.
    """

    def __init__(self, age_group: str = "6-11"):
        self.permanent_whitelist = list(PERMANENT_WHITELIST)
        self.categories = DEFAULT_CATEGORIES
        self.custom_blacklist: List[str] = []
        self.custom_whitelist: List[str] = []
        self.policy_version: int = 1
        self.policy_id: str = "policy_default_v1"

        # Trạng thái bật/tắt chặn của từng category (từ server đẩy về)
        # Mặc định bật chặn cho nội dung không phù hợp, cờ bạc và DoH
        self.active_categories: Dict[str, bool] = {
            "inappropriate": True,
            "adult": True,
            "gambling": True,
            "social": False,
            "games": False,
            "doh": True,
            "education": False,
            "entertainment": False,
        }
        self.safesearch_enabled = True
        self.age_group = age_group

    def apply_age_group_preset(self, age_group: str = "6-11") -> None:
        """
        Áp dụng chính sách mặc định theo độ tuổi (F2 BẮT BUỘC):
        - Nhóm 6-11 tuổi: Chặn Mạng xã hội, Trò chơi trực tuyến, Nội dung không phù hợp, Cờ bạc;
          Cho phép Giáo dục và Giải trí phù hợp lứa tuổi; Bật SafeSearch.
        - Nhóm 12-15 tuổi: Chặn Nội dung không phù hợp, Cờ bạc; Mạng xã hội & Trò chơi quản lý theo giờ.
        """
        self.age_group = age_group
        if age_group == "6-11":
            self.active_categories.update({
                "inappropriate": True,
                "adult": True,
                "gambling": True,
                "social": True,
                "games": True,
                "doh": True,
                "education": False,
                "entertainment": False,
            })
            self.safesearch_enabled = True
        else:
            self.active_categories.update({
                "inappropriate": True,
                "adult": True,
                "gambling": True,
                "social": False,
                "games": False,
                "doh": True,
                "education": False,
                "entertainment": False,
            })
            self.safesearch_enabled = True

    def get_all_classified_domains(self) -> List[Dict[str, str]]:
        """
        Xuất toàn bộ bảng phân loại tên miền (tối thiểu >= 200 mục theo yêu cầu F2).
        Mỗi mục gồm: domain, category, category_name.
        """
        seen = set()
        catalog: List[Dict[str, str]] = []
        primary_groups = ["education", "entertainment", "social", "games", "inappropriate", "gambling", "doh"]
        for cat_id in primary_groups:
            cat_info = self.categories.get(cat_id, {})
            for dom in cat_info.get("domains", []):
                clean_dom = dom.strip().lower().lstrip("*.")
                if clean_dom and clean_dom not in seen:
                    seen.add(clean_dom)
                    catalog.append({
                        "domain": clean_dom,
                        "category": cat_id,
                        "category_name": cat_info.get("name", cat_id),
                    })
        for dom in self.permanent_whitelist:
            clean_dom = dom.strip().lower().lstrip("*.")
            if clean_dom and clean_dom not in seen:
                seen.add(clean_dom)
                catalog.append({
                    "domain": clean_dom,
                    "category": "education",
                    "category_name": "Danh sách miễn chặn vĩnh viễn (NT6)",
                })
        return catalog

    def classify_domain(self, domain: str) -> str:
        """
        Phân loại một tên miền bất kỳ vào 1 trong 6 nhóm chuẩn của mục F2:
        'education', 'entertainment', 'social', 'games', 'inappropriate', 'unclassified'
        """
        domain_clean = domain.lower().strip().rstrip(".")
        for pattern in self.permanent_whitelist:
            if self._match_domain_pattern(domain_clean, pattern):
                return "education"

        for cat_id in ["education", "entertainment", "social", "games", "inappropriate", "gambling"]:
            for pattern in self.categories.get(cat_id, {}).get("domains", []):
                if self._match_domain_pattern(domain_clean, pattern):
                    return "inappropriate" if cat_id == "gambling" else cat_id

        return "unclassified"

    @staticmethod
    def compute_policy_hmac(policy_payload: dict, secret_key: str) -> str:
        """Tính chữ ký HMAC-SHA256 chuẩn hóa cho gói chính sách (F4)."""
        canonical_bytes = json.dumps(policy_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hmac.new(secret_key.encode("utf-8"), canonical_bytes, hashlib.sha256).hexdigest()

    def verify_and_update_policy(self, policy_payload: dict, signature: str, secret_key: str) -> bool:
        """
        Kiểm tra tính toàn vẹn chữ ký HMAC-SHA256 và số phiên bản của chính sách (F4 BẮT BUỘC):
        - Từ chối nếu chữ ký HMAC không khớp (chính sách bị sửa đổi trên đường truyền/cục bộ).
        - Từ chối nếu version nhỏ hơn version hiện hành (chống tấn công phát lại - rollback attack).
        """
        if not signature or not secret_key:
            return False

        expected_sig = self.compute_policy_hmac(policy_payload, secret_key)
        if not hmac.compare_digest(expected_sig, signature):
            return False

        new_version = int(policy_payload.get("version", 0))
        if new_version < self.policy_version:
            return False

        # Cập nhật chính sách sau khi xác thực thành công
        self.policy_version = new_version
        self.policy_id = str(policy_payload.get("policy_id", f"policy_v{new_version}"))
        if "safesearch_enabled" in policy_payload:
            self.safesearch_enabled = bool(policy_payload["safesearch_enabled"])
        if "active_categories" in policy_payload:
            self.apply_active_categories(policy_payload["active_categories"])
        if "custom_blacklist" in policy_payload:
            self.custom_blacklist = list(policy_payload["custom_blacklist"])
        if "custom_whitelist" in policy_payload:
            self.custom_whitelist = list(policy_payload["custom_whitelist"])
        return True

    def apply_active_categories(self, incoming: Any) -> None:
        """
        Nhận trạng thái bật/tắt nhóm lọc web từ chính sách. Server chỉ có nhóm "inappropriate"; "adult" (cùng danh sách)
        và "gambling" là khóa cũ chỉ agent có, mặc định bật. Trước đây phụ huynh tắt "Không phù hợp lứa tuổi" thì hai khóa
        này vẫn bật nên agent vẫn chặn y như cũ. Nay chúng đi theo "inappropriate" nếu chính sách không ghi riêng.
        """
        if not isinstance(incoming, dict):
            return
        self.active_categories.update(incoming)
        if "inappropriate" in incoming:
            for legacy_key in ("adult", "gambling"):
                if legacy_key not in incoming:
                    self.active_categories[legacy_key] = bool(incoming["inappropriate"])

    def _match_domain_pattern(self, domain: str, pattern: str) -> bool:
        """
        So khớp tên miền hỗ trợ cả tên miền gốc và toàn bộ tên miền con (F2 BẮT BUỘC):
        Ví dụ pattern 'facebook.com' hoặc '*.facebook.com' đều khớp với 'facebook.com' và 'm.facebook.com'.
        """
        domain = domain.lower().strip().rstrip(".")
        pattern = pattern.lower().strip().rstrip(".")

        if pattern.startswith("*."):
            base_pattern = pattern[2:]
            if domain == base_pattern or domain.endswith("." + base_pattern):
                return True
        else:
            if domain == pattern or domain.endswith("." + pattern):
                return True
        return fnmatch.fnmatch(domain, pattern)

    def _with_parent_reason(self, base: str, kind: str, key: str) -> str:
        """NT4: kèm lời phụ huynh tự viết cho tên miền / nhóm này (nếu có)."""
        note = str((getattr(self, "block_reasons", None) or {}).get(kind, {}).get(key, "")).strip()
        return f"{base} Lời nhắn của Bố/Mẹ: {note}" if note else base

    def evaluate_domain(self, domain: str) -> Tuple[str, Optional[str], Optional[str]]:
        """
        Đánh giá một tên miền theo thứ tự ưu tiên:
        Returns:
            (status, target_ip, reason)
            - status: "WHITELIST", "SAFESEARCH", "BLOCKED", "ALLOW"
            - target_ip: IP cần trả về nếu can thiệp (SafeSearch VIP hoặc 127.0.0.1), None nếu forward bình thường
            - reason: Lý do giải thích rõ ràng và ai đặt quy tắc (theo chuẩn NT4)
        """
        domain_clean = domain.lower().strip().rstrip(".")

        # Ưu tiên 1: NT6 - Danh sách miễn chặn vĩnh viễn (Bypass Whitelist)
        for pattern in self.permanent_whitelist:
            if self._match_domain_pattern(domain_clean, pattern):
                return ("WHITELIST", None, "Trang thuộc danh mục giáo dục & cứu hộ khẩn cấp (Miễn chặn vĩnh viễn - NT6)")

        # Ưu tiên 1b: Danh sách cho phép riêng của phụ huynh
        for pattern in self.custom_whitelist:
            if self._match_domain_pattern(domain_clean, pattern):
                return ("WHITELIST", None, "Trang được Phụ huynh cho phép truy cập")

        # Ưu tiên 2: SafeSearch & YouTube Restricted Mode.
        # CHỈ khớp CHÍNH XÁC tên miền của công cụ tìm kiếm / trình phát (không khớp tên miền con), vì ép VIP cho
        # mọi *.google.com sẽ làm hỏng Gmail, Classroom, Docs, Drive... (vi phạm NT6 / 0 dương tính giả).
        if self.safesearch_enabled:
            if domain_clean in SAFESEARCH_MAP["google_domains"]:
                return ("SAFESEARCH", SAFESEARCH_MAP["google_vip"], "Google SafeSearch Enforced")

            if domain_clean in SAFESEARCH_MAP["youtube_domains"]:
                return ("SAFESEARCH", SAFESEARCH_MAP["youtube_vip"], "YouTube Restricted Mode Enforced")

            if domain_clean in SAFESEARCH_MAP["bing_domains"]:
                return ("SAFESEARCH", SAFESEARCH_MAP["bing_vip"], "Bing Strict Mode Enforced")

            if domain_clean in SAFESEARCH_MAP["duckduckgo_domains"]:
                return ("SAFESEARCH", SAFESEARCH_MAP["duckduckgo_vip"], "DuckDuckGo SafeSearch Enforced")

        # Ưu tiên 3: Chặn Canary Domain của DoH để trình duyệt tự tắt DoH
        if self.active_categories.get("doh", True):
            for canary in DOH_CANARY_DOMAINS:
                if self._match_domain_pattern(domain_clean, canary):
                    return ("BLOCKED", "127.0.0.1", "Chặn Canary DNS-over-HTTPS để duy trì bộ lọc DNS an toàn")

        # Ưu tiên 4: Danh sách chặn tùy chỉnh của phụ huynh
        for pattern in self.custom_blacklist:
            if self._match_domain_pattern(domain_clean, pattern):
                return ("BLOCKED", "127.0.0.1", self._with_parent_reason(
                    "Trang nằm trong danh sách hạn chế riêng do Phụ huynh thiết lập.", "domains", pattern))

        # Ưu tiên 4b (NC-6): giờ tập trung -> chặn thêm giải trí / mạng xã hội / trò chơi (NT6 và whitelist đã được xét ở trên)
        focus = getattr(self, "focus", None)
        if focus is not None and focus.is_active():
            for cat_id in FOCUS_BLOCK_CATEGORIES:
                cat_info = self.categories.get(cat_id)
                if not cat_info:
                    continue
                for pattern in cat_info["domains"]:
                    if self._match_domain_pattern(domain_clean, pattern):
                        return ("BLOCKED", "127.0.0.1", focus.describe_reason())

        # Ưu tiên 5: Blacklist theo danh mục đang kích hoạt
        for cat_id, is_active in self.active_categories.items():
            if not is_active:
                continue
            cat_info = self.categories.get(cat_id)
            if not cat_info:
                continue
            for pattern in cat_info["domains"]:
                if self._match_domain_pattern(domain_clean, pattern):
                    return (
                        "BLOCKED",
                        "127.0.0.1",
                        self._with_parent_reason(
                            f"Thuộc danh mục '{cat_info['name']}' do Phụ huynh thiết lập.", "categories", cat_id)
                    )

        # Mặc định: Cho phép truy cập bình thường
        return ("ALLOW", None, "Cho phép")
