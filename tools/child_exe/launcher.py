"""
Điểm khởi chạy cho bản đóng gói OGK-GocCuaCon.exe (chỉ giao diện trẻ; agent vẫn phải chạy riêng).

Không sửa mã trong agent/: chỉ thay cách tìm ipc.json, vì sau khi đóng gói `__file__` không còn trỏ vào thư mục dự án.
"""
import os
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    _TRAY = Path(__file__).resolve().parents[2] / "agent" / "tray_ui"
    sys.path[:0] = [str(_TRAY), str(_TRAY / "Desktop_ui")]

import child_view  # noqa: E402


def find_ipc_file() -> str:
    """Được gọi lại mỗi lần giao diện nối agent, nên mở exe trước hay sau agent đều được."""
    explicit = os.getenv("OGK_IPC_FILE")
    if explicit:
        return explicit
    data_dirs = []
    if os.getenv("OGK_AGENT_DATA_DIR"):
        data_dirs.append(Path(os.environ["OGK_AGENT_DATA_DIR"]))
    # Agent cài dạng dịch vụ
    data_dirs.append(Path(os.getenv("ProgramData", r"C:\ProgramData")) / "OpenGuardKids")
    # Agent chạy bằng lệnh từ thư mục dự án: exe đặt ở đâu đó bên trong dự án
    here = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()
    data_dirs += [parent / "agent" / "data" for parent in here.parents]

    files = [d / "public" / "ipc.json" for d in data_dirs]
    existing = [f for f in files if f.is_file()]
    # File mới ghi nhất là của agent vừa chạy (tránh file cũ còn sót lại)
    return str(max(existing, key=lambda f: f.stat().st_mtime) if existing else files[0])


child_view.default_ipc_file = find_ipc_file

from desktop_ui import run_desktop_app  # noqa: E402

if __name__ == "__main__":
    run_desktop_app()
