"""
Module: local_cache/acl.py
Mục đích: Phân quyền thư mục dữ liệu agent bằng icacls: chỉ SYSTEM/Administrators được ghi (Mục 2.2 và F5).
"""

import logging
import os
import subprocess
import sys
from typing import Optional

logger = logging.getLogger("ogk.agent.cache")


def enforce_directory_acl_windows(dir_path: str, strict: bool = False, public_subdir: Optional[str] = None) -> bool:
    """
    Mục 2.2 & F5: 'Thư mục cấu hình của agent đặt ACL chỉ SYSTEM và Administrators được ghi.'

    - strict=False (mặc định, an toàn cho dev/test): chỉ CẤP quyền đầy đủ cho SYSTEM và Administrators, KHÔNG gỡ
      quyền kế thừa (người dùng hiện tại vẫn truy cập được thư mục tạm).
    - strict=True (service): gỡ kế thừa (/inheritance:r) và đệ quy (/T) để nhóm Users KHÔNG còn quyền ghi, rồi
      chỉ cấp Full cho SYSTEM + Administrators. `public_subdir` (nếu có) được cấp thêm Users:ReadExecute để tiến
      trình tray của trẻ đọc `ipc.json`, còn CSDL và khóa mã hóa nằm ngoài tầm đọc/ghi của trẻ (AG-18).

    Dùng SID (*S-1-5-18 SYSTEM, *S-1-5-32-544 Administrators, *S-1-5-32-545 Users) thay vì tên nhóm để chạy đúng
    trên Windows đã Việt hóa/bản địa hóa.
    """
    os.makedirs(dir_path, exist_ok=True)
    if public_subdir:
        os.makedirs(public_subdir, exist_ok=True)
    if sys.platform != "win32":
        return True
    commands = [
        ["icacls", dir_path]
        + (["/inheritance:r", "/T"] if strict else [])
        + ["/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"]
    ]
    if strict and public_subdir:
        commands.append(["icacls", public_subdir, "/grant:r", "*S-1-5-32-545:(OI)(CI)RX"])
    ok = True
    for cmd in commands:
        try:
            # errors="replace": icacls in đường dẫn theo bảng mã ANSI (VD "giáo trình"); với PYTHONUTF8=1 sẽ lỗi giải mã
            res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=15)
            ok = ok and res.returncode == 0
        except Exception:
            logger.exception("icacls thất bại: %s", cmd)
            ok = False
    return ok


# ==============================================================================
# 3. KHO DỮ LIỆU CỤC BỘ SQLITE WAL MODE (MỤC 2.2, 2.3, F3, F4, F5)
# ==============================================================================
