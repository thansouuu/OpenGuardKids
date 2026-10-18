"""
Module: rules.py
Mục đích: Định nghĩa và kiểm tra các luật lọc tên miền (DNS Rules)
Tuân thủ tuyệt đối các nguyên tắc:
- NT4: Mọi hành động phải giải thích được
- NT6: Danh sách an toàn miễn chặn vĩnh viễn (Bypass Whitelist)
"""

import fnmatch
from typing import Optional, Tuple

# 1. DANH SÁCH MIỄN CHẶN VĨNH VIỄN (NT6: Whitelist bất khả xâm phạm)
# Bất kể phụ huynh cấu hình thế nào, các domain này luôn được phép phân giải.
PERMANENT_WHITELIST = [
    # Cứu hộ, bảo vệ trẻ em
    "111.vn",
    "tongdai111.vn",
    "treem.gov.vn",
    "chinhphu.vn",
    "bocongan.gov.vn",
    # Cổng giáo dục học đường
    "*.edu.vn",
    "*.moet.gov.vn",
    "*.hcmus.edu.vn",
    "k12online.vn",
    "shub.edu.vn",
    "olm.vn",
    "vietjack.com",
    # Hạ tầng thiết yếu
    "time.windows.com",
    "*.microsoft.com",
]

# 2. BẢN ĐỒ SAFESEARCH & YOUTUBE RESTRICTED MODE
# Ép buộc các công cụ tìm kiếm trả về nội dung đã lọc an toàn
# Sử dụng VIP (Virtual IP) chính thức của Google, Microsoft
SAFESEARCH_MAP = {
    # Google SafeSearch VIP IP: 216.239.38.120 (forcesafesearch.google.com)
    "google_domains": [
        "google.com", "www.google.com", "google.com.vn", "www.google.com.vn",
        "google.co.uk", "google.fr", "google.de", "google.jp"
    ],
    "google_vip": "216.239.38.120",

    # YouTube Restricted Mode VIP IP: 216.239.38.119 (restrict.youtube.com)
    "youtube_domains": [
        "youtube.com", "www.youtube.com", "m.youtube.com", 
        "youtubei.googleapis.com", "youtube-nocookie.com"
    ],
    "youtube_vip": "216.239.38.119",

    # Bing Strict SafeSearch VIP IP: 204.79.197.220 (strict.bing.com)
    "bing_domains": [
        "bing.com", "www.bing.com"
    ],
    "bing_vip": "204.79.197.220"
}

# 3. DANH MỤC CHẶN MẶC ĐỊNH (Blacklist theo Category)
# Phụ huynh có thể tùy chỉnh bật/tắt từng danh mục từ Dashboard
DEFAULT_CATEGORIES = {
    "adult": {
        "name": "Nội dung người lớn & Nhạy cảm",
        "description": "Các trang web có nội dung không phù hợp với lứa tuổi của trẻ.",
        "domains": [
            "pornhub.com", "*.pornhub.com",
            "xvideos.com", "*.xvideos.com",
            "xnxx.com", "*.xnxx.com",
            "onlyfans.com", "*.onlyfans.com"
        ]
    },
    "gambling": {
        "name": "Cờ bạc & Cá cược",
        "description": "Các trang web cá độ, casino trực tuyến nguy cơ lừa đảo cao.",
        "domains": [
            "bet88.com", "*.bet88.com",
            "fun88.com", "*.fun88.com",
            "w88.com", "*.w88.com",
            "kubet.com", "*.kubet.com"
        ]
    },
    "social": {
        "name": "Mạng xã hội & Video ngắn",
        "description": "Các mạng xã hội gây xao nhãng việc học tập trong giờ quy định.",
        "domains": [
            "tiktok.com", "*.tiktok.com",
            "facebook.com", "*.facebook.com",
            "instagram.com", "*.instagram.com",
            "twitter.com", "x.com", "*.x.com"
        ]
    },
    "games": {
        "name": "Trò chơi trực tuyến",
        "description": "Các nền tảng web game giải trí.",
        "domains": [
            "roblox.com", "*.roblox.com",
            "poki.com", "*.poki.com",
            "y8.com", "*.y8.com"
        ]
    }
}


class PolicyRuleEngine:
    """Bộ máy kiểm tra chính sách DNS dựa trên cấu hình hiện hành."""

    def __init__(self):
        self.permanent_whitelist = list(PERMANENT_WHITELIST)
        self.categories = DEFAULT_CATEGORIES
        # Trạng thái bật/tắt của từng category (từ server đẩy về)
        self.active_categories = {"adult": True, "gambling": True, "social": False, "games": False}
        self.safesearch_enabled = True

    def _match_domain_pattern(self, domain: str, pattern: str) -> bool:
        """So khớp tên miền hỗ trợ Wildcard (*.example.com và example.com)."""
        domain = domain.lower().rstrip(".")
        pattern = pattern.lower().rstrip(".")

        if pattern.startswith("*."):
            base_pattern = pattern[2:]
            if domain == base_pattern or domain.endswith("." + base_pattern):
                return True
        return fnmatch.fnmatch(domain, pattern)

    def evaluate_domain(self, domain: str) -> Tuple[str, Optional[str], Optional[str]]:
        """
        Đánh giá một tên miền theo thứ tự ưu tiên:
        Returns:
            (status, target_ip, reason)
            - status: "WHITELIST", "SAFESEARCH", "BLOCKED", "ALLOW"
            - target_ip: IP cần trả về nếu can thiệp (SafeSearch VIP hoặc 127.0.0.1), None nếu forward bình thường
            - reason: Lý do giải thích (theo chuẩn NT4)
        """
        domain_clean = domain.lower().rstrip(".")

        # Ưu tiên 1: NT6 - Danh sách miễn chặn vĩnh viễn (Bypass Whitelist)
        for pattern in self.permanent_whitelist:
            if self._match_domain_pattern(domain_clean, pattern):
                return ("WHITELIST", None, "Trang thuộc danh mục giáo dục & cứu hộ khẩn cấp")

        # Ưu tiên 2: SafeSearch & YouTube Restricted Mode
        if self.safesearch_enabled:
            for g_dom in SAFESEARCH_MAP["google_domains"]:
                if domain_clean == g_dom or domain_clean.endswith("." + g_dom):
                    return ("SAFESEARCH", SAFESEARCH_MAP["google_vip"], "Google SafeSearch Enforced")

            for y_dom in SAFESEARCH_MAP["youtube_domains"]:
                if domain_clean == y_dom or domain_clean.endswith("." + y_dom):
                    return ("SAFESEARCH", SAFESEARCH_MAP["youtube_vip"], "YouTube Restricted Mode Enforced")

            for b_dom in SAFESEARCH_MAP["bing_domains"]:
                if domain_clean == b_dom or domain_clean.endswith("." + b_dom):
                    return ("SAFESEARCH", SAFESEARCH_MAP["bing_vip"], "Bing Strict Mode Enforced")

        # Ưu tiên 3: Blacklist theo danh mục đang kích hoạt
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
                        f"Thuộc danh mục '{cat_info['name']}' do Phụ huynh thiết lập."
                    )

        # Mặc định: Cho phép truy cập bình thường
        return ("ALLOW", None, "Cho phép")
