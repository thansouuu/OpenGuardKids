"""
Module: agent/tray_ui/child_view.py
Mục đích (Mục 2.2, NT1, NT3, NT4, NT5): phần LOGIC của cửa sổ "Góc của con", tách khỏi pywebview để test được
mà không cần giao diện.

- `load_ipc_endpoint()` đọc `<data_dir>\\public\\ipc.json` do agent ghi (cổng + token IPC) - nguồn DUY NHẤT để
  tiến trình của trẻ biết cách gọi agent thật. Không có dữ liệu giả nào ở đây.
- `build_view_state()` chuyển câu trả lời của `/ipc/*` thành đúng cấu trúc mà `child_window.html` vẽ.
- `ChildWindowController` là đối tượng `js_api` của pywebview: mọi hành động đi qua IPC của agent
  (ghép đôi = `POST /ipc/pair`, xin giờ / báo chặn nhầm = `POST /ipc/request`). Tray KHÔNG gọi thẳng backend.
"""

import json
import os
import socket
import time
from typing import Any, Dict, List, Optional

try:
    from .ipc_client import LocalIPCClient
except ImportError:  # chạy trực tiếp: python agent/tray_ui/Desktop_ui/desktop_ui.py (không có package cha)
    from ipc_client import LocalIPCClient  # type: ignore

_AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_IPC_PORT = 18153


# ------------------------------------------------------------------------------
# Tìm agent đang chạy
# ------------------------------------------------------------------------------
def default_ipc_file() -> str:
    """Đường dẫn ipc.json: biến OGK_IPC_FILE, hoặc <OGK_AGENT_DATA_DIR hoặc agent/data>/public/ipc.json."""
    explicit = os.getenv("OGK_IPC_FILE")
    if explicit:
        return explicit
    data_dir = os.getenv("OGK_AGENT_DATA_DIR", os.path.join(_AGENT_DIR, "data"))
    return os.path.join(data_dir, "public", "ipc.json")


def load_ipc_endpoint(path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Đọc {host, port, token}; trả None nếu thiếu file / hỏng / thiếu trường (file có thể là bản cũ sót lại)."""
    try:
        with open(path or default_ipc_file(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        port = int(data["port"])
        token = str(data["token"])
        if not token or not (0 < port < 65536):
            return None
        return {"host": str(data.get("host", "127.0.0.1")), "port": port, "token": token}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def connect_client(path: Optional[str] = None) -> Optional[LocalIPCClient]:
    """Trả LocalIPCClient nếu agent THỰC SỰ đang trả lời (loại trừ ipc.json cũ trỏ tới cổng đã chết)."""
    endpoint = load_ipc_endpoint(path)
    if endpoint is None:
        return None
    client = LocalIPCClient(port=endpoint["port"], ipc_token=endpoint["token"], host=endpoint["host"])
    return client if client.get_status() else None


# ------------------------------------------------------------------------------
# Định dạng
# ------------------------------------------------------------------------------
def _fmt_time(value: Any, with_date: bool = False) -> str:
    if isinstance(value, (int, float)) and value > 0:
        return time.strftime("%d/%m %H:%M" if with_date else "%H:%M:%S", time.localtime(value))
    return str(value or "")


def _short(value: Any, limit: int = 80) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _error_message(body: Any, default: str) -> str:
    """HTTPError của LocalIPCClient trả {'error': '<thân JSON dạng chuỗi>'}; lấy ra câu thông báo gốc."""
    raw = body.get("error") if isinstance(body, dict) else None
    if isinstance(raw, str):
        try:
            inner = json.loads(raw)
            if isinstance(inner, dict) and inner.get("error"):
                return str(inner["error"])
        except ValueError:
            pass
        if raw:
            return raw
    return default


# ------------------------------------------------------------------------------
# Dựng trạng thái cho giao diện
# ------------------------------------------------------------------------------
def empty_state(device_name: str = "") -> Dict[str, Any]:
    return {
        "child": {
            "name": "Con",
            "device": {"name": device_name or socket.gethostname()},
            "screenTime": {"entertainmentUsedMinutes": 0, "entertainmentLimitMinutes": 0, "studyUsedMinutes": 0},
        },
        "policies": {"curfewStart": ""},
        "agent": {"device": None, "wsConnected": False, "locked": False, "reachable": False, "notice": None},
        "allowedSchedules": [],
        "dnsRecentEvents": [],
        "webCategories": [],
        "policyChangeLogs": [],
        "requestsHistory": [],
        # Tính năng nâng cao (dữ liệu 100% từ agent): nhắc nhở NC-4, nhiệm vụ NC-7, giờ tập trung NC-6, mức an toàn NC-1
        "reminders": [],
        "tasks": [],
        "focus": {"active": False, "ends_ts": 0, "remaining_seconds": 0, "started_by": "", "reason": ""},
        "offlineLimitMinutes": 0,
        "nextReminder": None,
        # NT5: thống kê hôm nay / 7 ngày giống báo cáo phụ huynh (dữ liệu của máy này)
        "report": None,
        # Lời nhắn khẩn của phụ huynh chưa được trẻ xác nhận (cũ nhất trước)
        "messages": [],
    }


def build_view_state(
    status: Dict[str, Any],
    my_day: Dict[str, Any],
    blocked: List[Dict[str, Any]],
    audit: List[Dict[str, Any]],
    device_name: str,
    local_requests: List[Dict[str, Any]],
    notice: Optional[Dict[str, str]],
    agent_requests: Optional[List[Dict[str, Any]]] = None,
    reminders: Optional[List[Dict[str, Any]]] = None,
    tasks: Optional[List[Dict[str, Any]]] = None,
    messages: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Dữ liệu 100% từ agent (status, my-day, blocked, audit) - không có số liệu mẫu."""
    state = empty_state(device_name)
    paired = bool(status.get("is_paired"))
    used_ent = int(status.get("entertainment_used_seconds", 0))
    remaining_s = int(status.get("remaining_entertainment_seconds", 0))
    limit_min = (used_ent + remaining_s + 59) // 60  # làm tròn lên; đã gồm giờ phụ huynh thưởng thêm
    state["child"]["screenTime"] = {
        "entertainmentUsedMinutes": used_ent // 60,
        "entertainmentLimitMinutes": limit_min,
        "studyUsedMinutes": int(status.get("study_used_seconds", 0)) // 60,
    }
    locked = bool(status.get("is_locked_by_parent"))
    grace = int(status.get("grace_period_seconds", 0))
    state["agent"].update(
        {
            "device": {"deviceName": device_name, "policyVersion": status.get("policy_version")} if paired else None,
            "wsConnected": bool(status.get("websocket_connected")),
            "locked": locked,
            "reachable": True,
        }
    )

    # Cảnh báo quan trọng nhất hiển thị trước (NT4: không im lặng)
    if locked:
        reason = status.get("lock_reason") or "Bố/Mẹ đã khóa máy."
        state["agent"]["notice"] = {"type": "warning", "text": f"Máy đang bị Bố/Mẹ khóa: {reason}"}
    elif status.get("device_revoked"):
        state["agent"]["notice"] = {
            "type": "warning",
            "text": "Bố/Mẹ đã gỡ máy này khỏi OpenGuard Kids nên máy ngừng đồng bộ. Nhờ Bố/Mẹ tạo mã ghép đôi mới nếu muốn kết nối lại.",
        }
    elif grace > 0:
        state["agent"]["notice"] = {"type": "warning", "text": f"Hết giờ giải trí! Máy sẽ khóa sau {grace} giây."}
    elif status.get("is_paired") and status.get("enforcing") is False and not notice:
        state["agent"]["notice"] = {
            "type": "info",
            "text": "Đang ở chế độ thử: OpenGuard Kids chỉ nhắc và giải thích, chưa khóa máy hay tắt ứng dụng thật.",
        }
    elif status.get("offline_expired"):
        state["agent"]["notice"] = {"type": "warning", "text": "Máy đã lâu chưa kết nối với Bố/Mẹ nên đang dùng luật an toàn mặc định."}
    elif notice:
        state["agent"]["notice"] = notice

    rem_min = remaining_s // 60
    state["allowedSchedules"] = [
        {"id": "study", "title": "Phần mềm học tập", "timeRange": "Không tính vào giờ giải trí", "status": "Đang mở", "category": "STUDY"},
        {
            "id": "ent",
            "title": "Giải trí",
            "timeRange": f"Còn {rem_min} phút hôm nay" if limit_min else "Chưa có hạn mức từ Bố/Mẹ",
            "status": "Đang đóng" if (limit_min and remaining_s <= 0) else ("Sắp hết" if 0 < rem_min <= 10 else "Đang mở"),
            "category": "ENTERTAINMENT",
        },
    ]

    events: List[Dict[str, Any]] = []
    for item in blocked or []:
        events.append(
            {
                "domain": str(item.get("subject", "")),
                "time": _fmt_time(item.get("ts")),
                "action": "BLOCKED",
                "reason": str(item.get("reason", "")),
                "ruleBy": str(item.get("rule_owner", "Phụ huynh")),
            }
        )
    for item in (my_day or {}).get("top_domains", []) or []:
        if int(item.get("blocked_count", 0) or 0) == 0:
            events.append(
                {
                    "domain": str(item.get("subject", "")),
                    "time": "",
                    "action": "ALLOWED",
                    "reason": f"Đã truy cập {int(item.get('queries', 0))} lần hôm nay",
                    "ruleBy": "",
                }
            )
    state["dnsRecentEvents"] = events
    state["report"] = (my_day or {}).get("report")

    state["policyChangeLogs"] = [
        {
            "id": f"audit_{row.get('id')}",
            "time": _fmt_time(row.get("timestamp"), with_date=True),
            "actor": str(row.get("actor_name", "")),
            "action": f"{row.get('actor_name', 'Phụ huynh')}: {row.get('action', '')}"
            + (f" ({_short(row.get('old_value'))} → {_short(row.get('new_value'))})" if row.get("new_value") is not None else ""),
        }
        for row in (audit or [])
    ]
    state["messages"] = [
        {"id": m.get("id"), "sender": str(m.get("sender", "")), "text": str(m.get("text", "")),
         "time": _fmt_time(m.get("created_ts"), with_date=True)}
        for m in (messages or [])
    ]
    state["reminders"] = list(reminders or [])
    state["tasks"] = list(tasks or [])
    focus = status.get("focus")
    if isinstance(focus, dict):
        state["focus"] = {**state["focus"], **focus}
    state["offlineLimitMinutes"] = int(status.get("offline_limit_minutes", 0) or 0)
    state["nextReminder"] = status.get("next_reminder")
    # NT3: lịch sử yêu cầu LẤY TỪ AGENT (có trạng thái + lời nhắn của phụ huynh); chỉ dùng danh sách cục bộ khi không có
    state["requestsHistory"] = (
        map_agent_requests(agent_requests) if agent_requests is not None else list(local_requests)
    )
    return state


def map_agent_requests(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Chuyển `/ipc/requests` thành các dòng "Yêu cầu của con" (trạng thái PENDING/APPROVED/REJECTED + lời nhắn)."""
    rows: List[Dict[str, Any]] = []
    for item in items or []:
        rtype = str(item.get("request_type", ""))
        subject = str(item.get("subject", ""))
        if rtype == "TIME_EXTENSION":
            title = f"Xin thêm {subject} phút"
        else:
            title = f'Xin mở "{subject}"'
        status = str(item.get("status", "PENDING")).upper()
        if status not in ("PENDING", "APPROVED", "REJECTED"):
            status = "PENDING"
        if status == "PENDING" and not item.get("synced"):
            title += " (chưa gửi được, sẽ gửi lại khi có mạng)"
        rows.append(
            {
                "id": f"req_{item.get('id')}",
                "type": rtype,
                "title": title,
                "value": subject,
                "reason": str(item.get("reason", "")),
                "createdAt": _fmt_time(item.get("created_ts"), with_date=True),
                "status": status,
                "parentReply": str(item.get("parent_note") or ""),
            }
        )
    return rows


# ------------------------------------------------------------------------------
# Theo dõi thông báo mới của agent (NT1 khởi động, NT4 lý do chặn, NT3 phản hồi) để hiện toast / đưa cửa sổ lên
# ------------------------------------------------------------------------------
# Thông báo cần đưa cửa sổ lên tiền cảnh: chặn / khóa (NT4) và phụ huynh trả lời (NT3). Loại khác chỉ hiện toast.
FRONT_CATEGORIES = frozenset(
    {
        "EXPLAINABLE_BLOCK_NT4",
        "LOCKED_NT4",
        "URGENT_LOCK_NT4",
        "CLOCK_TAMPER_NT4",
        "BYPASS_NT1",
        "OFFLINE_EXPIRED_NT4",
        "REVOKED_NT4",
        "OVERRIDE_GRANTED_NT3",
        "REQUEST_REJECTED_NT3",
        "PARENT_MESSAGE_NT",
    }
)
# Loại phải đưa cửa sổ lên ngay, không chịu giãn cách chống làm phiền
URGENT_CATEGORIES = frozenset({"PARENT_MESSAGE_NT"})


class NotificationWatcher:
    """
    Hỏi `/ipc/notifications` định kỳ và trả về các thông báo MỚI, kèm cờ `front` (có nên đưa cửa sổ lên không).
    - Lần đầu: chỉ hiện thông báo khởi động (`STARTUP_NT1`, NT1); phần còn lại coi là đã xem (tránh dồn thông báo cũ).
    - Không hiện trùng (khử trùng theo ts + nội dung); đưa cửa sổ lên tối đa 1 lần / `front_cooldown_sec` giây để
      không làm gián đoạn trẻ liên tục.
    """

    def __init__(self, front_cooldown_sec: float = 20.0):
        self._since = 0
        self._seen: set = set()
        self._first = True
        self._last_front = 0.0
        self._cooldown = float(front_cooldown_sec)

    def poll(self, client: Optional[LocalIPCClient], now: Optional[float] = None) -> List[Dict[str, Any]]:
        if client is None:
            return []
        now = time.time() if now is None else now
        items = client.get_notifications(max(0, self._since - 1))
        fresh: List[Dict[str, Any]] = []
        for item in items:
            key = (int(item.get("ts", 0)), str(item.get("title", "")), str(item.get("message", "")))
            if key in self._seen:
                continue
            self._seen.add(key)
            self._since = max(self._since, key[0])
            if self._first and item.get("category") != "STARTUP_NT1":
                continue
            fresh.append(dict(item))
        self._first = False
        if len(self._seen) > 500:
            self._seen = set(list(self._seen)[-250:])
        wants_front = any(n.get("category") in FRONT_CATEGORIES for n in fresh)
        urgent = any(n.get("category") in URGENT_CATEGORIES for n in fresh)
        front_now = wants_front and (urgent or (now - self._last_front) >= self._cooldown)
        if front_now:
            self._last_front = now
        for n in fresh:
            n["front"] = bool(front_now and n.get("category") in FRONT_CATEGORIES)
        return fresh


# ------------------------------------------------------------------------------
# js_api của pywebview
# ------------------------------------------------------------------------------
class ChildWindowController:
    """Mọi phương thức public là API gọi được từ JavaScript (window.pywebview.api.*)."""

    def __init__(self, client: Optional[LocalIPCClient] = None, ipc_file: Optional[str] = None, device_name: str = ""):
        self._client = client
        self._ipc_file = ipc_file
        self._device_name = device_name or socket.gethostname()
        self._local_requests: List[Dict[str, Any]] = []
        self._notice: Optional[Dict[str, str]] = None
        self._state: Dict[str, Any] = empty_state(self._device_name)
        self._watcher = NotificationWatcher()

    # -- nội bộ --
    def _ensure_client(self) -> Optional[LocalIPCClient]:
        if self._client is None:
            self._client = connect_client(self._ipc_file)
        return self._client

    def _rebuild(self) -> Dict[str, Any]:
        client = self._ensure_client()
        status = client.get_status() if client else {}
        if not status:
            self._client = None  # agent dừng / khởi động lại / token đổi: lần sau đọc lại ipc.json
            self._state = empty_state(self._device_name)
            self._state["agent"]["notice"] = {
                "type": "error",
                "text": "Chưa kết nối được với dịch vụ OpenGuard Kids trên máy này. Hãy nhờ Bố/Mẹ kiểm tra dịch vụ.",
            }
            self._state["requestsHistory"] = list(self._local_requests)
            return self._state
        self._state = build_view_state(
            status=status,
            my_day=client.get_my_day_report(),
            blocked=client.get_blocked(),
            audit=client.get_audit(),
            device_name=self._device_name,
            local_requests=self._local_requests,
            notice=self._notice,
            agent_requests=client.get_requests(),
            reminders=client.get_reminders(),
            tasks=client.get_tasks(),
            messages=client.get_messages(),
        )
        return self._state

    # -- API cho JavaScript --
    def get_state(self) -> Dict[str, Any]:
        return self._rebuild()

    def poll_notifications(self) -> List[Dict[str, Any]]:
        """Thông báo mới của agent (NT1/NT3/NT4) để vỏ giao diện hiện toast / đưa cửa sổ lên. Không ném lỗi."""
        try:
            return self._watcher.poll(self._ensure_client())
        except Exception:
            return []

    def refresh_state(self) -> Dict[str, Any]:
        return {"ok": True, "state": self._rebuild()}

    def pair_device(self, code: str, device_name: str) -> Dict[str, Any]:
        clean_code = (code or "").strip().upper()
        clean_name = (device_name or "").strip() or self._device_name
        if len(clean_code) != 8:
            return {"ok": False, "message": "Mã ghép đôi phải gồm đúng 8 ký tự.", "state": self._state}
        client = self._ensure_client()
        if client is None:
            return {"ok": False, "message": "Chưa kết nối được dịch vụ OpenGuard Kids trên máy này.", "state": self._rebuild()}
        status_code, body = client.pair(clean_code, clean_name)
        if status_code != 201:
            return {"ok": False, "message": _error_message(body, "Ghép đôi không thành công."), "state": self._rebuild()}
        self._device_name = clean_name
        self._notice = {"type": "success", "text": f"Đã ghép đôi máy '{clean_name}' với Bố/Mẹ."}
        return {"ok": True, "state": self._rebuild()}

    # -- Tính năng nâng cao: nhắc nhở (NC-4), nhiệm vụ (NC-7), giờ tập trung (NC-6) --
    def _call_feature(self, fn_name: str, *args: Any, ok_text: str = "") -> Dict[str, Any]:
        """Gọi một hành động IPC; lỗi (400/403) trả thông điệp thân thiện từ agent. Luôn trả trạng thái mới nhất."""
        client = self._ensure_client()
        if client is None:
            return {"ok": False, "message": "Chưa kết nối được dịch vụ OpenGuard Kids trên máy này.", "state": self._rebuild()}
        status_code, body = getattr(client, fn_name)(*args)
        if status_code not in (200, 201):
            return {"ok": False, "message": _error_message(body, "Chưa làm được, con thử lại sau nhé."), "state": self._rebuild()}
        if ok_text:
            self._notice = {"type": "success", "text": ok_text}
        return {"ok": True, "state": self._rebuild()}

    def add_reminder(self, title: str, minutes: Any) -> Dict[str, Any]:
        digits = "".join(ch for ch in str(minutes) if ch.isdigit())
        return self._call_feature(
            "add_reminder", (title or "").strip(), int(digits) if digits else 0,
            ok_text="Đã đặt nhắc nhở. Nhắc nhở này chỉ lưu trên máy này, Bố/Mẹ không xem được.",
        )

    def finish_reminder(self, reminder_id: Any) -> Dict[str, Any]:
        return self._call_feature("finish_reminder", reminder_id)

    def ack_message(self, message_id: Any, reply: str) -> Dict[str, Any]:
        return self._call_feature("ack_message", message_id, reply, ok_text="Đã báo cho Bố/Mẹ là con đã đọc lời nhắn.")

    def unread_message_count(self) -> int:
        client = self._ensure_client()
        return len(client.get_messages()) if client else 0

    def claim_task(self, task_id: Any, note: str = "") -> Dict[str, Any]:
        return self._call_feature("claim_task", task_id, (note or "").strip(),
                                  ok_text="Đã báo Bố/Mẹ. Con chờ Bố/Mẹ xem và thưởng nhé!")

    def start_focus(self, minutes: Any) -> Dict[str, Any]:
        digits = "".join(ch for ch in str(minutes) if ch.isdigit())
        return self._call_feature("start_focus", int(digits) if digits else 0)

    def stop_focus(self) -> Dict[str, Any]:
        return self._call_feature("stop_focus")

    def dismiss_notice(self) -> Dict[str, Any]:
        self._notice = None
        return {"ok": True, "state": self._rebuild()}

    def send_child_request(self, req_type: str, value: str, reason: str) -> Dict[str, Any]:
        clean_value = (value or "").strip()
        clean_reason = (reason or "").strip()
        if req_type == "TIME_EXTENSION":
            digits = "".join(ch for ch in clean_value if ch.isdigit())
            minutes = int(digits) if digits else 15
            ipc_type, subject = "TIME_EXTENSION", str(minutes)
            title = f"Xin thêm {minutes} phút"
            clean_reason = clean_reason or "Con cần thêm thời gian để hoàn thành bài tập ạ."
        else:
            if not clean_value:
                return {"ok": False, "message": "Hãy nhập tên trang web cần mở.", "state": self._state}
            ipc_type, subject = "UNBLOCK_DOMAIN", clean_value
            title = f'Xin mở "{clean_value}"'
            clean_reason = clean_reason or "Con nghĩ trang này phục vụ học tập nhưng bị chặn nhầm ạ."

        client = self._ensure_client()
        if client is None:
            return {"ok": False, "message": "Chưa kết nối được dịch vụ OpenGuard Kids trên máy này.", "state": self._rebuild()}
        status_code, body = client.send_child_request(ipc_type, subject, clean_reason)
        if status_code != 201:
            return {"ok": False, "message": _error_message(body, "Chưa gửi được yêu cầu, con thử lại sau nhé."), "state": self._rebuild()}

        self._local_requests.insert(
            0,
            {
                "id": f"req_{int(time.time() * 1000)}",
                "type": req_type,
                "title": title,
                "value": subject,
                "reason": clean_reason,
                "createdAt": _fmt_time(time.time()),
                "status": "PENDING",
                "parentReply": "",
            },
        )
        del self._local_requests[50:]
        self._notice = {"type": "success", "text": f'Đã gửi "{title}" cho Bố/Mẹ. Con chờ Bố/Mẹ trả lời nhé.'}
        return {"ok": True, "state": self._rebuild()}

