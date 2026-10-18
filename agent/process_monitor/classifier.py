"""
Module: classifier.py
Mục đích: Phân loại ứng dụng vào các nhóm (Học tập, Giải trí, Hệ thống) dựa trên tên tiến trình (.exe) và tiêu đề cửa sổ.
"""

from typing import Dict, List, Optional
try:
    from .models import AppCategory
except ImportError:
    from models import AppCategory


class AppClassifier:
    """Bộ phân loại ứng dụng (Application Category Classifier)."""

    def __init__(self, custom_rules: Optional[Dict[str, AppCategory]] = None):
        # Bộ quy tắc tùy chỉnh do phụ huynh thiết lập (ưu tiên cao nhất)
        self.custom_rules: Dict[str, AppCategory] = {
            k.lower(): v for k, v in (custom_rules or {}).items()
        }

        # Danh mục mặc định các ứng dụng Học tập / Lập trình / Văn phòng
        self.default_study_apps: List[str] = [
            # Văn phòng & Soạn thảo
            "winword.exe", "excel.exe", "powerpnt.exe", "onenote.exe",
            "soffice.bin", "soffice.exe", "notepad.exe", "notepad++.exe",
            # Lập trình & IDE
            "code.exe", "devenv.exe", "pycharm64.exe", "idea64.exe",
            "clion64.exe", "sublime_text.exe", "rider64.exe",
            # Đọc tài liệu
            "acrord32.exe", "acrobat.exe", "sumatrapdf.exe", "foxitreader.exe",
            # Học trực tuyến
            "zoom.exe", "teams.exe", "skype.exe",
            # Công cụ học tập
            "calc.exe", "calculatorapp.exe", "geogebra.exe"
        ]

        # Danh mục mặc định các ứng dụng Trò chơi / Giải trí
        self.default_entertainment_apps: List[str] = [
            # Game Launchers & Platforms
            "steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe",
            "riotclientservices.exe", "battle.net.exe", "ea.exe", "gog_galaxy.exe",
            # Các tựa Game phổ biến của học sinh
            "leagueclient.exe", "league of legends.exe", "valorant.exe",
            "valorant-win64-shipping.exe", "robloxplayerbeta.exe", "minecraft.exe",
            "genshinimpact.exe", "honkaistarrail.exe", "cs2.exe", "dota2.exe",
            # Chat giải trí & Nhạc
            "discord.exe", "spotify.exe"
        ]

        # Danh mục tiến trình hệ thống (không tính thời gian giới hạn)
        self.default_system_apps: List[str] = [
            "explorer.exe", "taskmgr.exe", "dwm.exe", "shellexperiencehost.exe",
            "searchhost.exe", "lockapp.exe", "applicationframehost.exe",
            "systemsettings.exe", "cmd.exe", "powershell.exe", "windowsterminal.exe"
        ]

        # Từ khóa học tập trong tiêu đề trình duyệt (nếu dùng Chrome/Edge vào web học)
        self.study_title_keywords: List[str] = [
            "classroom", "coursera", "udemy", "khan academy", "lms",
            "bài tập", "hcmus", "moodle", "stack overflow", "github", "wikipedia"
        ]

        # Từ khóa giải trí trong tiêu đề trình duyệt
        self.entertainment_title_keywords: List[str] = [
            "youtube", "netflix", "tiktok", "anime", "roblox", "game",
            "twitch", "bilibili", "phim"
        ]

    def set_custom_rule(self, process_name: str, category: AppCategory) -> None:
        """Cập nhật hoặc thêm quy tắc tùy biến của phụ huynh."""
        self.custom_rules[process_name.lower().strip()] = category

    def remove_custom_rule(self, process_name: str) -> None:
        """Xóa quy tắc tùy biến."""
        self.custom_rules.pop(process_name.lower().strip(), None)

    def classify(self, process_name: str, window_title: str = "") -> AppCategory:
        """
        Phân loại ứng dụng theo độ ưu tiên:
        1. Quy tắc tùy biến của phụ huynh (Custom Rules).
        2. Tiến trình hệ thống (SYSTEM).
        3. Tên file thực thi rõ ràng (.exe: Games hoặc Study tools).
        4. Phân tích tiêu đề cửa sổ (cho trình duyệt web như Chrome, Edge, Firefox).
        """
        pname = process_name.lower().strip()
        title = window_title.lower().strip()

        # 1. Kiểm tra quy tắc phụ huynh cấu hình
        if pname in self.custom_rules:
            return self.custom_rules[pname]

        # 2. Tiến trình hệ thống
        if pname in self.default_system_apps:
            return AppCategory.SYSTEM

        # 3. Tiến trình Game / Giải trí trực tiếp
        if pname in self.default_entertainment_apps:
            return AppCategory.ENTERTAINMENT

        # 4. Tiến trình Học tập / Công cụ trực tiếp
        if pname in self.default_study_apps:
            return AppCategory.STUDY

        # 5. Trường hợp đặc biệt: Trình duyệt web (Chrome, Edge, Firefox, Brave, CocCoc)
        # Vì trình duyệt có thể dùng để học bài hoặc xem YouTube giải trí
        browser_exes = ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "browser.exe"]
        if pname in browser_exes:
            for kw in self.study_title_keywords:
                if kw in title:
                    return AppCategory.STUDY
            for kw in self.entertainment_title_keywords:
                if kw in title:
                    return AppCategory.ENTERTAINMENT
            return AppCategory.UNCLASSIFIED

        return AppCategory.UNCLASSIFIED
