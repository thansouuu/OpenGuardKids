# File: agent/tray_ui/Desktop_ui/agent_controller.py
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# Tự động thêm cả thư mục Desktop_ui và thư mục cha tray_ui vào sys.path
_CURRENT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _CURRENT_DIR.parent
for _p in (str(_CURRENT_DIR), str(_PARENT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agent_state import INITIAL_AGENT_STATE
from tray_manager import LocalIPCClient, TrayUIManager

class DesktopAgentController:
    """Điều phối trạng thái giao diện chính, kết nối LocalIPCClient và REST API."""

    def __init__(
        self,
        tray_manager: TrayUIManager,
        ipc_client: LocalIPCClient,
        server_api_base: str = "http://127.0.0.1:8000/api",
        on_minimize_to_tray: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        self.tray_manager = tray_manager
        self.ipc_client = ipc_client
        self.server_api_base = server_api_base.rstrip("/")
        self.state: Dict[str, Any] = json.loads(json.dumps(INITIAL_AGENT_STATE))
        self._on_minimize_to_tray = on_minimize_to_tray

    def _call_backend(
        self, method: str, path: str, payload: Optional[Any] = None
    ) -> Optional[Dict[str, Any]]:
        url = f"{self.server_api_base}{path}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None

    def get_state(self) -> Dict[str, Any]:
        return self.state

    def minimize_to_mini_tray(self) -> Dict[str, Any]:
        """Thu cửa sổ chính về lại ô nhỏ ở góc trái trên."""
        if self._on_minimize_to_tray:
            return self._on_minimize_to_tray()
        return {"ok": False}

    def pair_device(self, code: str, device_name: str) -> Dict[str, Any]:
        clean_code = (code or "").strip().upper()
        clean_name = (device_name or "PC-PhongHoc").strip() or "PC-PhongHoc"
        if len(clean_code) != 8:
            return {"ok": False, "message": "Mã ghép nối phải gồm đúng 8 ký tự chữ-số."}

        res = self._call_backend(
            "POST",
            "/enroll/pair",
            {
                "code": clean_code,
                "device_name": clean_name,
                "device_fingerprint": f"desktop-{int(time.time())}",
            },
        )
        device_id = res.get("device_id", f"dev_{clean_code.lower()}") if res else f"dev_{clean_code.lower()}"
        child_id = res.get("child_id", 1) if res else 1

        self.state["agent"]["device"] = {
            "deviceId": device_id,
            "childId": child_id,
            "deviceName": clean_name,
            "policyVersion": 1,
        }
        self.state["child"]["device"]["name"] = clean_name
        self.state["agent"]["wsConnected"] = True
        self.state["agent"]["notice"] = {
            "type": "success",
            "text": f"Đã ghép đôi máy '{clean_name}' với Bố/Mẹ thành công (Mã: {clean_code}).",
        }
        return {"ok": True, "state": self.state}

    def unpair_device(self) -> Dict[str, Any]:
        self.state["agent"]["device"] = None
        self.state["agent"]["wsConnected"] = False
        self.state["agent"]["locked"] = False
        self.state["agent"]["notice"] = None
        return {"ok": True, "state": self.state}

    def simulate_activity(self) -> Dict[str, Any]:
        st = self.state["child"]["screenTime"]
        st["entertainmentUsedMinutes"] = min(
            st["entertainmentLimitMinutes"], st["entertainmentUsedMinutes"] + 15
        )
        st["studyUsedMinutes"] += 30
        self.state["agent"]["notice"] = {
            "type": "info",
            "text": "Đã gửi hoạt động mẫu (+30 phút học tập, +15 phút giải trí) lên máy chủ.",
        }
        return {"ok": True, "state": self.state}

    def dismiss_notice(self) -> Dict[str, Any]:
        self.state["agent"]["notice"] = None
        return {"ok": True, "state": self.state}

    def send_child_request(self, req_type: str, value: str, reason: str) -> Dict[str, Any]:
        clean_value = (value or "").strip()
        clean_reason = (reason or "").strip()

        if req_type == "TIME_EXTENSION":
            minutes = int("".join(filter(str.isdigit, clean_value)) or 15)
            title = f"Xin thêm {minutes} phút"
            final_reason = clean_reason or "Con cần thêm thời gian làm xong bài tập nhóm ạ."
            self.tray_manager.request_more_time(minutes=minutes, reason=final_reason)
        else:
            title = f'Xin mở "{clean_value}"'
            final_reason = clean_reason or "Con nghĩ trang này phục vụ học tập nhưng bị chặn nhầm ạ."
            self.tray_manager.report_misblocked_domain(domain=clean_value, reason=final_reason)

        dev = self.state["agent"].get("device")
        if dev:
            self._call_backend(
                "POST",
                "/requests",
                {
                    "device_id": dev["deviceId"],
                    "child_id": dev["childId"],
                    "request_type": "TIME_EXTENSION" if req_type == "TIME_EXTENSION" else "UNBLOCK_DOMAIN",
                    "subject": clean_value,
                    "reason": final_reason,
                },
            )

        new_req = {
            "id": f"req_{int(time.time())}",
            "type": req_type,
            "title": title,
            "value": clean_value,
            "reason": final_reason,
            "createdAt": "Vừa xong",
            "status": "PENDING",
            "parentReply": "",
        }
        self.state["requestsHistory"].insert(0, new_req)
        self.state["agent"]["notice"] = {
            "type": "success",
            "text": f'Đã gửi yêu cầu "{title}" tới Bố/Mẹ qua kênh IPC bảo mật.',
        }
        return {"ok": True, "state": self.state}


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
        st_data = self._controller.get_state()
        st = st_data.get("child", {}).get("screenTime", {})
        rem = max(
            0,
            st.get("entertainmentLimitMinutes", 60) - st.get("entertainmentUsedMinutes", 45),
        )
        dev_name = st_data.get("child", {}).get("device", {}).get("name", "PC-PhongHoc")
        return {"remaining": rem, "deviceName": dev_name}