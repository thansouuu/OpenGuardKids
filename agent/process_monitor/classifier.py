"""
Module: classifier.py
Mục đích: Phân loại và kiểm soát ứng dụng theo danh sách cho phép/chặn,
          đối chiếu tên tiến trình (.exe) KÈM MÃ BĂM SHA-256 của tệp thực thi (Tuân thủ mục F2).
Tiêu chí nghiệm thu F2:
- Đổi tên notepad.exe thành game.exe (hoặc ngược lại) vẫn bị nhận diện đúng thông qua mã băm SHA-256.
- Tuân thủ NT2: Không lưu trữ tiêu đề cửa sổ.
"""

import hashlib
import os
from typing import Dict, List, Optional, Set, Tuple
try:
    from .models import AppCategory
except ImportError:
    from models import AppCategory


class AppClassifier:
    """Bộ phân loại và nhận diện ứng dụng kết hợp Tên tiến trình & Mã băm SHA-256 (F2)."""

    def __init__(self, custom_rules: Optional[Dict[str, AppCategory]] = None):
        # Bộ quy tắc tùy chỉnh do phụ huynh thiết lập theo tên file (ưu tiên cao)
        self.custom_rules: Dict[str, AppCategory] = {
            k.lower(): v for k, v in (custom_rules or {}).items()
        }

        # Bảng ánh xạ SHA-256 -> (canonical_process_name, AppCategory) (Ưu tiên cao nhất - F2)
        # Chống hành vi đổi tên file .exe (ví dụ đổi notepad.exe <-> game.exe)
        self.hash_rules: Dict[str, Tuple[str, AppCategory]] = {}

        # Danh sách ứng dụng bị chặn (theo tên tiến trình viết thường hoặc mã băm SHA-256)
        self.blocked_apps: Set[str] = set()
        self.blocked_hashes: Dict[str, str] = {}  # sha256 -> lý do / tên gốc

        # Bộ nhớ đệm (Cache) SHA-256 theo (exe_path, mtime, size) để không đọc đĩa lặp lại mỗi giây
        self._sha256_cache: Dict[Tuple[str, float, int], str] = {}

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

        # Danh mục tiến trình hệ thống (không tính thời gian giới hạn và không bao giờ chặn - NT6)
        self.default_system_apps: List[str] = [
            "explorer.exe", "taskmgr.exe", "dwm.exe", "shellexperiencehost.exe",
            "searchhost.exe", "lockapp.exe", "logonui.exe", "applicationframehost.exe",
            "systemsettings.exe", "cmd.exe", "powershell.exe", "windowsterminal.exe",
            "csrss.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe"
        ]

        # Từ khóa phân loại ngữ cảnh trong RAM (nếu được truyền vào, tuyệt đối không lưu trữ theo NT2)
        self.study_title_keywords: List[str] = [
            "classroom", "coursera", "udemy", "khan academy", "lms",
            "bài tập", "hcmus", "moodle", "stack overflow", "github", "wikipedia"
        ]

        self.entertainment_title_keywords: List[str] = [
            "youtube", "netflix", "tiktok", "anime", "roblox", "game",
            "twitch", "bilibili", "phim"
        ]

    def compute_file_sha256(self, exe_path: str) -> str:
        """
        Tính mã băm SHA-256 của tệp thực thi (.exe) có kèm bộ nhớ đệm (Cache) theo mtime & size.
        Trả về chuỗi rỗng nếu đường dẫn không tồn tại hoặc không có quyền đọc.
        """
        if not exe_path:
            return ""
        try:
            norm_path = os.path.normcase(os.path.abspath(exe_path))
            stat = os.stat(norm_path)
            cache_key = (norm_path, stat.st_mtime, stat.st_size)
            if cache_key in self._sha256_cache:
                return self._sha256_cache[cache_key]

            hasher = hashlib.sha256()
            with open(norm_path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    hasher.update(chunk)
            digest = hasher.hexdigest().lower()
            self._sha256_cache[cache_key] = digest
            return digest
        except (OSError, PermissionError, Exception):
            return ""

    def register_app_hash(
        self,
        sha256_hash: str,
        canonical_name: str,
        category: AppCategory,
        is_blocked: bool = False
    ) -> None:
        """
        Đăng ký mã băm SHA-256 cho một ứng dụng (F2 BẮT BUỘC).
        Giúp nhận diện đúng ứng dụng ngay cả khi người dùng đổi tên file thực thi.
        """
        clean_hash = sha256_hash.strip().lower()
        clean_name = canonical_name.strip().lower()
        if not clean_hash:
            return
        self.hash_rules[clean_hash] = (clean_name, category)
        if is_blocked:
            self.blocked_hashes[clean_hash] = clean_name
        else:
            self.blocked_hashes.pop(clean_hash, None)

    def register_executable_file(
        self,
        exe_path: str,
        canonical_name: Optional[str] = None,
        category: Optional[AppCategory] = None,
        is_blocked: bool = False
    ) -> str:
        """
        Tính SHA-256 trực tiếp từ đường dẫn tệp .exe và đăng ký vào cơ sở nhận diện.
        Trả về mã băm SHA-256 đã đăng ký.
        """
        digest = self.compute_file_sha256(exe_path)
        if not digest:
            return ""
        base_name = (canonical_name or os.path.basename(exe_path)).lower()
        resolved_cat = category or self.classify(base_name)
        self.register_app_hash(digest, base_name, resolved_cat, is_blocked=is_blocked)
        return digest

    def add_blocked_app(self, process_name: str, sha256_hash: Optional[str] = None) -> None:
        """Thêm ứng dụng vào danh sách chặn theo tên tiến trình và/hoặc mã băm SHA-256 (F2)."""
        pname = process_name.lower().strip()
        if pname and pname not in self.default_system_apps:
            self.blocked_apps.add(pname)
        if sha256_hash:
            self.blocked_hashes[sha256_hash.lower().strip()] = pname or "blocked_app.exe"

    def remove_blocked_app(self, process_name: str, sha256_hash: Optional[str] = None) -> None:
        """Gỡ ứng dụng khỏi danh sách chặn."""
        self.blocked_apps.discard(process_name.lower().strip())
        if sha256_hash:
            self.blocked_hashes.pop(sha256_hash.lower().strip(), None)

    def is_app_blocked(
        self,
        process_name: str,
        exe_path: Optional[str] = None,
        sha256_hash: Optional[str] = None
    ) -> Tuple[bool, str, str]:
        """
        Kiểm tra ứng dụng có nằm trong danh sách bị chặn hay không (F2):
        Đối chiếu mã băm SHA-256 trước, sau đó đối chiếu tên tiến trình.
        Returns:
            (is_blocked, canonical_name, reason)
        """
        pname = process_name.lower().strip()
        # Không bao giờ chặn tiến trình hệ thống (NT6)
        if pname in self.default_system_apps:
            return (False, pname, "")

        digest = (sha256_hash or "").lower().strip()
        if not digest and exe_path:
            digest = self.compute_file_sha256(exe_path)

        # 1. Đối chiếu SHA-256 trong danh sách bị chặn
        if digest and digest in self.blocked_hashes:
            orig_name = self.blocked_hashes[digest]
            return (
                True,
                orig_name,
                f"Tệp thực thi khớp mã băm SHA-256 của ứng dụng bị hạn chế '{orig_name}' (do Phụ huynh thiết lập)."
            )

        # 2. Nếu SHA-256 đã được định danh trong hash_rules, lấy tên chuẩn để kiểm tra
        if digest and digest in self.hash_rules:
            canonical_name, _ = self.hash_rules[digest]
            if canonical_name in self.blocked_apps:
                return (
                    True,
                    canonical_name,
                    f"Ứng dụng '{canonical_name}' (nhận diện qua SHA-256) nằm trong danh sách chặn của Phụ huynh."
                )
            # Nếu SHA-256 khẳng định đây là ứng dụng hợp lệ (VD: notepad.exe bị đổi tên thành game.exe),
            # không chặn nhầm theo tên giả!
            return (False, canonical_name, "")

        # 3. Đối chiếu theo tên tiến trình
        if pname in self.blocked_apps:
            return (
                True,
                pname,
                f"Ứng dụng '{pname}' nằm trong danh sách hạn chế do Phụ huynh thiết lập."
            )

        return (False, pname, "")

    def resolve_canonical_name(
        self,
        process_name: str,
        exe_path: Optional[str] = None,
        sha256_hash: Optional[str] = None
    ) -> str:
        """
        Xác định tên chuẩn (canonical name) của tiến trình dựa trên SHA-256 (nếu có).
        Ví dụ: Đổi tên 'notepad.exe' thành 'game.exe' -> trả về 'notepad.exe'.
        """
        digest = (sha256_hash or "").lower().strip()
        if not digest and exe_path:
            digest = self.compute_file_sha256(exe_path)
        if digest and digest in self.hash_rules:
            return self.hash_rules[digest][0]
        if digest and digest in self.blocked_hashes:
            return self.blocked_hashes[digest]
        return process_name.lower().strip()

    def set_custom_rule(self, process_name: str, category: AppCategory) -> None:
        """Cập nhật hoặc thêm quy tắc tùy biến của phụ huynh."""
        self.custom_rules[process_name.lower().strip()] = category

    def remove_custom_rule(self, process_name: str) -> None:
        """Xóa quy tắc tùy biến."""
        self.custom_rules.pop(process_name.lower().strip(), None)

    def classify(
        self,
        process_name: str,
        window_title: str = "",
        exe_path: Optional[str] = None,
        sha256_hash: Optional[str] = None
    ) -> AppCategory:
        """
        Phân loại ứng dụng theo độ ưu tiên (Tuân thủ mục F2):
        0. Mã băm SHA-256 của tệp thực thi (chống giả mạo/đổi tên file .exe).
        1. Quy tắc tùy biến của phụ huynh (Custom Rules).
        2. Tiến trình hệ thống (SYSTEM).
        3. Tên file thực thi rõ ràng (.exe: Games hoặc Study tools).
        4. Phân tích ngữ cảnh trong RAM (nếu có truyền window_title, tuyệt đối không lưu trữ).
        """
        # 0. Kiểm tra theo mã băm SHA-256 trước tiên (F2 BẮT BUỘC)
        digest = (sha256_hash or "").lower().strip()
        if not digest and exe_path:
            digest = self.compute_file_sha256(exe_path)
        if digest and digest in self.hash_rules:
            canonical_name, registered_cat = self.hash_rules[digest]
            if canonical_name in self.custom_rules:
                return self.custom_rules[canonical_name]
            return registered_cat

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

        # 5. Trường hợp trình duyệt web (chỉ phân loại trong RAM nếu được cung cấp ngữ cảnh)
        browser_exes = ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "browser.exe"]
        if pname in browser_exes and title:
            for kw in self.study_title_keywords:
                if kw in title:
                    return AppCategory.STUDY
            for kw in self.entertainment_title_keywords:
                if kw in title:
                    return AppCategory.ENTERTAINMENT
            return AppCategory.UNCLASSIFIED

        return AppCategory.UNCLASSIFIED
