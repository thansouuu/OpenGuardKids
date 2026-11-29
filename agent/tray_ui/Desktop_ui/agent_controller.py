# File: agent/tray_ui/Desktop_ui/agent_controller.py
"""
Điều phối giao diện máy con (cửa sổ chính + ô nhỏ) với OGK-Agent THẬT.

Quy tắc thiết kế (Mục 2.2 của đề, NT1/NT3/NT4/NT5, F5):
- Mọi dữ liệu và hành động đi qua IPC `127.0.0.1` của agent (`/ipc/status`, `/ipc/my-day`, `/ipc/blocked`, `/ipc/audit`,
  `/ipc/pair`, `/ipc/request`). Giao diện KHÔNG gọi thẳng backend, KHÔNG đọc thẳng SQLite của agent và KHÔNG giữ token thiết bị.
- KHÔNG có dữ liệu mẫu, KHÔNG có "gửi hoạt động mẫu", KHÔNG có "ngắt ghép đôi": trẻ không tự gỡ được sự quản lý của phụ huynh
  (gỡ thiết bị là thao tác của phụ huynh trên web).
- Phần lấy dữ liệu và dựng trạng thái dùng chung `tray_ui/child_view.py` (đã có test).
"""

import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# Tự động thêm thư mục Desktop_ui, tray_ui và agent vào sys.path (chạy trực tiếp bằng `python desktop_ui.py`)
_CURRENT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _CURRENT_DIR.parent
_AGENT_DIR = _PARENT_DIR.parent
for _p in (str(_CURRENT_DIR), str(_PARENT_DIR), str(_AGENT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from child_view import ChildWindowController  # noqa: E402
from ipc_client import LocalIPCClient  # noqa: E402


class DesktopAgentController:
    """js_api của cửa sổ chính. Mọi phương thức public gọi được từ JavaScript (`window.pywebview.api.*`)."""

    def __init__(
        self,
        ipc_client: Optional[LocalIPCClient] = None,
        on_minimize_to_tray: Optional[Callable[[], Dict[str, Any]]] = None,
        ipc_file: Optional[str] = None,
        device_name: str = "",
    ):
        self._view = ChildWindowController(client=ipc_client, ipc_file=ipc_file, device_name=device_name)
        self._on_minimize_to_tray = on_minimize_to_tray

    # -- Trạng thái --
    def get_state(self) -> Dict[str, Any]:
        return self._view.get_state()

    def get_latest_state(self) -> Dict[str, Any]:
        """JavaScript gọi định kỳ (3 giây) để làm mới số liệu từ agent."""
        return self._view.refresh_state()

    def refresh_from_sources(self) -> Dict[str, Any]:
        return self._view.get_state()

    def poll_notifications(self):
        """Thông báo mới từ agent (NT1/NT3/NT4), dùng cho toast và đưa cửa sổ lên tiền cảnh."""
        return self._view.poll_notifications()

    # -- Tính năng nâng cao (NC-4, NC-6, NC-7): giao diện của TV2 gọi các hàm này --
    def add_reminder(self, title: str, minutes: Any) -> Dict[str, Any]:
        return self._view.add_reminder(title, minutes)

    def finish_reminder(self, reminder_id: Any) -> Dict[str, Any]:
        return self._view.finish_reminder(reminder_id)

    def ack_message(self, message_id: Any, reply: str) -> Dict[str, Any]:
        return self._view.ack_message(message_id, reply)

    def unread_message_count(self) -> int:
        return self._view.unread_message_count()

    def claim_task(self, task_id: Any, note: str = "") -> Dict[str, Any]:
        return self._view.claim_task(task_id, note)

    def start_focus(self, minutes: Any) -> Dict[str, Any]:
        return self._view.start_focus(minutes)

    def stop_focus(self) -> Dict[str, Any]:
        return self._view.stop_focus()

    # -- Hành động của trẻ (NT3) --
    def pair_device(self, code: str, device_name: str) -> Dict[str, Any]:
        return self._view.pair_device(code, device_name)

    def dismiss_notice(self) -> Dict[str, Any]:
        return self._view.dismiss_notice()

    def send_child_request(self, req_type: str, value: str, reason: str) -> Dict[str, Any]:
        return self._view.send_child_request(req_type, value, reason)

    # -- Cửa sổ --
    def minimize_to_mini_tray(self) -> Dict[str, Any]:
        """Thu cửa sổ chính về lại ô nhỏ ở góc trái trên."""
        if self._on_minimize_to_tray:
            return self._on_minimize_to_tray()
        return {"ok": False}

    # -- Biểu tượng khay (F5) --
    def report_tray_visible(self, visible: bool) -> bool:
        """Báo cho agent biết biểu tượng khay THẬT đang hiển thị. Chỉ gọi khi biểu tượng pystray thực sự chạy."""
        client = self._view._ensure_client()
        if client is None:
            return False
        status_code, _ = client.report_tray_status(bool(visible))
        return status_code == 200


class TrayBridgeAPI:
    """API dành riêng cho cửa sổ Mini Tray (tách biệt với DesktopAgentController)."""

    def __init__(
        self,
        main_controller: DesktopAgentController,
        open_main_cb: Callable[[DesktopAgentController], Dict[str, Any]],
    ):
        self._controller = main_controller
        self._open_main_cb = open_main_cb

    def open_main_window(self) -> Dict[str, Any]:
        """Được gọi khi người dùng nhấp chuột vào ô nhỏ ở góc trái trên."""
        return self._open_main_cb(self._controller)

    def get_tray_summary(self) -> Dict[str, Any]:
        """Lấy thông tin thời gian còn lại để cập nhật trực tiếp trên ô nhỏ."""
        state = self._controller.get_latest_state().get("state", {})
        st = state.get("child", {}).get("screenTime", {})
        rem = max(0, st.get("entertainmentLimitMinutes", 0) - st.get("entertainmentUsedMinutes", 0))
        dev_name = state.get("child", {}).get("device", {}).get("name", "")
        return {"remaining": rem, "deviceName": dev_name, "reachable": bool(state.get("agent", {}).get("reachable"))}
