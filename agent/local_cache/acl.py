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
    - strict=True (service): gỡ kế thừa (/inheritance:r) trên CHÍNH THƯ MỤC và chỉ cấp Full cho SYSTEM +
      Administrators, rồi cho mọi tệp bên trong kế thừa lại (/reset /T). KHÔNG gộp /inheritance:r với /T: ACE (OI)(CI)
      không áp được lên tệp, nên mỗi tệp còn ACL rỗng và chính agent cũng không mở được CSDL. `public_subdir` (nếu có) được cấp thêm Users:ReadExecute để tiến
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
        + (["/inheritance:r"] if strict else [])
        + ["/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"]
    ]
    # `*` trên thư mục rỗng làm icacls báo lỗi nên chỉ reset khi có nội dung
    if strict and os.listdir(dir_path):
        commands.append(["icacls", os.path.join(dir_path, "*"), "/reset", "/T", "/C", "/Q"])
    if strict and public_subdir:
        commands.append(["icacls", public_subdir, "/grant:r", "*S-1-5-32-545:(OI)(CI)RX"])
    ok = True
    for cmd in commands:
        try:
            # errors="replace": icacls in đường dẫn theo bảng mã ANSI (VD "giáo trình"); với PYTHONUTF8=1 sẽ lỗi giải mã
            res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ok = ok and res.returncode == 0
        except Exception:
            logger.exception("icacls thất bại: %s", cmd)
            ok = False
    return ok


# ==============================================================================
# 3. KHO DỮ LIỆU CỤC BỘ SQLITE WAL MODE (MỤC 2.2, 2.3, F3, F4, F5)
# ==============================================================================
