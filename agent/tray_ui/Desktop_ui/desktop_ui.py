# File: agent/tray_ui/Desktop_ui/desktop_ui.py
import os
import sys
from pathlib import Path

import tempfile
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
from agent_state import INITIAL_AGENT_STATE
from main_desktop_view import build_pywebview_html
from mini_tray_view import build_mini_tray_pywebview_html
from tray_manager import LocalIPCClient, LocalIPCServer, TrayUIManager
from window_manager import (
    MAIN_WINDOW_TITLE,
    MINI_WINDOW_TITLE,
    get_top_left_position,
    open_or_focus_desktop_ui,
    register_main_window,
    register_mini_window,
    return_to_mini_tray,
    start_optional_windows_tray_icon,
)

def run_desktop_app() -> None:
    """Khởi chạy dịch vụ IPC, chống chạy ẩn và mở giao diện ứng dụng."""
    ipc_server = LocalIPCServer(
        get_status_cb=lambda: INITIAL_AGENT_STATE["child"]["screenTime"],
        get_my_day_cb=lambda: {
            "policyChangeLogs": INITIAL_AGENT_STATE["policyChangeLogs"],
            "requestsHistory": INITIAL_AGENT_STATE["requestsHistory"],
        },
    )
    port = ipc_server.start()
    ipc_client = LocalIPCClient(port=port, ipc_token=ipc_server.ipc_token)

    tray_mgr = TrayUIManager(
        ipc_client=ipc_client,
        hidden_mode=False,
        can_display_icon=True,
    )
    tray_mgr.enforce_anti_stealth_and_start()

    # Controller cho giao diện chính và Bridge cho ô nhỏ
    main_controller = DesktopAgentController(
        tray_manager=tray_mgr,
        ipc_client=ipc_client,
        on_minimize_to_tray=return_to_mini_tray,
    )
    tray_bridge = TrayBridgeAPI(
        main_controller=main_controller,
        open_main_cb=open_or_focus_desktop_ui,
    )

    # 1. Khởi tạo Cửa sổ giao diện chính (Hiển thị ngay cho người dùng)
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

    # 2. Khởi tạo Cửa sổ ô nhỏ (Mini Tray ở góc trái trên, tạm ẩn khi cửa sổ chính đang mở)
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

    start_optional_windows_tray_icon(main_controller)

    try:
        webview.start()
    finally:
        ipc_server.stop()


# Giữ bí danh hàm để tương thích ngược nếu có file khác gọi run_tray_linked_desktop_ui()
run_tray_linked_desktop_ui = run_desktop_app


if __name__ == "__main__":
    run_desktop_app()
