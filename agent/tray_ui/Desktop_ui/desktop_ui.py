# File: agent/tray_ui/Desktop_ui/desktop_ui.py
"""
Điểm khởi chạy giao diện máy con (cửa sổ chính + ô nhỏ + biểu tượng khay).

Giao diện nối với OGK-Agent THẬT đang chạy: đọc cổng + token IPC từ `<data_dir>\\public\\ipc.json` (xem `child_view.py`).
KHÔNG dựng máy chủ IPC giả, KHÔNG dùng dữ liệu mẫu. Nếu agent chưa chạy, giao diện hiện thông báo rõ ràng và tự nối lại.

Chạy (từ thư mục agent, agent phải đang chạy):  python -m tray_ui.Desktop_ui.desktop_ui
"""
import os
import sys
import tempfile
from pathlib import Path
from typing import Optional

_WV2_DIR = os.path.join(tempfile.gettempdir(), f"ogk_wv2_{os.getpid()}")
os.makedirs(_WV2_DIR, exist_ok=True)
os.environ["WEBVIEW2_USER_DATA_FOLDER"] = _WV2_DIR

import webview

# Tự động thêm cả thư mục Desktop_ui và thư mục cha tray_ui vào sys.path
_CURRENT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _CURRENT_DIR.parent
for _p in (str(_CURRENT_DIR), str(_PARENT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agent_controller import DesktopAgentController, TrayBridgeAPI
from main_desktop_view import build_pywebview_html
from mini_tray_view import build_mini_tray_pywebview_html
from window_manager import (
    MAIN_WINDOW_TITLE,
    MINI_WINDOW_TITLE,
    get_top_left_position,
    open_or_focus_desktop_ui,
    register_main_window,
    register_mini_window,
    return_to_mini_tray,
    start_notification_watcher,
    start_optional_windows_tray_icon,
)


def run_desktop_app(ipc_file: Optional[str] = None) -> None:
    """Mở giao diện máy con và biểu tượng khay, nối với agent đang chạy qua IPC."""
    # Controller cho giao diện chính và Bridge cho ô nhỏ (không dựng máy chủ IPC giả)
    main_controller = DesktopAgentController(on_minimize_to_tray=return_to_mini_tray, ipc_file=ipc_file)
    tray_bridge = TrayBridgeAPI(
        main_controller=main_controller,
        open_main_cb=open_or_focus_desktop_ui,
    )

    # 1. Cửa sổ giao diện chính (hiển thị ngay cho người dùng: không có chế độ ẩn)
    main_win = webview.create_window(
        title=MAIN_WINDOW_TITLE,
        html=build_pywebview_html(main_controller.get_state()),
        js_api=main_controller,
        width=1160,
        height=760,
        min_size=(920, 620),
        hidden=False,
    )
    register_main_window(main_win)

    # 2. Cửa sổ ô nhỏ (Mini Tray ở góc trái trên, tạm ẩn khi cửa sổ chính đang mở)
    tray_x, tray_y = get_top_left_position(margin_x=16, margin_y=16)
    mini_win = webview.create_window(
        title=MINI_WINDOW_TITLE,
        html=build_mini_tray_pywebview_html(main_controller.get_state()),
        js_api=tray_bridge,
        width=376,
        height=64,
        x=tray_x,
        y=tray_y,
        resizable=False,
        frameless=True,
        on_top=True,
        hidden=True,
    )
    register_mini_window(mini_win)

    # 3. Biểu tượng khay hệ thống thật + báo /ipc/tray-status cho agent (F5)
    if not start_optional_windows_tray_icon(main_controller):
        print(
            "[CẢNH BÁO] Không tạo được biểu tượng khay (thiếu pystray/Pillow): python -m pip install pystray pillow. "
            "Agent sẽ không nhận được báo cáo khay; khi watchdog F5 bật, agent sẽ tự dừng."
        )

    # 4. Toast + đưa cửa sổ lên khi agent chặn / khóa / phụ huynh trả lời (NT1, NT3, NT4)
    start_notification_watcher(main_controller)

    webview.start()


# Giữ bí danh hàm để tương thích ngược nếu có file khác gọi run_tray_linked_desktop_ui()
run_tray_linked_desktop_ui = run_desktop_app


if __name__ == "__main__":
    run_desktop_app()
