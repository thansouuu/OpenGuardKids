"""
Module: tray_ui/ipc_client.py
Mục đích: LocalIPCClient, client trong phiên người dùng (giao diện của trẻ) gọi sang agent qua 127.0.0.1 kèm token cục bộ.
"""

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


class LocalIPCClient:
    """Client trong phiên người dùng (Tray UI) gọi sang Service qua `127.0.0.1` kèm `X-Local-IPC-Token`."""

    def __init__(self, port: int, ipc_token: str, host: str = "127.0.0.1"):
        self.base_url = f"http://{host}:{port}"
        self.ipc_token = ipc_token

    def _call(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Tuple[int, Any]:
        headers = {
            "X-Local-IPC-Token": self.ipc_token,
            "Content-Type": "application/json",
        }
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                return (resp.status, json.loads(resp.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            return (e.code, {"error": e.read().decode("utf-8", errors="ignore")})
        except Exception as e:
            return (0, {"error": str(e)})

    def get_status(self) -> Dict[str, Any]:
        code, data = self._call("GET", "/ipc/status")
        return data if code == 200 else {}

    def get_my_day_report(self) -> Dict[str, Any]:
        code, data = self._call("GET", "/ipc/my-day")
        return data if code == 200 else {}

    def send_child_request(self, request_type: str, subject: str, reason: str) -> Tuple[int, Any]:
        return self._call(
            "POST",
            "/ipc/request",
            payload={"request_type": request_type, "subject": subject, "reason": reason},
        )

    def get_notifications(self, since: int = 0) -> List[Dict[str, Any]]:
        code, data = self._call("GET", f"/ipc/notifications?since={int(since)}")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_audit(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/audit")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_blocked(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/blocked")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_requests(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/requests")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def get_reminders(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/reminders")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def add_reminder(self, title: str, minutes: int) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/reminders", payload={"title": title, "minutes": minutes})

    def finish_reminder(self, reminder_id: Any) -> Tuple[int, Any]:
        return self._call("POST", f"/ipc/reminders/{int(reminder_id)}/done", payload={})

    def get_messages(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/messages")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def ack_message(self, message_id: Any, reply: str) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/messages/ack", payload={"message_id": message_id, "reply": reply})

    def get_tasks(self) -> List[Dict[str, Any]]:
        code, data = self._call("GET", "/ipc/tasks")
        return data.get("items", []) if code == 200 and isinstance(data, dict) else []

    def claim_task(self, task_id: Any, note: str = "") -> Tuple[int, Any]:
        return self._call("POST", "/ipc/tasks/claim", payload={"task_id": task_id, "note": note})

    def start_focus(self, minutes: int) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/focus", payload={"minutes": minutes})

    def stop_focus(self) -> Tuple[int, Any]:
        return self._call("POST", "/ipc/focus/stop", payload={})

    def pair(self, code: str, device_name: str = "") -> Tuple[int, Any]:
        return self._call("POST", "/ipc/pair", payload={"code": code, "device_name": device_name})

    def report_tray_status(self, visible: bool) -> Tuple[int, Any]:
        """Tray báo cho service biết biểu tượng khay đã hiển thị hay chưa (F5)."""
        return self._call("POST", "/ipc/tray-status", payload={"visible": bool(visible)})
