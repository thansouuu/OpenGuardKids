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
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
try:
    from .models import AppCategory
except ImportError:
    from models import AppCategory

# Nhóm KHÔNG bị trừ vào hạn mức: xếp vào đây theo tên thì phải kiểm tên có đáng tin không (chống đổi tên tệp)
_PRIVILEGED_CATEGORIES = frozenset({AppCategory.STUDY, AppCategory.EDUCATION, AppCategory.SYSTEM})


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

        # Phần do CHÍNH SÁCH của phụ huynh đặt (để gỡ đúng phần này khi phụ huynh xóa / đổi quy tắc)
        self._policy_blocked_apps: Set[str] = set()
        # tên tiến trình -> nhóm có sẵn trước khi chính sách ghi đè (None = trước đó không có quy tắc tùy biến)
        self._policy_categories: Dict[str, Optional[AppCategory]] = {}
        self._policy_hashes: Set[str] = set()

        # Bộ nhớ đệm (Cache) SHA-256 theo (exe_path, mtime, size) để không đọc đĩa lặp lại mỗi giây
        self._sha256_cache: Dict[Tuple[str, float, int], str] = {}

        # Mã băm agent TỰ GHI NHỚ khi luật chỉ có tên khớp (sha256 -> tên bị chặn). Chỉ có hiệu lực khi tên đó
        # vẫn còn trong danh sách chặn, nên phụ huynh gỡ luật thì mã băm cũng hết tác dụng. Chống đổi tên tệp.
        self.learned_block_hashes: Dict[str, str] = {}
        self.on_hash_learned: Optional[Callable[[Dict[str, str]], None]] = None  # orchestrator lưu xuống CSDL
        self._system_root = os.path.normcase(os.path.abspath(os.environ.get("SystemRoot", r"C:\Windows")))
        # Thư mục tài khoản thường KHÔNG ghi được: tệp ở đây không thể là trò chơi trẻ tự chép vào rồi đổi tên.
        self._protected_dirs = tuple(
            os.path.normcase(os.path.abspath(d))
            for d in {
                self._system_root,
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                os.environ.get("ProgramW6432", r"C:\Program Files"),
            }
            if d
        )
        # (đường dẫn, mtime, kích thước) -> tên gốc ghi trong tệp (OriginalFilename / InternalName), None nếu không có
        self._version_name_cache: Dict[Tuple[str, float, int], Optional[Set[str]]] = {}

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
            # Giao diện của chính OpenGuard Kids: trẻ xem giờ / xin thêm giờ không bị trừ giờ
            "ogk-goccuacon.exe", "ogk-agent.exe",
            "explorer.exe", "taskmgr.exe", "dwm.exe", "shellexperiencehost.exe",
            "searchhost.exe", "lockapp.exe", "logonui.exe", "applicationframehost.exe",
            "systemsettings.exe", "cmd.exe", "powershell.exe", "windowsterminal.exe",
            "csrss.exe", "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe"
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

    def replace_policy_rules(self, rules: Any) -> None:
        """
        Áp dụng LẠI toàn bộ quy tắc ứng dụng của chính sách mới nhất (F2): gỡ sạch những gì chính sách trước đã đặt rồi
        đặt theo danh sách hiện tại. Nhờ vậy phụ huynh XÓA một quy tắc chặn, hoặc đổi nó sang "cho phép", thì ứng dụng được
        mở chặn ngay (trước đây agent chỉ thêm quy tắc mà không bao giờ gỡ, nên chặn kẹt cho tới khi khởi động lại).
        """
        for name in self._policy_blocked_apps:
            self.blocked_apps.discard(name)
        for digest in self._policy_hashes:
            self.blocked_hashes.pop(digest, None)
            self.hash_rules.pop(digest, None)
        for name, previous in self._policy_categories.items():
            if previous is None:
                self.custom_rules.pop(name, None)
            else:
                self.custom_rules[name] = previous
        self._policy_blocked_apps = set()
        self._policy_hashes = set()
        self._policy_categories = {}
        self._policy_reasons = {}

        for rule in rules or []:
            if not isinstance(rule, dict):
                continue
            pname = str(rule.get("process_name", "")).lower().strip()
            digest = str(rule.get("sha256", "")).lower().strip()
            is_blocked = str(rule.get("action", "BLOCK")).upper() == "BLOCK"
            category = AppCategory.__members__.get(str(rule.get("category", "GAMES")).upper(), AppCategory.ENTERTAINMENT)
            # "Giới hạn theo giờ giải trí" thì phải thuộc nhóm bị trừ giờ, kể cả khi nhóm chọn là Học tập
            if str(rule.get("action", "")).upper() == "TIME_LIMIT" and category in (
                AppCategory.STUDY, AppCategory.EDUCATION, AppCategory.SYSTEM
            ):
                category = AppCategory.ENTERTAINMENT
            # Nhóm phụ huynh chọn có hiệu lực theo TÊN tiến trình, không cần mã băm (ngân sách theo nhóm, F1).
            # Tiến trình hệ thống giữ nguyên (NT6).
            if pname and pname not in self.default_system_apps:
                if pname not in self._policy_categories:
                    self._policy_categories[pname] = self.custom_rules.get(pname)
                self.custom_rules[pname] = category
            if digest and len(digest) == 64:
                self.register_app_hash(digest, pname or "app.exe", category, is_blocked=is_blocked)
                self._policy_hashes.add(digest)
            if is_blocked and pname and pname not in self.default_system_apps:
                self.blocked_apps.add(pname)
                self._policy_blocked_apps.add(pname)
                note = str(rule.get("reason", "")).strip()
                if note:
                    self._policy_reasons[pname] = note

    # Giới hạn số mã băm tự ghi nhớ (mỗi bản cập nhật của ứng dụng bị chặn sinh một mã mới)
    MAX_LEARNED_HASHES = 500

    def _is_windows_binary(self, exe_path: Optional[str]) -> bool:
        if not exe_path:
            return False
        try:
            path = os.path.normcase(os.path.abspath(exe_path))
        except (TypeError, ValueError):
            return False
        return path == self._system_root or path.startswith(self._system_root + os.sep)

    def _in_protected_dir(self, exe_path: Optional[str]) -> bool:
        if not exe_path:
            return False
        try:
            path = os.path.normcase(os.path.abspath(exe_path))
        except (TypeError, ValueError):
            return False
        return any(path.startswith(d + os.sep) for d in self._protected_dirs)

    @staticmethod
    def _stem(name: str) -> str:
        name = name.strip().lower()
        if name.endswith(".mui"):
            name = name[:-4]
        for ext in (".exe", ".bin"):
            if name.endswith(ext):
                return name[: -len(ext)]
        return name

    def _version_names(self, exe_path: str) -> Optional[Set[str]]:
        """Tên gốc ghi trong tài nguyên phiên bản của tệp .exe (không đổi khi trẻ đổi tên tệp). None nếu không đọc được."""
        try:
            norm_path = os.path.normcase(os.path.abspath(exe_path))
            stat = os.stat(norm_path)
        except (OSError, TypeError, ValueError):
            return None
        key = (norm_path, stat.st_mtime, stat.st_size)
        if key in self._version_name_cache:
            return self._version_name_cache[key]
        names: Optional[Set[str]] = None
        try:
            import win32api

            lang, codepage = win32api.GetFileVersionInfo(norm_path, "\\VarFileInfo\\Translation")[0]
            found = set()
            for field in ("OriginalFilename", "InternalName"):
                try:
                    value = win32api.GetFileVersionInfo(norm_path, f"\\StringFileInfo\\{lang:04x}{codepage:04x}\\{field}")
                except Exception:
                    value = None
                if value:
                    found.add(self._stem(str(value)))
            names = found or None
        except Exception:
            names = None
        self._version_name_cache[key] = names
        return names

    def _is_real_system_app(self, exe_path: Optional[str]) -> bool:
        """Tiến trình hệ thống thật luôn nằm trong thư mục được bảo vệ; không biết đường dẫn thì giữ cách cũ (tin tên)."""
        return not exe_path or self._in_protected_dir(exe_path)

    def is_trusted_by_name(self, process_name: str, exe_path: Optional[str]) -> bool:
        """
        Tên tiến trình có đáng tin để xếp vào nhóm ĐƯỢC ƯU ĐÃI (hệ thống / học tập) không.
        Trẻ có thể chép một trò chơi vào thư mục của mình rồi đổi tên thành `code.exe` hay `svchost.exe`. Tin tên khi:
        - không biết đường dẫn (không kiểm được), hoặc
        - tệp nằm trong thư mục tài khoản thường không ghi được (Windows, Program Files), hoặc
        - tên gốc ghi trong chính tệp (OriginalFilename / InternalName) trùng với tên tiến trình.
        """
        if not exe_path:
            return True
        if self._in_protected_dir(exe_path):
            return True
        names = self._version_names(exe_path)
        return bool(names) and self._stem(process_name) in names

    def load_learned_hashes(self, mapping: Any) -> None:
        """Nạp lại các mã băm đã tự ghi nhớ (từ CSDL cục bộ) khi agent khởi động."""
        if not isinstance(mapping, dict):
            return
        for digest, pname in mapping.items():
            d, n = str(digest).lower().strip(), str(pname).lower().strip()
            if len(d) == 64 and n:
                self.learned_block_hashes[d] = n

    def _learn_blocked_hash(self, digest: str, pname: str) -> None:
        if self.learned_block_hashes.get(digest) == pname:
            return
        if len(self.learned_block_hashes) >= self.MAX_LEARNED_HASHES:
            self.learned_block_hashes.pop(next(iter(self.learned_block_hashes)))  # bỏ mục cũ nhất
        self.learned_block_hashes[digest] = pname
        if self.on_hash_learned:
            try:
                self.on_hash_learned(dict(self.learned_block_hashes))
            except Exception:  # noqa: BLE001 - lưu thất bại không được làm hỏng việc chặn
                pass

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
        digest = (sha256_hash or "").lower().strip()
        if not digest and exe_path:
            digest = self.compute_file_sha256(exe_path)

        # 1. Đối chiếu SHA-256 trong danh sách bị chặn. Làm TRƯỚC khi miễn trừ tiến trình hệ thống: trước đây trò chơi
        # bị chặn theo mã băm chỉ cần đổi tên thành svchost.exe / explorer.exe là thoát.
        if digest and digest in self.blocked_hashes:
            orig_name = self.blocked_hashes[digest]
            return (
                True,
                orig_name,
                f"Tệp thực thi khớp mã băm SHA-256 của ứng dụng bị hạn chế '{orig_name}' (do Phụ huynh thiết lập)."
            )

        # Không bao giờ chặn tiến trình hệ thống THẬT (NT6); tên hệ thống ở thư mục trẻ ghi được thì không được miễn
        if pname in self.default_system_apps and self._is_real_system_app(exe_path):
            return (False, pname, "")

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

        windows_binary = self._is_windows_binary(exe_path)

        # 2b. Mã băm agent đã tự ghi nhớ từ một luật chỉ có tên: tệp bị đổi tên vẫn bị chặn
        learned_name = self.learned_block_hashes.get(digest) if digest else None
        if learned_name and learned_name in self.blocked_apps and not windows_binary:
            return (
                True,
                learned_name,
                f"Tệp thực thi khớp mã băm của ứng dụng bị hạn chế '{learned_name}' (đã đổi tên tệp; do Phụ huynh thiết lập)."
            )

        # 3. Đối chiếu theo tên tiến trình
        if pname in self.blocked_apps:
            # Luật chỉ có tên: ghi nhớ mã băm của tệp này để đổi tên sau đó vẫn bị chặn
            if digest and not windows_binary:
                self._learn_blocked_hash(digest, pname)
            return (
                True,
                pname,
                f"Ứng dụng '{pname}' nằm trong danh sách hạn chế do Phụ huynh thiết lập."
            )

        return (False, pname, "")

    def parent_reason(self, name: str) -> str:
        """Lời phụ huynh ghi trong quy tắc chặn ứng dụng ('' nếu không có)."""
        return getattr(self, "_policy_reasons", {}).get(str(name).lower().strip(), "")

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
        (window_title được giữ trong chữ ký hàm để tương thích nhưng BỊ BỎ QUA - NT2: không dùng tiêu đề cửa sổ.)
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

        # 1. Kiểm tra quy tắc phụ huynh cấu hình. Quy tắc theo TÊN xếp vào nhóm không bị trừ giờ (học tập / hệ thống)
        # chỉ áp dụng khi tên đáng tin: nếu không, trò chơi đổi tên thành `code.exe` sẽ ăn theo quy tắc mặc định
        # "code.exe = học tập" và không bị trừ giờ.
        if pname in self.custom_rules:
            rule_category = self.custom_rules[pname]
            if rule_category not in _PRIVILEGED_CATEGORIES or self.is_trusted_by_name(pname, exe_path):
                return rule_category
            return AppCategory.UNCLASSIFIED

        # 2. Tiến trình hệ thống (chỉ khi thật sự là tệp của Windows / Program Files)
        if pname in self.default_system_apps:
            return AppCategory.SYSTEM if self._is_real_system_app(exe_path) else AppCategory.UNCLASSIFIED

        # 3. Tiến trình Game / Giải trí trực tiếp
        if pname in self.default_entertainment_apps:
            return AppCategory.ENTERTAINMENT

        # 4. Tiến trình Học tập / Công cụ trực tiếp (tên phải đáng tin, xem is_trusted_by_name)
        if pname in self.default_study_apps:
            return AppCategory.STUDY if self.is_trusted_by_name(pname, exe_path) else AppCategory.UNCLASSIFIED

        # Trình duyệt và ứng dụng chưa gán nhãn -> UNCLASSIFIED. Không phân loại theo tiêu đề cửa sổ (NT2);
        # thời gian dùng vẫn được tính vào hạn mức ngày (xem QUOTA_CATEGORIES trong manager.py).
        return AppCategory.UNCLASSIFIED
