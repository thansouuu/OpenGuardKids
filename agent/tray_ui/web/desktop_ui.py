# File: agent/tray_ui/web/desktop_ui.py
"""
Ứng dụng cửa sổ Desktop độc lập cho Máy của Trẻ (OGK-Agent — Tray UI).
- Kết xuất cửa sổ Desktop bằng `pywebview` (giao diện chuẩn ChildAgent.jsx).
- Đã loại bỏ hoàn toàn nút và chức năng chuyển sang chế độ Phụ huynh.
- Kết nối trực tiếp với LocalIPCServer, LocalIPCClient, TrayUIManager (Mục 2.2, NT1-NT6, F5).
"""

import sys
from pathlib import Path

# Đưa thư mục cha (tray_ui) vào sys.path để Python nhận diện được tray_manager
CURRENT_DIR = Path(__file__).resolve().parent
PARENT_DIR = CURRENT_DIR.parent
if str(PARENT_DIR) not in sys.path:
    sys.path.insert(0, str(PARENT_DIR))

# Bây giờ bạn có thể import bình thường
from tray_manager import (
    LocalIPCClient,
    LocalIPCServer,
    TrayUIManager,
)

import webview
import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional
import webview

from ..tray_manager import (
    LocalIPCClient,
    LocalIPCServer,
    TrayUIManager,
)


# Dữ liệu khởi tạo trên máy con (đồng bộ cấu trúc với mockData.js & ChildAgent.jsx)
INITIAL_AGENT_STATE: Dict[str, Any] = {
    "parent": {"name": "Nguyễn Thị Mai"},
    "child": {
        "id": 1,
        "name": "Bé An (Lớp 8)",
        "device": {"name": "PC-PhongHoc", "isOnline": True},
        "screenTime": {
            "entertainmentUsedMinutes": 45,
            "entertainmentLimitMinutes": 60,
            "studyUsedMinutes": 130,
        },
    },
    "policies": {"curfewStart": "22:00", "curfewEnd": "06:00"},
    "agent": {
        "device": None,
        "wsConnected": False,
        "locked": False,
        "notice": None,
    },
    "allowedSchedules": [
        {
            "id": "sched_study",
            "title": "Phần mềm học tập",
            "timeRange": "Cả ngày tới 21:00",
            "status": "Đang mở",
            "category": "STUDY",
        },
        {
            "id": "sched_ent",
            "title": "Giải trí",
            "timeRange": "Tối đa 60 phút/ngày",
            "status": "Sắp hết",
            "category": "ENTERTAINMENT",
        },
        {
            "id": "sched_game",
            "title": "Game",
            "timeRange": "Mở lại T7 lúc 19:00",
            "status": "Đang đóng",
            "category": "GAME",
        },
    ],
    "dnsRecentEvents": [
        {
            "domain": "bet88.com",
            "time": "14:20:15",
            "action": "BLOCKED",
            "reason": "Danh mục Cờ bạc độc hại",
            "ruleBy": "Nguyễn Thị Mai",
        },
        {
            "domain": "gamevui.vn",
            "time": "14:21:10",
            "action": "BLOCKED",
            "reason": "Tạm khóa trong khung giờ học bài",
            "ruleBy": "Nguyễn Thị Mai",
        },
        {
            "domain": "google.com",
            "time": "14:22:05",
            "action": "SAFESEARCH",
            "reason": "Ép IP VIP tìm kiếm an toàn",
            "ruleBy": "Hệ thống mặc định",
        },
        {
            "domain": "chinhphu.vn",
            "time": "14:25:30",
            "action": "ALLOWED",
            "reason": "Danh sách miễn trừ cố định",
            "ruleBy": "Hệ thống ưu tiên",
        },
        {
            "domain": "hcmus.edu.vn",
            "time": "14:30:10",
            "action": "ALLOWED",
            "reason": "Cổng thông tin trường học",
            "ruleBy": "Hệ thống ưu tiên",
        },
    ],
    "webCategories": [
        {
            "id": "adult",
            "name": "Nội dung người lớn",
            "status": "BLOCK",
            "reason": "Không phù hợp với lứa tuổi học sinh",
        },
        {
            "id": "gambling",
            "name": "Cờ bạc",
            "status": "BLOCK",
            "reason": "Ngăn chặn cá cược và lừa đảo trên mạng",
        },
        {
            "id": "violence",
            "name": "Bạo lực",
            "status": "BLOCK",
            "reason": "Bảo vệ tâm lý và sự phát triển lành mạnh",
        },
        {
            "id": "social",
            "name": "Mạng xã hội",
            "status": "LIMIT",
            "reason": "Hạn chế trong giờ học để con tập trung",
        },
    ],
    "policyChangeLogs": [
        {
            "id": "log_1",
            "time": "Hôm nay, 08:30",
            "actor": "Nguyễn Thị Mai",
            "action": "Đặt giới hạn giải trí 60 phút/ngày",
        },
        {
            "id": "log_2",
            "time": "Hôm qua, 21:15",
            "actor": "Nguyễn Thị Mai",
            "action": "Bật chế độ tìm kiếm an toàn SafeSearch & YouTube Hạn chế",
        },
    ],
    "requestsHistory": [
        {
            "id": "req_9921",
            "type": "TIME_EXTENSION",
            "title": "Xin thêm 15 phút",
            "value": "15 phút",
            "reason": "Con cần thêm 15 phút để hoàn thành bài nộp cho thầy",
            "createdAt": "5 phút trước",
            "status": "PENDING",
            "parentReply": "",
        },
        {
            "id": "req_9918",
            "type": "UNBLOCK_WEB",
            "title": 'Xin mở "puzzle-kids.com"',
            "value": "puzzle-kids.com",
            "reason": "Con đã làm xong bài tập rồi ạ.",
            "createdAt": "Hôm qua",
            "status": "APPROVED",
            "parentReply": "Mẹ đồng ý mở cho con giải trí 30 phút nhé.",
        },
    ],
}


class DesktopAgentController:
    """
    Điều phối trạng thái của giao diện Máy con, kết nối LocalIPCClient (127.0.0.1)
    và gọi REST API tới OGK-Server nếu máy chủ đang bật.
    """

    def __init__(
        self,
        tray_manager: TrayUIManager,
        ipc_client: LocalIPCClient,
        server_api_base: str = "http://127.0.0.1:8000/api",
    ):
        self.tray_manager = tray_manager
        self.ipc_client = ipc_client
        self.server_api_base = server_api_base.rstrip("/")
        self.state: Dict[str, Any] = json.loads(json.dumps(INITIAL_AGENT_STATE))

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

    # --- Các phương thức giao tiếp với pywebview (js_api) ---

    def get_state(self) -> Dict[str, Any]:
        return self.state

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


# ==============================================================================
# GIAO DIỆN CỬA SỔ DESKTOP PYWEBVIEW (CHUẨN CHILDAGENT.JSX)
# ==============================================================================

def build_pywebview_html(initial_state: Dict[str, Any]) -> str:
    state_json = json.dumps(initial_state, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OpenGuard Kids — Người Bạn Đồng Hành (Máy của Trẻ)</title>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="min-h-screen bg-[#f8fafc] text-slate-800 flex font-sans select-none overflow-x-hidden">
  <!-- SIDEBAR DỌC BÊN TRÁI (ĐỒNG BỘ CHILDAGENT.JSX) -->
  <aside id="sidebar" class="w-64 bg-white border-r border-slate-200 flex flex-col justify-between transition-all duration-200 shrink-0">
    <div>
      <div class="h-16 px-4 flex items-center gap-3 border-b border-slate-100">
        <div class="w-10 h-10 rounded-xl bg-teal-50 border border-teal-100 flex items-center justify-center text-teal-600 shrink-0 font-bold text-lg">
          🛡️
        </div>
        <div class="sidebar-label overflow-hidden">
          <div class="font-bold text-sm text-slate-900 leading-tight truncate">OpenGuard Kids</div>
          <div class="text-[11px] text-slate-400 truncate">Người Bạn Đồng Hành</div>
        </div>
      </div>

      <div class="p-3 space-y-5">
        <!-- NHÓM 1 -->
        <div>
          <div class="sidebar-label px-3 mb-2 text-[10px] font-bold tracking-wider uppercase text-slate-400">CHỨC NĂNG CHÍNH</div>
          <div class="space-y-1">
            <button onclick="setTab('overview')" id="tabbtn-overview" class="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative bg-slate-100 text-slate-900 font-semibold">
              <span id="bar-overview" class="absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="flex items-center gap-3 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center shrink-0">⏰</div>
                <div class="sidebar-label overflow-hidden">
                  <div class="text-xs font-bold leading-snug truncate">Thời gian hôm nay</div>
                  <div class="text-[10px] text-slate-400 truncate">Quỹ giờ & khung giờ mở</div>
                </div>
              </div>
            </button>

            <button onclick="setTab('blocked_websites')" id="tabbtn-blocked_websites" class="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative text-slate-600 hover:bg-slate-50">
              <span id="bar-blocked_websites" class="hidden absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="flex items-center gap-3 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center shrink-0">🌐</div>
                <div class="sidebar-label overflow-hidden">
                  <div class="text-xs font-bold leading-snug truncate">Website bị chặn</div>
                  <div class="text-[10px] text-slate-400 truncate">Danh sách tên miền & lý do</div>
                </div>
              </div>
              <span id="badge-blocked" class="sidebar-label bg-rose-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">0</span>
            </button>

            <button onclick="setTab('logs')" id="tabbtn-logs" class="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative text-slate-600 hover:bg-slate-50">
              <span id="bar-logs" class="hidden absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="flex items-center gap-3 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center shrink-0">📜</div>
                <div class="sidebar-label overflow-hidden">
                  <div class="text-xs font-bold leading-snug truncate">Nhật ký & Báo cáo chung</div>
                  <div class="text-[10px] text-slate-400 truncate">Con và Bố/Mẹ cùng xem</div>
                </div>
              </div>
              <span id="badge-pending" class="sidebar-label bg-rose-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">0</span>
            </button>
          </div>
        </div>

        <!-- NHÓM 2 -->
        <div>
          <div class="sidebar-label px-3 mb-2 text-[10px] font-bold tracking-wider uppercase text-slate-400">GỬI YÊU CẦU TỚI BỐ MẸ</div>
          <div class="space-y-1">
            <button onclick="openRequestModal()" class="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left text-slate-600 hover:bg-slate-50 transition cursor-pointer">
              <div class="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">✋</div>
              <div class="sidebar-label overflow-hidden">
                <div class="text-xs font-bold leading-snug truncate">Xin thêm giờ</div>
                <div class="text-[10px] text-slate-400 truncate">Gửi yêu cầu kèm lý do</div>
              </div>
            </button>
            <button onclick="openUnblockModal('scratch.mit.edu')" class="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left text-slate-600 hover:bg-slate-50 transition cursor-pointer">
              <div class="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center shrink-0">🚩</div>
              <div class="sidebar-label overflow-hidden">
                <div class="text-xs font-bold leading-snug truncate">Báo trang chặn nhầm</div>
                <div class="text-[10px] text-slate-400 truncate">Xin mở trang web học tập</div>
              </div>
            </button>
          </div>
        </div>

        <!-- NHÓM 3 -->
        <div>
          <div class="sidebar-label px-3 mb-2 text-[10px] font-bold tracking-wider uppercase text-slate-400">TÌNH HUỐNG DEMO</div>
          <div class="space-y-1">
            <button onclick="setTab('blocked')" id="tabbtn-blocked" class="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative text-slate-600 hover:bg-slate-50">
              <span id="bar-blocked" class="hidden absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center shrink-0">🛑</div>
              <div class="sidebar-label overflow-hidden">
                <div class="text-xs font-bold leading-snug truncate">Trang giải thích khi chặn</div>
                <div class="text-[10px] text-slate-400 truncate">Khi mở trang ngoài giờ</div>
              </div>
            </button>
            <button onclick="setTab('lockscreen')" id="tabbtn-lockscreen" class="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative text-slate-600 hover:bg-slate-50">
              <span id="bar-lockscreen" class="hidden absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">📞</div>
              <div class="sidebar-label overflow-hidden">
                <div class="text-xs font-bold leading-snug truncate">Màn hình hết giờ & Khẩn cấp</div>
                <div class="text-[10px] text-slate-400 truncate">Luôn mở tổng đài 111</div>
              </div>
            </button>
          </div>
        </div>
      </div>
    </div>

    <div id="sidebar-footer" class="sidebar-label p-4 m-3 rounded-xl bg-slate-50 border border-slate-200/80 text-[11px] text-slate-500 space-y-1">
      <div class="font-semibold text-slate-700 flex items-center gap-1.5">
        <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
        <span id="sb-device-name">PC-PhongHoc</span>
      </div>
      <div>Hồ sơ: <span id="sb-child-name">Bé An (Lớp 8)</span></div>
    </div>
  </aside>

  <!-- KHU VỰC NỘI DUNG BÊN PHẢI -->
  <div class="flex-1 flex flex-col min-w-0 justify-between">
    <!-- HEADER TRẮNG CỦA MÁY CON -->
    <header class="h-16 bg-white border-b border-slate-200 px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
      <div class="flex items-center gap-3">
        <button onclick="toggleSidebar()" class="w-7 h-7 rounded-full border border-slate-200 flex items-center justify-center text-slate-500 hover:bg-slate-50 cursor-pointer" title="Thu gọn / Mở rộng menu">
          <span id="collapse-arrow">◀</span>
        </button>
        <div>
          <div class="font-bold text-sm md:text-base text-slate-900">
            Người Bạn Đồng Hành — Máy của <span id="hdr-child-name">Bé An (Lớp 8)</span>
          </div>
          <div class="text-[11px] text-slate-400 hidden sm:block">
            Thiết bị: <span id="hdr-device-name">PC-PhongHoc</span> • Đang hoạt động công khai cùng gia đình
          </div>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <span class="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-teal-50 border border-teal-200 text-teal-700 text-xs font-bold">
          <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          Đang chạy công khai (NT1)
        </span>
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-full bg-teal-100 text-teal-700 font-bold text-xs flex items-center justify-center">BA</div>
          <div class="hidden md:block leading-tight">
            <div id="hdr-child-upper" class="font-bold text-xs text-slate-800 uppercase">BÉ AN (LỚP 8)</div>
            <div class="text-[11px] text-slate-400">Còn <span id="hdr-remaining">15</span>p giải trí</div>
          </div>
        </div>
      </div>
    </header>

    <!-- MAIN CONTENT -->
    <main class="max-w-4xl w-full mx-auto p-6 space-y-5 flex-1">
      <!-- KHUNG GHÉP ĐÔI 8 KÝ TỰ HOẶC TRẠNG THÁI WEBSOCKET -->
      <div id="pairing-container"></div>

      <!-- THÔNG BÁO TỪ HỆ THỐNG / BỐ MẸ -->
      <div id="notice-container" class="hidden"></div>

      <!-- BANNER KHỞI ĐỘNG MINH BẠCH (NT1) -->
      <div id="startup-notice" class="bg-white border border-teal-200 rounded-2xl p-4 flex items-center justify-between gap-4 shadow-sm">
        <div class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center shrink-0">✨</div>
          <div class="text-xs text-slate-600">
            <strong class="text-slate-800">Xin chào <span id="welcome-name">Bé An (Lớp 8)</span>!</strong> Phần mềm Người Bạn Đồng Hành đang chạy công khai để hỗ trợ con giữ thói quen dùng máy lành mạnh. Không chụp màn hình, không đọc tin nhắn riêng tư.
          </div>
        </div>
        <button onclick="document.getElementById('startup-notice').classList.add('hidden')" class="text-xs font-semibold text-slate-400 hover:text-slate-600 cursor-pointer shrink-0">Đã hiểu</button>
      </div>

      <!-- TAB 1: OVERVIEW -->
      <div id="panel-overview" class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-6">
        <div class="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-slate-100">
          <div class="flex items-center gap-5">
            <div class="relative w-24 h-24 flex items-center justify-center shrink-0">
              <svg class="w-24 h-24 -rotate-90" viewBox="0 0 88 88">
                <circle cx="44" cy="44" r="36" stroke="#f1f5f9" stroke-width="8" fill="transparent" />
                <circle id="svg-progress" cx="44" cy="44" r="36" stroke="#0d9488" stroke-width="8" stroke-dasharray="226.19" stroke-dashoffset="169.64" stroke-linecap="round" fill="transparent" />
              </svg>
              <div class="absolute inset-0 flex flex-col items-center justify-center">
                <span class="text-xl font-extrabold text-slate-900"><span id="ov-remaining">15</span>p</span>
                <span class="text-[10px] text-slate-400">còn lại hôm nay</span>
              </div>
            </div>
            <div>
              <h2 class="text-lg font-bold text-slate-900">Thời gian dùng máy hôm nay</h2>
              <p class="text-xs text-slate-500 mt-1">
                Con đã dùng <strong id="ov-used">45p</strong> giải trí trong tổng <strong id="ov-limit">60p</strong> được phép. Phần mềm sẽ nhắc trước 10 phút khi sắp hết giờ để con kịp lưu bài.
              </p>
            </div>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Hôm nay con được dùng</h3>
          <div id="schedules-list" class="space-y-2.5"></div>
        </div>

        <div class="flex flex-wrap gap-3 pt-2">
          <button onclick="openRequestModal()" class="px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold transition cursor-pointer">
            ✋ Xin thêm giờ
          </button>
          <button onclick="openUnblockModal('scratch.mit.edu')" class="px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold flex items-center gap-1.5 transition cursor-pointer">
            🚩 Con nghĩ trang này bị chặn nhầm
          </button>
          <button onclick="setTab('blocked_websites')" class="px-4 py-2.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 text-xs font-bold flex items-center gap-1.5 transition cursor-pointer">
            🌐 Xem website bị chặn (<span id="btn-blocked-count">0</span>)
          </button>
          <button onclick="setTab('logs')" class="px-4 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold transition cursor-pointer">
            📊 Xem báo cáo của con
          </button>
        </div>

        <div class="pt-4 border-t border-slate-100">
          <div class="text-[11px] font-bold uppercase text-slate-400 mb-2">↓ Tình huống Demo cho sinh viên (Bấm thử)</div>
          <div class="flex flex-wrap gap-2">
            <button onclick="setTab('blocked')" class="px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-semibold text-slate-600 cursor-pointer">
              Mở 1 trang/app ngoài giờ →
            </button>
            <button onclick="setTab('lockscreen')" class="px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-semibold text-slate-600 cursor-pointer">
              Hết giờ dùng máy →
            </button>
          </div>
        </div>
      </div>

      <!-- TAB 2: BLOCKED WEBSITES -->
      <div id="panel-blocked_websites" class="hidden space-y-5">
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 class="text-lg font-bold text-slate-900">🌐 Danh sách các website đang bị chặn (<span id="title-blocked-count">0</span>)</h2>
              <p class="text-xs text-slate-500 mt-1">Con có thể xem rõ tên miền nào đang bị chặn, lý do cụ thể từ Bố/Mẹ và gửi đề xuất mở lại nếu trang đó phục vụ việc học.</p>
            </div>
            <input id="search-blocked" oninput="renderAll()" type="text" placeholder="Tìm tên miền hoặc lý do..." class="min-w-[220px] px-3.5 py-2 rounded-xl border border-slate-200 bg-slate-50 text-xs" />
          </div>
          <div id="blocked-websites-list" class="space-y-3"></div>
        </div>

        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
          <div>
            <h3 class="font-bold text-sm text-slate-800 uppercase tracking-wider">Danh mục nội dung đang hạn chế trên máy</h3>
            <p class="text-xs text-slate-400 mt-0.5">Các nhóm trang web dưới đây đang được Bố/Mẹ bật bộ lọc bảo vệ tự động</p>
          </div>
          <div id="restricted-categories-grid" class="grid grid-cols-1 sm:grid-cols-2 gap-3"></div>
        </div>

        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
          <h3 class="font-bold text-sm text-slate-800 uppercase tracking-wider">Các website được phép truy cập</h3>
          <div id="allowed-websites-list" class="space-y-2"></div>
        </div>
      </div>

      <!-- TAB 3: EXPLAINABLE BLOCK (NT4) -->
      <div id="panel-blocked" class="hidden bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
        <div class="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center text-xl">🛑</div>
        <h2 class="text-lg font-bold text-slate-900">Trang web "<span id="blk-domain">bet88.com</span>" tạm thời không mở được</h2>
        <p class="text-xs text-slate-600">Đây không phải lỗi mạng. Trang này đang được hạn chế để bảo vệ con trên môi trường internet.</p>
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1.5">
          <div><span class="text-slate-400">Lý do:</span> <strong id="blk-reason" class="text-slate-800">Danh mục Cờ bạc độc hại</strong></div>
          <div><span class="text-slate-400">Người thiết lập quy tắc:</span> <strong id="blk-ruleby" class="text-slate-800">Nguyễn Thị Mai</strong></div>
          <div><span class="text-slate-400">Thời gian ghi nhận:</span> <span id="blk-time" class="font-mono text-slate-600">14:20:15</span></div>
        </div>
        <div class="flex flex-wrap gap-2">
          <button onclick="openUnblockModal(selectedBlocked ? selectedBlocked.domain : 'bet88.com')" class="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-bold cursor-pointer">
            Con nghĩ trang này bị chặn nhầm
          </button>
          <button onclick="setTab('blocked_websites')" class="px-4 py-2 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold cursor-pointer">
            Xem tất cả website bị chặn
          </button>
          <button onclick="setTab('overview')" class="px-4 py-2 rounded-xl bg-slate-100 text-slate-700 text-xs font-bold cursor-pointer">
            Quay lại
          </button>
        </div>
      </div>

      <!-- TAB 4: LOGS & REPORTS (NT5) -->
      <div id="panel-logs" class="hidden bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-5">
        <div>
          <h2 class="text-lg font-bold text-slate-900">Báo cáo & Nhật ký thay đổi luật (Con và Bố/Mẹ cùng xem)</h2>
          <p class="text-xs text-slate-500">Con được xem cùng bộ thống kê như Bố/Mẹ và biết rõ mỗi khi Bố/Mẹ thay đổi khung giờ hoặc thêm lý do chặn/mở web.</p>
        </div>
        <div class="space-y-2">
          <div class="text-xs font-bold uppercase text-slate-400">Nhật ký thay đổi luật của Bố/Mẹ</div>
          <div id="policy-logs-list" class="space-y-2"></div>
        </div>
        <div class="space-y-2">
          <div class="text-xs font-bold uppercase text-slate-400">Phản hồi yêu cầu gần đây</div>
          <div id="requests-history-list" class="space-y-2"></div>
        </div>
      </div>

      <!-- TAB 5: LOCKSCREEN & EMERGENCY 111 (NT6) -->
      <div id="panel-lockscreen" class="hidden bg-white rounded-2xl p-6 border border-slate-200 shadow-sm text-center space-y-4">
        <div class="w-12 h-12 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto text-xl">⏰</div>
        <h2 class="text-lg font-bold text-slate-900">Đã hết giờ giải trí hôm nay</h2>
        <p class="text-xs text-slate-500 max-w-md mx-auto">
          Các ứng dụng trò chơi đã tạm khóa để con nghỉ ngơi. Tuy nhiên, các kênh hỗ trợ khẩn cấp và cổng thông tin trường học luôn hoạt động 24/7.
        </p>
        <div class="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex flex-wrap items-center justify-center gap-3">
          <span class="font-bold">📞 Tổng đài Quốc gia Bảo vệ Trẻ em: 111 (Miễn phí)</span>
          <span>•</span>
          <span class="font-semibold">Cứu hộ khẩn cấp: 113 / 114 / 115</span>
        </div>
        <button onclick="openRequestModal()" class="px-4 py-2 rounded-xl bg-teal-600 text-white text-xs font-bold cursor-pointer">
          ✋ Xin thêm giờ với Bố/Mẹ
        </button>
      </div>
    </main>

    <!-- FOOTER KHAY HỆ THỐNG -->
    <footer class="h-10 bg-white border-t border-slate-200 px-6 flex items-center justify-between text-xs text-slate-500">
      <div class="flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
        <span class="font-semibold text-slate-700">Khay hệ thống: OpenGuard Kids Agent đang hoạt động</span>
      </div>
      <div>
        Còn <span id="ftr-remaining">15</span> phút giải trí • Giới nghiêm: <span id="ftr-curfew">22:00</span>
      </div>
    </footer>
  </div>

  <!-- MODAL XIN THÊM GIỜ -->
  <div id="modal-time" class="hidden fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4 z-50">
    <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
      <h3 class="font-bold text-base text-slate-900">Xin thêm giờ</h3>
      <p class="text-xs text-slate-500">Yêu cầu sẽ gửi tới Bố/Mẹ kèm lý do. Bố/Mẹ duyệt thì con có thêm giờ ngay.</p>
      <div class="flex gap-2" id="time-Presets">
        <button type="button" onclick="selectMinutes('15 phút')" id="minbtn-15" class="flex-1 py-2 rounded-xl text-xs font-bold border cursor-pointer bg-teal-50 border-teal-600 text-teal-800">+15 phút</button>
        <button type="button" onclick="selectMinutes('30 phút')" id="minbtn-30" class="flex-1 py-2 rounded-xl text-xs font-bold border cursor-pointer border-slate-200 text-slate-600 bg-slate-50">+30 phút</button>
        <button type="button" onclick="selectMinutes('45 phút')" id="minbtn-45" class="flex-1 py-2 rounded-xl text-xs font-bold border cursor-pointer border-slate-200 text-slate-600 bg-slate-50">+45 phút</button>
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1">Lý do (con viết cho Bố/Mẹ hiểu):</label>
        <textarea id="req-time-reason" rows="3" placeholder="Ví dụ: con cần thêm thời gian làm xong bài tập nhóm..." class="w-full p-3 rounded-xl border border-slate-200 bg-slate-50 text-sm"></textarea>
      </div>
      <div class="flex justify-end gap-2">
        <button type="button" onclick="closeModals()" class="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 cursor-pointer">Hủy</button>
        <button type="button" onclick="submitTimeExtension()" class="px-4 py-2 rounded-xl bg-teal-600 text-white text-xs font-bold cursor-pointer">Gửi yêu cầu</button>
      </div>
    </div>
  </div>

  <!-- MODAL BÁO TRANG BỊ CHẶN NHẦM -->
  <div id="modal-unblock" class="hidden fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4 z-50">
    <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
      <h3 class="font-bold text-base text-slate-900">Con nghĩ trang này bị chặn nhầm</h3>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1">Tên miền / Ứng dụng cần mở:</label>
        <input id="req-unblock-domain" type="text" value="scratch.mit.edu" class="w-full px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1">Lý do gửi Bố/Mẹ:</label>
        <textarea id="req-unblock-reason" rows="3" placeholder="Ví dụ: Trang này cô giáo giao để làm bài tập lập trình ạ..." class="w-full p-3 rounded-xl border border-slate-200 bg-slate-50 text-sm"></textarea>
      </div>
      <div class="flex justify-end gap-2">
        <button type="button" onclick="closeModals()" class="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 cursor-pointer">Hủy</button>
        <button type="button" onclick="submitUnblockRequest()" class="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-bold cursor-pointer">Gửi Bố/Mẹ duyệt</button>
      </div>
    </div>
  </div>

  <script>
    let appState = {state_json};
    let currentTab = 'overview';
    let sidebarCollapsed = false;
    let selectedMinutes = '15 phút';
    let selectedBlocked = null;
    const TABS = ['overview', 'blocked_websites', 'blocked', 'logs', 'lockscreen'];

    function toggleSidebar() {{
      sidebarCollapsed = !sidebarCollapsed;
      const sb = document.getElementById('sidebar');
      sb.className = (sidebarCollapsed ? 'w-20' : 'w-64') + ' bg-white border-r border-slate-200 flex flex-col justify-between transition-all duration-200 shrink-0';
      document.querySelectorAll('.sidebar-label').forEach(el => el.classList.toggle('hidden', sidebarCollapsed));
      document.getElementById('collapse-arrow').textContent = sidebarCollapsed ? '▶' : '◀';
    }}

    function setTab(tabId) {{
      currentTab = tabId;
      TABS.forEach(t => {{
        document.getElementById('panel-' + t).classList.toggle('hidden', t !== tabId);
        const btn = document.getElementById('tabbtn-' + t);
        const bar = document.getElementById('bar-' + t);
        if (btn && bar) {{
          btn.className = 'w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative ' +
            (t === tabId ? 'bg-slate-100 text-slate-900 font-semibold' : 'text-slate-600 hover:bg-slate-50');
          bar.classList.toggle('hidden', t !== tabId);
        }}
      }});
      renderAll();
    }}

    function selectMinutes(val) {{
      selectedMinutes = val;
      ['15', '30', '45'].forEach(num => {{
        const active = val.startsWith(num);
        document.getElementById('minbtn-' + num).className =
          'flex-1 py-2 rounded-xl text-xs font-bold border cursor-pointer ' +
          (active ? 'bg-teal-50 border-teal-600 text-teal-800' : 'border-slate-200 text-slate-600 bg-slate-50');
      }});
    }}

    function openRequestModal() {{ document.getElementById('modal-time').classList.remove('hidden'); }}
    function openUnblockModal(domain) {{
      if (domain) document.getElementById('req-unblock-domain').value = domain;
      document.getElementById('modal-unblock').classList.remove('hidden');
    }}
    function closeModals() {{
      document.getElementById('modal-time').classList.add('hidden');
      document.getElementById('modal-unblock').classList.add('hidden');
    }}

    function inspectBlockedDomain(idx) {{
      const blockedList = (appState.dnsRecentEvents || []).filter(e => e.action === 'BLOCKED');
      selectedBlocked = blockedList[idx] || blockedList[0];
      setTab('blocked');
    }}

    async function handlePairSubmit(e) {{
      e.preventDefault();
      const code = document.getElementById('pair-code-input').value;
      const devName = document.getElementById('pair-name-input').value;
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.pair_device(code, devName);
        if (res.ok) {{ appState = res.state; renderAll(); }}
        else {{ alert(res.message); }}
      }}
    }}

    async function handleSimulateActivity() {{
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.simulate_activity();
        if (res.ok) {{ appState = res.state; renderAll(); }}
      }}
    }}

    async function handleUnpair() {{
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.unpair_device();
        if (res.ok) {{ appState = res.state; renderAll(); }}
      }}
    }}

    async function handleDismissNotice() {{
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.dismiss_notice();
        if (res.ok) {{ appState = res.state; renderAll(); }}
      }}
    }}

    async function submitTimeExtension() {{
      const reason = document.getElementById('req-time-reason').value;
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.send_child_request('TIME_EXTENSION', selectedMinutes, reason);
        if (res.ok) appState = res.state;
      }}
      document.getElementById('req-time-reason').value = '';
      closeModals();
      renderAll();
    }}

    async function submitUnblockRequest() {{
      const domain = document.getElementById('req-unblock-domain').value;
      const reason = document.getElementById('req-unblock-reason').value;
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.send_child_request('UNBLOCK_WEB', domain, reason);
        if (res.ok) appState = res.state;
      }}
      document.getElementById('req-unblock-reason').value = '';
      closeModals();
      renderAll();
    }}

    function renderAll() {{
      const st = appState.child.screenTime;
      const remaining = Math.max(0, st.entertainmentLimitMinutes - st.entertainmentUsedMinutes);
      const blockedList = (appState.dnsRecentEvents || []).filter(e => e.action === 'BLOCKED');
      const allowedList = (appState.dnsRecentEvents || []).filter(e => e.action !== 'BLOCKED');
      const pendingReqs = (appState.requestsHistory || []).filter(r => r.status === 'PENDING');

      document.getElementById('sb-device-name').textContent = appState.child.device.name;
      document.getElementById('sb-child-name').textContent = appState.child.name;
      document.getElementById('hdr-child-name').textContent = appState.child.name;
      document.getElementById('hdr-device-name').textContent = appState.child.device.name;
      document.getElementById('hdr-remaining').textContent = remaining;
      document.getElementById('ov-remaining').textContent = remaining;
      document.getElementById('ov-used').textContent = st.entertainmentUsedMinutes + 'p';
      document.getElementById('ov-limit').textContent = st.entertainmentLimitMinutes + 'p';
      document.getElementById('ftr-remaining').textContent = remaining;
      document.getElementById('ftr-curfew').textContent = appState.policies.curfewStart;

      const circumference = 2 * Math.PI * 36;
      const offset = circumference * (1 - remaining / Math.max(1, st.entertainmentLimitMinutes));
      document.getElementById('svg-progress').setAttribute('stroke-dashoffset', offset);

      document.getElementById('badge-blocked').textContent = blockedList.length;
      document.getElementById('btn-blocked-count').textContent = blockedList.length;
      document.getElementById('title-blocked-count').textContent = blockedList.length;
      document.getElementById('badge-pending').textContent = pendingReqs.length;

      const pairBox = document.getElementById('pairing-container');
      if (!appState.agent.device) {{
        pairBox.innerHTML = `
          <form onsubmit="handlePairSubmit(event)" class="bg-white border border-blue-200 rounded-2xl p-4 shadow-sm space-y-3">
            <div class="text-sm font-bold text-slate-800">Ghép đôi máy này với Bố/Mẹ</div>
            <p class="text-xs text-slate-500">Nhập mã 8 ký tự hiển thị ở mục "Kết nối thiết bị" trên ứng dụng của Bố/Mẹ.</p>
            <div class="flex flex-wrap gap-2">
              <input id="pair-code-input" type="text" maxlength="8" minlength="8" required placeholder="OGK8249A" class="w-40 px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm font-mono uppercase tracking-widest" />
              <input id="pair-name-input" type="text" value="${{appState.child.device.name}}" placeholder="Tên máy tính" class="flex-1 min-w-[160px] px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm" />
              <button type="submit" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold cursor-pointer">Kết nối</button>
            </div>
          </form>`;
      }} else {{
        pairBox.innerHTML = `
          <div class="bg-white border border-slate-200 rounded-2xl px-4 py-3 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
            <div class="flex items-center gap-2 text-slate-600">
              <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
              <strong class="text-slate-800">${{appState.agent.device.deviceName}}</strong>
              <span>• Đang nhận lệnh từ Bố/Mẹ (IPC 127.0.0.1 & WebSocket)</span>
            </div>
            <div class="flex gap-2">
              <button onclick="handleSimulateActivity()" class="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold cursor-pointer">Gửi hoạt động mẫu</button>
              <button onclick="handleUnpair()" class="px-3 py-1.5 rounded-lg text-slate-400 hover:text-rose-600 font-semibold cursor-pointer">Ngắt ghép đôi</button>
            </div>
          </div>`;
      }}

      const noticeBox = document.getElementById('notice-container');
      if (appState.agent.notice) {{
        noticeBox.className = 'rounded-2xl px-4 py-3 border text-xs font-semibold flex items-start justify-between gap-3 bg-emerald-50 border-emerald-200 text-emerald-800';
        noticeBox.innerHTML = `<span>${{appState.agent.notice.text}}</span><button onclick="handleDismissNotice()" class="cursor-pointer">✕</button>`;
      }} else {{
        noticeBox.className = 'hidden';
      }}

      document.getElementById('schedules-list').innerHTML = (appState.allowedSchedules || []).map(s => `
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between">
          <div>
            <div class="font-bold text-sm text-slate-800">${{s.title}}</div>
            <div class="text-xs text-slate-400">${{s.timeRange}}</div>
          </div>
          <span class="text-xs font-bold px-3 py-1 rounded-full ${{
            s.status === 'Đang mở' ? 'bg-emerald-50 text-emerald-700' :
            s.status === 'Sắp hết' ? 'bg-amber-50 text-amber-700' : 'bg-slate-200 text-slate-600'
          }}">${{s.status}}</span>
        </div>
      `).join('');

      const q = (document.getElementById('search-blocked')?.value || '').toLowerCase();
      const filteredBlocked = blockedList.filter(item =>
        item.domain.toLowerCase().includes(q) || (item.reason || '').toLowerCase().includes(q)
      );
      document.getElementById('blocked-websites-list').innerHTML = filteredBlocked.map((item, idx) => `
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <span class="font-bold text-sm text-slate-900">${{item.domain}}</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-700">Đã chặn</span>
              <span class="text-[11px] font-mono text-slate-400">${{item.time}}</span>
            </div>
            <div class="text-xs text-slate-700 mt-1"><span class="text-slate-400">Lý do: </span><strong>${{item.reason}}</strong></div>
            <div class="text-[11px] text-slate-400 mt-0.5">Người đặt quy tắc: <strong class="text-slate-600">${{item.ruleBy}}</strong></div>
          </div>
          <div class="flex items-center gap-2">
            <button onclick="inspectBlockedDomain(${{idx}})" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 text-xs font-semibold cursor-pointer">Xem giải thích</button>
            <button onclick="openUnblockModal('${{item.domain}}')" class="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold cursor-pointer">🚩 Xin mở trang</button>
          </div>
        </div>
      `).join('');

      document.getElementById('restricted-categories-grid').innerHTML = (appState.webCategories || []).map(cat => `
        <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
          <div>
            <div class="font-bold text-xs text-slate-800">${{cat.name}}</div>
            <div class="text-[11px] text-slate-500 mt-0.5 italic">Lý do: "${{cat.reason}}"</div>
          </div>
          <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
            ${{cat.status === 'BLOCK' ? 'Chặn hoàn toàn' : 'Giới hạn giờ'}}
          </span>
        </div>
      `).join('');

      document.getElementById('allowed-websites-list').innerHTML = allowedList.map(item => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
          <div><span class="font-bold text-slate-800">${{item.domain}}</span> <span class="text-slate-500">— ${{item.reason}}</span></div>
          <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
            ${{item.action === 'SAFESEARCH' ? 'SafeSearch' : 'Cho phép'}}
          </span>
        </div>
      `).join('');

      const blk = selectedBlocked || blockedList[0] || {{ domain: 'bet88.com', reason: 'Danh mục Cờ bạc độc hại', ruleBy: 'Phụ huynh', time: '14:20:15' }};
      document.getElementById('blk-domain').textContent = blk.domain;
      document.getElementById('blk-reason').textContent = blk.reason;
      document.getElementById('blk-ruleby').textContent = blk.ruleBy;
      document.getElementById('blk-time').textContent = blk.time;

      document.getElementById('policy-logs-list').innerHTML = (appState.policyChangeLogs || []).map(l => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
          <span class="font-semibold text-slate-700">${{l.action}}</span>
          <span class="text-slate-400">${{l.time}}</span>
        </div>
      `).join('');

      document.getElementById('requests-history-list').innerHTML = (appState.requestsHistory || []).map(r => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2 text-xs">
          <div>
            <div><span class="font-bold text-slate-800">${{r.title}}: </span><span class="text-slate-600">"${{r.reason}}"</span></div>
            ${{r.parentReply ? `<div class="text-[11px] text-teal-700 mt-0.5 font-medium">💬 Phản hồi của Bố/Mẹ: "${{r.parentReply}}"</div>` : ''}}
          </div>
          <span class="font-bold px-2.5 py-0.5 rounded-full ${{
            r.status === 'APPROVED' ? 'bg-emerald-50 text-emerald-700' :
            r.status === 'REJECTED' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'
          }}">${{r.status === 'APPROVED' ? 'Đã duyệt' : r.status === 'REJECTED' ? 'Từ chối' : 'Đang chờ'}}</span>
        </div>
      `).join('');
    }}

    window.addEventListener('DOMContentLoaded', renderAll);
  </script>
</body>
</html>"""


# ==============================================================================
# HÀM KHỞI CHẠY CHÍNH (CHẠY TRỰC TIẾP BẰNG PYWEBVIEW)
# ==============================================================================

def run_desktop_app() -> None:
    """
    Khởi động LocalIPCServer (127.0.0.1), kiểm tra chống chạy ẩn (F5),
    và mở cửa sổ Desktop pywebview cho máy con.
    """
    ipc_server = LocalIPCServer(
        get_status_cb=lambda: INITIAL_AGENT_STATE["child"]["screenTime"],
        get_my_day_cb=lambda: {
            "policyChangeLogs": INITIAL_AGENT_STATE["policyChangeLogs"],
            "requestsHistory": INITIAL_AGENT_STATE["requestsHistory"],
        },
    )
    port = ipc_server.start()
    ipc_client = LocalIPCClient(port=port, ipc_token=ipc_server.ipc_token)

    tray_mgr = TrayUIManager(ipc_client=ipc_client, hidden_mode=False, can_display_icon=True)
    tray_mgr.enforce_anti_stealth_and_start()

    controller = DesktopAgentController(tray_manager=tray_mgr, ipc_client=ipc_client)

    try:
        webview.create_window(
            title="OpenGuard Kids — Người Bạn Đồng Hành (Máy của Trẻ)",
            html=build_pywebview_html(controller.get_state()),
            js_api=controller,
            width=1160,
            height=760,
            min_size=(920, 620),
        )
        webview.start()
    finally:
        ipc_server.stop()


if __name__ == "__main__":
    run_desktop_app()