# File: agent/tray_ui/Desktop_ui/agent_controller.py
import datetime
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# Tự động thêm cả thư mục Desktop_ui, tray_ui và agent vào sys.path
_CURRENT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _CURRENT_DIR.parent
_AGENT_DIR = _PARENT_DIR.parent
for _p in (str(_CURRENT_DIR), str(_PARENT_DIR), str(_AGENT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agent_state import INITIAL_AGENT_STATE
from tray_manager import LocalIPCClient, TrayUIManager


CATEGORY_NAME_MAP = {
    "inappropriate": ("Nội dung không phù hợp", "Ngăn chặn trang web người lớn, độc hại"),
    "gambling": ("Cờ bạc & Cá cược", "Ngăn chặn cá độ, cờ bạc trực tuyến"),
    "games": ("Trò chơi trực tuyến", "Giới hạn thời gian chơi game"),
    "social": ("Mạng xã hội", "Hạn chế mạng xã hội trong giờ học"),
    "doh": ("DNS mã hóa ngoài", "Bắt buộc đi qua bộ lọc gia đình"),
    "education": ("Giáo dục & Học tập", "Cho phép phục vụ học tập"),
}


class DesktopAgentController:
    """Điều phối trạng thái giao diện chính, kết nối LocalIPCClient, Local Cache và REST API."""

    def __init__(
        self,
        tray_manager: TrayUIManager,
        ipc_client: LocalIPCClient,
        server_api_base: str = "http://127.0.0.1:8000/api/v1",
        on_minimize_to_tray: Optional[Callable[[], Dict[str, Any]]] = None,
    ):
        self.tray_manager = tray_manager
        self.ipc_client = ipc_client
        self.server_api_base = server_api_base.rstrip("/")
        self.state: Dict[str, Any] = json.loads(json.dumps(INITIAL_AGENT_STATE))
        self._on_minimize_to_tray = on_minimize_to_tray
        self._last_backend_poll = 0.0

        # Nạp dữ liệu thực tế từ máy tính và CSDL cục bộ ngay khi khởi động
        self.refresh_from_sources()

    def _call_backend(
        self, method: str, path: str, payload: Optional[Any] = None, headers: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, Any]]:
        url = f"{self.server_api_base}{path}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        all_headers = {"Content-Type": "application/json"}
        if headers:
            all_headers.update(headers)
        req = urllib.request.Request(
            url,
            data=body,
            headers=all_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None

    def refresh_from_sources(self) -> Dict[str, Any]:
        """Đồng bộ toàn diện trạng thái UI với: CSDL Cache cục bộ SQLite, IPC Agent và Backend."""
        try:
            from local_cache.cache_manager import LocalAgentCache
            cache = LocalAgentCache()
        except Exception:
            return self.state

        # 1. Thông tin thiết bị & Ghép đôi
        creds = cache.load_device_credentials()
        if creds:
            device_id = creds["device_id"]
            child_id = int(creds["child_id"])
            device_name = creds.get("device_name", "PC-CuaCon")
            self.state["agent"]["device"] = {
                "deviceId": device_id,
                "childId": child_id,
                "deviceName": device_name,
                "policyVersion": 1,
            }
            self.state["child"]["device"]["name"] = device_name
            self.state["agent"]["wsConnected"] = True
        else:
            self.state["agent"]["device"] = None
            self.state["agent"]["wsConnected"] = False

        # 2. Thông tin chính sách (Curfew, Danh mục web, Hạn mức thời gian)
        policy = cache.load_cached_policy()
        today_limit_minutes = 60
        if policy:
            self.state["policies"]["curfewStart"] = policy.get("curfew_start", "22:00")
            self.state["policies"]["curfewEnd"] = policy.get("curfew_end", "06:00")
            is_weekend = datetime.datetime.now().weekday() >= 5
            today_limit_minutes = int(
                policy.get("weekend_limit_minutes", 120)
                if is_weekend
                else policy.get("weekday_limit_minutes", 60)
            )

            # Danh mục chặn
            active_cats = policy.get("active_categories", {})
            cats_list = []
            for cat_id, is_blocked in active_cats.items():
                name, reason = CATEGORY_NAME_MAP.get(cat_id, (cat_id.capitalize(), "Chính sách của Bố/Mẹ"))
                cats_list.append({
                    "id": cat_id,
                    "name": name,
                    "status": "BLOCK" if is_blocked else "ALLOW",
                    "reason": reason,
                })
            if cats_list:
                self.state["webCategories"] = cats_list

        # 3. Thông tin thời gian sử dụng thực tế từ ScreenTime / UsageState
        usage = cache.load_usage_state()
        if usage:
            ent_used_sec = usage.get("entertainment_seconds_used", 0)
            study_used_sec = usage.get("study_seconds_used", 0)
            extra_min = usage.get("extra_minutes_granted", 0)
            self.state["child"]["screenTime"]["entertainmentUsedMinutes"] = round(ent_used_sec / 60)
            self.state["child"]["screenTime"]["entertainmentLimitMinutes"] = today_limit_minutes + extra_min
            self.state["child"]["screenTime"]["studyUsedMinutes"] = round(study_used_sec / 60)

        # 4. IPC Trạng thái thời gian thực từ Agent Orchestrator (nếu IPC đang chạy)
        try:
            if self.ipc_client:
                code, live_status = self.ipc_client.get_status()
                if code == 200 and isinstance(live_status, dict):
                    self.state["agent"]["wsConnected"] = bool(live_status.get("websocket_connected", False))
                    self.state["agent"]["locked"] = bool(live_status.get("is_locked_by_parent", False))
                    rem_sec = live_status.get("remaining_entertainment_seconds")
                    if rem_sec is not None:
                        ent_used_sec = live_status.get("entertainment_used_seconds", 0)
                        self.state["child"]["screenTime"]["entertainmentUsedMinutes"] = round(ent_used_sec / 60)
        except Exception:
            pass

        # 5. Sự kiện DNS và Domain gần nhất từ SQLite offline_events
        try:
            with cache._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT type, subject, ts, duration_sec
                    FROM offline_events
                    WHERE type IN ('blocked_domain', 'domain_query')
                    ORDER BY id DESC
                    LIMIT 20;
                    """
                ).fetchall()
                if rows:
                    events = []
                    for r in rows:
                        is_blk = r["type"] == "blocked_domain"
                        t_str = datetime.datetime.fromtimestamp(r["ts"]).strftime("%H:%M:%S")
                        events.append({
                            "domain": r["subject"],
                            "time": t_str,
                            "action": "BLOCKED" if is_blk else "ALLOWED",
                            "reason": "Bị chặn theo chính sách gia đình" if is_blk else "Đã phân giải an toàn",
                            "ruleBy": "Bố/Mẹ" if is_blk else "Hệ thống",
                        })
                    self.state["dnsRecentEvents"] = events
        except Exception:
            pass

        # 6. Lịch sử yêu cầu xin giờ / mở web: Lấy từ Backend (nếu có token) và hợp nhất với SQLite cục bộ
        now_ts = time.time()
        if creds and creds.get("access_token") and (now_ts - self._last_backend_poll > 2.5):
            self._last_backend_poll = now_ts
            try:
                headers = {"Authorization": f"Bearer {creds['access_token']}"}
                child_id = int(creds["child_id"])
                summary = self._call_backend("GET", f"/reports/{child_id}/summary?period=day", headers=headers)
                if summary and "unlock_requests" in summary:
                    if summary.get("child_name"):
                        self.state["child"]["name"] = summary["child_name"]
                    server_reqs = summary["unlock_requests"]
                    synced_history = []
                    for req in server_reqs:
                        req_type = req.get("request_type", "TIME_EXTENSION")
                        subj = req.get("subject", "")
                        if req_type == "TIME_EXTENSION":
                            title = f"Xin thêm {subj} phút"
                        else:
                            title = f'Xin mở "{subj}"'
                        synced_history.append({
                            "id": f"req_{req.get('id')}",
                            "type": req_type,
                            "title": title,
                            "value": subj,
                            "reason": req.get("reason", ""),
                            "createdAt": req.get("created_at", "Hôm nay"),
                            "status": req.get("status", "PENDING"),
                            "parentReply": req.get("parent_response_note") or "",
                        })
                    self.state["requestsHistory"] = synced_history
            except Exception:
                pass

        return self.state

    def get_state(self) -> Dict[str, Any]:
        return self.state

    def get_latest_state(self) -> Dict[str, Any]:
        """Được gọi định kỳ bởi JavaScript trong WebView để đồng bộ dữ liệu trực tiếp."""
        self.refresh_from_sources()
        return {"ok": True, "state": self.state}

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

        ipc_success = False
        device_id = None
        child_id = None

        # 1. Thử ghép đôi qua kênh IPC cục bộ của Agent (nếu Agent đang chạy)
        try:
            if self.ipc_client:
                code_status, data = self.ipc_client.pair(clean_code, clean_name)
                if code_status in (200, 201) and data.get("ok"):
                    ipc_success = True
                    device_id = data.get("device_id")
                    child_id = data.get("child_id")
        except Exception:
            pass

        # 2. Nếu IPC chưa chạy hoặc thất bại, gọi trực tiếp API Backend
        if not ipc_success:
            res = self._call_backend(
                "POST",
                "/enroll/pair",
                {
                    "code": clean_code,
                    "device_name": clean_name,
                    "device_fingerprint": f"desktop-{int(time.time())}",
                },
            )
            if res and res.get("device_id"):
                device_id = res.get("device_id")
                child_id = res.get("child_id", 1)
                try:
                    from local_cache.cache_manager import LocalAgentCache
                    cache = LocalAgentCache()
                    cache.save_device_credentials(
                        device_id=device_id,
                        child_id=child_id,
                        device_name=clean_name,
                        access_token=res.get("access_token", ""),
                        refresh_token=res.get("refresh_token", ""),
                        hmac_secret=res.get("hmac_secret", ""),
                    )
                except Exception:
                    pass

        if not device_id:
            return {"ok": False, "message": "Mã ghép đôi không hợp lệ hoặc đã hết hạn (10 phút). Vui lòng tạo mã mới bên Bố/Mẹ."}

        self.refresh_from_sources()
        self.state["agent"]["notice"] = {
            "type": "success",
            "text": f"Đã ghép đôi máy '{clean_name}' với Bố/Mẹ thành công!",
        }
        return {"ok": True, "state": self.state}

    def unpair_device(self) -> Dict[str, Any]:
        self.state["agent"]["device"] = None
        self.state["agent"]["wsConnected"] = False
        self.state["agent"]["locked"] = False
        self.state["agent"]["notice"] = None
        try:
            from local_cache.cache_manager import LocalAgentCache
            cache = LocalAgentCache()
            cache.wipe_all_activity_data()
        except Exception:
            pass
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
        """Gửi yêu cầu xin thêm giờ hoặc xin mở web. Đảm bảo CHỈ gửi qua 1 kênh duy nhất để không bị trùng (double)."""
        clean_value = str(value if value is not None else "").strip()
        clean_reason = str(reason if reason is not None else "").strip()
        ipc_sent = False

        if req_type == "TIME_EXTENSION":
            minutes = int("".join(filter(str.isdigit, clean_value)) or 15)
            title = f"Xin thêm {minutes} phút"
            final_reason = clean_reason or "Con cần thêm thời gian làm xong bài tập nhóm ạ."
            # Kênh 1: Gửi qua IPC tới Agent
            try:
                if self.tray_manager:
                    code, _ = self.tray_manager.request_more_time(minutes=minutes, reason=final_reason)
                    if code in (200, 201):
                        ipc_sent = True
            except Exception:
                pass
        else:
            title = f'Xin mở "{clean_value}"'
            final_reason = clean_reason or "Con nghĩ trang này phục vụ học tập nhưng bị chặn nhầm ạ."
            # Kênh 1: Gửi qua IPC tới Agent
            try:
                if self.tray_manager:
                    code, _ = self.tray_manager.report_misblocked_domain(domain=clean_value, reason=final_reason)
                    if code in (200, 201):
                        ipc_sent = True
            except Exception:
                pass

        # Kênh 2: CHỈ gọi REST API trực tiếp nếu IPC chưa gửi thành công (TRÁNH GỬI TRÙNG 2 LẦN)
        if not ipc_sent:
            try:
                from local_cache.cache_manager import LocalAgentCache
                cache = LocalAgentCache()
                creds = cache.load_device_credentials()
                if creds and creds.get("access_token"):
                    subj = str(minutes) if req_type == "TIME_EXTENSION" else clean_value
                    payload = {
                        "device_id": creds["device_id"],
                        "child_id": int(creds["child_id"]),
                        "request_type": req_type if req_type == "TIME_EXTENSION" else "UNBLOCK_DOMAIN",
                        "subject": subj,
                        "reason": final_reason,
                    }
                    headers = {"Authorization": f"Bearer {creds['access_token']}"}
                    self._call_backend("POST", "/requests", payload, headers=headers)
            except Exception:
                pass

        # Cập nhật danh sách hiển thị trên giao diện máy con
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

        # Tránh trùng item tạm trong state nếu vừa bấm
        existing = [r for r in self.state.get("requestsHistory", []) if r.get("title") == title and r.get("status") == "PENDING"]
        if not existing:
            self.state["requestsHistory"].insert(0, new_req)

        self.state["agent"]["notice"] = {
            "type": "success",
            "text": f'Đã gửi yêu cầu "{title}" tới Bố/Mẹ thành công.',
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
        self._controller.refresh_from_sources()
        st_data = self._controller.get_state()
        st = st_data.get("child", {}).get("screenTime", {})
        rem = max(
            0,
            st.get("entertainmentLimitMinutes", 60) - st.get("entertainmentUsedMinutes", 0),
        )
        dev_name = st_data.get("child", {}).get("device", {}).get("name", "PC-PhongHoc")
        return {"remaining": rem, "deviceName": dev_name}
