"""
Module: agent/tray_ui/desktop_ui.py
Cửa sổ "Góc của con" trên máy của trẻ (Mục 2.2, NT1, NT3, NT4, NT5) - chạy bằng pywebview.

- Giao diện nằm ở `child_window.html`; logic ở `child_view.py` (test được không cần pywebview).
- KHÔNG có dữ liệu mẫu: mọi số liệu lấy từ OGK-Agent đang chạy qua IPC `127.0.0.1` (đọc cổng + token từ
  `<data_dir>\\public\\ipc.json`). Ghép đôi, xin thêm giờ, báo chặn nhầm đều đi qua `/ipc/*`.
- Cửa sổ này KHÔNG phải biểu tượng khay hệ thống nên không báo `/ipc/tray-status` (việc đó của `tray_app.py`
  với pystray); báo giả sẽ làm hỏng cơ chế chống chạy ẩn F5.

Chạy: python -m tray_ui.desktop_ui   (từ thư mục agent; cần `pip install pywebview` và agent đang chạy)
"""

import json
import os
from typing import Optional

from .child_view import ChildWindowController

_TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "child_window.html")
_STATE_PLACEHOLDER = "@@STATE@@"


def build_pywebview_html(initial_state: dict) -> str:
    """Nạp mẫu HTML và nhúng trạng thái ban đầu. Chặn `</script>` trong dữ liệu để không thoát khỏi thẻ script."""
    with open(_TEMPLATE_PATH, "r", encoding="utf-8") as fh:
        template = fh.read()
    state_json = json.dumps(initial_state, ensure_ascii=False).replace("</", "<\\/")
    return template.replace(_STATE_PLACEHOLDER, state_json)


def run_desktop_app(ipc_file: Optional[str] = None) -> None:
    try:
        import webview  # pywebview
    except ImportError as exc:  # pragma: no cover - phụ thuộc môi trường
        raise SystemExit("Thiếu thư viện giao diện. Cài bằng: python -m pip install pywebview") from exc

    controller = ChildWindowController(ipc_file=ipc_file)
    webview.create_window(
        title="OpenGuard Kids — Góc của con",
        html=build_pywebview_html(controller.get_state()),
        js_api=controller,
        width=1160,
        height=760,
        min_size=(920, 620),
    )
    webview.start()


if __name__ == "__main__":
    run_desktop_app()
