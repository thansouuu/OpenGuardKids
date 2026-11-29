# File: window_manager.py
"""
Quản lý vòng đời và chuyển đổi giữa 2 cửa sổ:
- Khi chạy ngầm: Hiện ô nhỏ (Mini Tray) ở GÓC TRÁI TRÊN màn hình.
- Khi bấm vào ô nhỏ: Ẩn ô nhỏ, mở/hiện cửa sổ Giao diện chính.
- Khi tắt (X) hoặc bấm 'Thu về ô nhỏ' trên cửa sổ chính: Ẩn cửa sổ chính, hiện lại ô nhỏ ở góc trái trên.
"""

import ctypes
import threading
import time
from typing import Any, Dict, Optional
import webview

try:
    from .agent_controller import DesktopAgentController
    from .main_desktop_view import build_pywebview_html
except ImportError:
    from agent_controller import DesktopAgentController
    from main_desktop_view import build_pywebview_html


# Lưu tham chiếu cửa sổ ở mức module để tránh lỗi tuần tự hóa js_api của pywebview
_WINDOWS_REF: Dict[str, Optional[webview.Window]] = {
    "mini": None,
    "main": None,
}
_WINDOW_LOCK = threading.Lock()
_TRAY_ICON: Dict[str, Any] = {"icon": None}  # biểu tượng pystray thật (để hiện toast); None nếu không chạy

MAIN_WINDOW_TITLE = "OpenGuard Kids — Người Bạn Đồng Hành (Máy của Trẻ)"
MINI_WINDOW_TITLE = "OpenGuard Kids — Đang hoạt động"


def get_top_left_position(margin_x: int = 16, margin_y: int = 16) -> tuple[int, int]:
    """Tính tọa độ góc trái trên của màn hình chính."""
    return max(0, margin_x), max(0, margin_y)


def register_mini_window(win: webview.Window) -> None:
    """Đăng ký tham chiếu cửa sổ ô nhỏ khi khởi chạy."""
    with _WINDOW_LOCK:
        _WINDOWS_REF["mini"] = win
def register_main_window(win: webview.Window) -> None:
    """Đăng ký tham chiếu cửa sổ giao diện chính khi khởi chạy."""
    with _WINDOW_LOCK:
        _WINDOWS_REF["main"] = win

        def on_main_closing():
            threading.Thread(target=return_to_mini_tray, daemon=True).start()
            return False

        win.events.closing += on_main_closing



def _bring_window_to_front_windows(title: str) -> None:
    """Đưa cửa sổ lên tiền cảnh trên hệ điều hành Windows."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            # Windows có thể từ chối SetForegroundWindow từ tiến trình nền: nâng cửa sổ lên trên cùng rồi bỏ cờ
            flags = 0x0001 | 0x0002 | 0x0040  # SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, flags)  # HWND_TOPMOST
            user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, flags)  # HWND_NOTOPMOST
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def return_to_mini_tray() -> Dict[str, Any]:
    """Ẩn cửa sổ chính và hiển thị lại ô nhỏ ở góc trái trên."""
    with _WINDOW_LOCK:
        main_win = _WINDOWS_REF.get("main")
        mini_win = _WINDOWS_REF.get("mini")

        if main_win is not None:
            try:
                main_win.hide()
            except Exception:
                pass

        if mini_win is not None:
            try:
                mini_win.show()
                mini_win.restore()
                tx, ty = get_top_left_position(16, 16)
                mini_win.move(tx, ty)
            except Exception:
                pass

    _bring_window_to_front_windows(MINI_WINDOW_TITLE)
    return {"ok": True, "mode": "mini_tray"}


def open_or_focus_desktop_ui(controller: DesktopAgentController) -> Dict[str, Any]:
    """
    Ẩn ô nhỏ ở góc trái trên và mở (hoặc khôi phục) cửa sổ giao diện chính.
    Khi người dùng bấm nút đóng (X) trên cửa sổ chính -> tự động gọi return_to_mini_tray().
    """
    with _WINDOW_LOCK:
        mini_win = _WINDOWS_REF.get("mini")
        existing_main = _WINDOWS_REF.get("main")

        # Ẩn ô nhỏ đi khi giao diện chính hiện lên
        if mini_win is not None:
            try:
                mini_win.hide()
            except Exception:
                pass

        if existing_main is not None:
            try:
                existing_main.show()
                existing_main.restore()
                _bring_window_to_front_windows(MAIN_WINDOW_TITLE)
                return {"ok": True, "mode": "restored"}
            except Exception:
                _WINDOWS_REF["main"] = None

        # Khởi tạo cửa sổ giao diện chính lần đầu
        new_main = webview.create_window(
            title=MAIN_WINDOW_TITLE,
            html=build_pywebview_html(controller.get_state()),
            js_api=controller,
            width=1160,
            height=760,
            min_size=(920, 620),
            hidden=False,
        )

        # Khi bấm nút X trên cửa sổ chính -> Không tắt app mà thu về lại ô nhỏ góc trái trên
        def on_main_closing():
            threading.Thread(target=return_to_mini_tray, daemon=True).start()
            return False

        new_main.events.closing += on_main_closing
        _WINDOWS_REF["main"] = new_main

    _bring_window_to_front_windows(MAIN_WINDOW_TITLE)
    return {"ok": True, "mode": "created"}


def start_optional_windows_tray_icon(controller: DesktopAgentController, report_interval_sec: float = 30.0) -> bool:
    """
    Tạo biểu tượng THẬT dưới khay đồng hồ Windows (pystray + Pillow) và báo `POST /ipc/tray-status` cho agent (F5, NT1).

    - Chỉ báo "hiển thị" khi biểu tượng thực sự đang chạy (callback `setup` của pystray đã được gọi).
    - Không có pystray/Pillow hoặc biểu tượng không chạy được -> KHÔNG báo gì (không báo giả). Khi watchdog F5 của agent
      được bật (`require_tray_report_seconds`), agent sẽ tự dừng: đúng yêu cầu "không hiển thị được biểu tượng thì agent tự dừng".
    Trả True nếu đã khởi động được biểu tượng.
    """
    try:
        import pystray
        from PIL import Image, ImageDraw
    except Exception:
        return False

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((4, 4, size - 4, size - 4), radius=14, fill=(13, 148, 136, 255))
    draw.polygon(
        [(32, 12), (48, 18), (46, 38), (32, 52), (18, 38), (16, 18)],
        fill=(255, 255, 255, 255),
    )
    draw.ellipse((44, 44, 60, 60), fill=(16, 185, 129, 255), outline=(255, 255, 255, 255), width=2)

    menu = pystray.Menu(
        pystray.MenuItem("OpenGuard Kids đang hoạt động", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(
            "Mở giao diện chính",
            lambda _icon, _item: open_or_focus_desktop_ui(controller),
            default=True,
        ),
        pystray.MenuItem(
            "Thu về ô nhỏ góc trái trên",
            lambda _icon, _item: return_to_mini_tray(),
        ),
    )
    icon = pystray.Icon("ogk_tray_pywebview", img, "OpenGuard Kids — Đang hoạt động", menu)
    _TRAY_ICON["icon"] = icon

    ready = threading.Event()   # biểu tượng đã thật sự hiện trên khay
    stopped = threading.Event()

    def _setup(ic) -> None:
        ic.visible = True
        ready.set()

    def _run_icon() -> None:
        try:
            icon.run(setup=_setup)
        except Exception:
            pass
        finally:
            stopped.set()
            ready.clear()

    def _report_loop() -> None:
        while not stopped.is_set():
            try:
                if ready.is_set():
                    controller.report_tray_visible(True)
            except Exception:
                pass
            stopped.wait(report_interval_sec)

    threading.Thread(target=_run_icon, name="ogk-tray-icon", daemon=True).start()
    threading.Thread(target=_report_loop, name="ogk-tray-report", daemon=True).start()
    return True


def _show_toast(title: str, message: str) -> None:
    """Toast của Windows qua biểu tượng khay. Không có biểu tượng thì bỏ qua (cửa sổ vẫn hiện lý do)."""
    icon = _TRAY_ICON.get("icon")
    if icon is None:
        return
    try:
        icon.notify(message[:240], title[:60])
    except Exception:
        pass


MESSAGE_REMIND_SECONDS = 60.0


def should_resurface_message(unread: int, now: float, last_front: float) -> bool:
    """Lời nhắn khẩn chưa được xác nhận: đưa cửa sổ lên lại mỗi MESSAGE_REMIND_SECONDS giây."""
    return unread > 0 and (now - last_front) >= MESSAGE_REMIND_SECONDS


def start_notification_watcher(controller: DesktopAgentController, interval_sec: float = 3.0) -> threading.Thread:
    """
    NT1 + NT4 + NT3: hỏi thông báo mới của agent mỗi vài giây.
    - Hiện toast cho mọi thông báo mới (khởi động, cảnh báo giờ, lý do chặn, phụ huynh trả lời...).
    - Thông báo chặn / khóa / phản hồi của phụ huynh còn đưa cửa sổ chính lên tiền cảnh ngay lúc xảy ra
      ("không im lặng" - NT4): cửa sổ hiện danh sách trang bị chặn kèm lý do và người đặt luật.
    """
    stop = threading.Event()

    def _loop() -> None:
        last_front = 0.0
        while not stop.is_set():
            try:
                if should_resurface_message(controller.unread_message_count(), time.monotonic(), last_front):
                    last_front = time.monotonic()
                    open_or_focus_desktop_ui(controller)
                for note in controller.poll_notifications():
                    _show_toast(str(note.get("title", "OpenGuard Kids")), str(note.get("message", "")))
                    if note.get("front"):
                        last_front = time.monotonic()
                        open_or_focus_desktop_ui(controller)
            except Exception:
                pass
            stop.wait(interval_sec)

    thread = threading.Thread(target=_loop, name="ogk-notify-watch", daemon=True)
    thread.start()
    return thread
