# File: main_desktop_view.py
"""Giao diện HTML của cửa sổ chính OpenGuard Kids (chuẩn ChildAgent.jsx)."""

import json
from typing import Any, Dict

try:
    from .child_theme import CHILD_THEME_SCRIPT
except ImportError:  # desktop_ui.py nạp file này ngoài package
    from child_theme import CHILD_THEME_SCRIPT


def build_pywebview_html(initial_state: Dict[str, Any]) -> str:
    state_json = json.dumps(initial_state, ensure_ascii=False).replace("</", "<\\/")  # không thoát khỏi thẻ <script>
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OpenGuard Kids — Người Bạn Đồng Hành (Máy của Trẻ)</title>
  <script src="https://cdn.tailwindcss.com"></script>
  {CHILD_THEME_SCRIPT}
</head>
<body class="min-h-screen bg-slate-50 text-slate-800 flex font-sans select-none overflow-x-hidden">
  <!-- SIDEBAR DỌC BÊN TRÁI -->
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

            <button onclick="setTab('plans')" id="tabbtn-plans" class="w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left transition cursor-pointer relative text-slate-600 hover:bg-slate-50">
              <span id="bar-plans" class="hidden absolute left-0 top-2 bottom-2 w-1 bg-teal-600 rounded-r"></span>
              <div class="flex items-center gap-3 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-orange-50 text-orange-600 flex items-center justify-center shrink-0">✅</div>
                <div class="sidebar-label overflow-hidden">
                  <div class="text-xs font-bold leading-snug truncate">Việc của con</div>
                  <div class="text-[10px] text-slate-400 truncate">Nhắc nhở, nhiệm vụ, tập trung</div>
                </div>
              </div>
              <span id="badge-tasks" class="hidden sidebar-label bg-orange-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">0</span>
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

        <div>
          <div class="sidebar-label px-3 mb-2 text-[10px] font-bold tracking-wider uppercase text-slate-400">KHI BỊ GIỚI HẠN</div>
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
        <span id="sb-device-name">Máy này</span>
      </div>
      <div>Hồ sơ: <span id="sb-child-name">Con</span></div>
    </div>
  </aside>

  <!-- KHU VỰC NỘI DUNG BÊN PHẢI -->
  <div class="flex-1 flex flex-col min-w-0 justify-between">
    <!-- HEADER -->
    <header class="h-16 bg-white border-b border-slate-200 px-6 flex items-center justify-between gap-4 sticky top-0 z-20">
      <div class="flex items-center gap-3">
        <button onclick="toggleSidebar()" class="w-7 h-7 rounded-full border border-slate-200 flex items-center justify-center text-slate-500 hover:bg-slate-50 cursor-pointer" title="Thu gọn / Mở rộng menu">
          <span id="collapse-arrow">◀</span>
        </button>
        <div>
          <div class="font-bold text-sm md:text-base text-slate-900">
            Người Bạn Đồng Hành — Máy của <span id="hdr-child-name">Con</span>
          </div>
          <div class="text-[11px] text-slate-400 hidden sm:block">
            Thiết bị: <span id="hdr-device-name">Máy này</span> • Đang hoạt động công khai cùng gia đình
          </div>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <button
          onclick="minimizeToMiniTray()"
          class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold cursor-pointer transition"
          title="Ẩn giao diện chính và quay về ô nhỏ ở góc trái trên"
        >
          ↖ Thu về ô nhỏ
        </button>
        <span class="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-teal-50 border border-teal-200 text-teal-700 text-xs font-bold">
          <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
          Đang chạy công khai
        </span>
        <div class="flex items-center gap-2.5">
          <div id="hdr-avatar" class="w-9 h-9 rounded-full bg-teal-100 text-teal-700 font-bold text-xs flex items-center justify-center">🧒</div>
          <div class="hidden md:block leading-tight">
            <div id="hdr-child-upper" class="font-bold text-xs text-slate-800 uppercase">Con</div>
            <div class="text-[11px] text-slate-400">Còn <span id="hdr-remaining">15</span>p giải trí</div>
          </div>
        </div>
      </div>
    </header>

    <!-- MAIN CONTENT -->
    <main class="max-w-4xl w-full mx-auto p-6 space-y-5 flex-1">
      <div id="pairing-container"></div>
      <div id="notice-container" class="hidden"></div>

      <div id="startup-notice" class="bg-white border border-teal-200 rounded-2xl p-4 flex items-center justify-between gap-4 shadow-sm">
        <div class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center shrink-0">✨</div>
          <div class="text-xs text-slate-600">
            <strong class="text-slate-800">Xin chào <span id="welcome-name">Con</span>!</strong> Phần mềm Người Bạn Đồng Hành đang chạy công khai để hỗ trợ con giữ thói quen dùng máy lành mạnh. Không chụp màn hình, không đọc tin nhắn riêng tư.
          </div>
        </div>
        <button onclick="document.getElementById('startup-notice').classList.add('hidden')" class="text-xs font-semibold text-slate-400 hover:text-slate-600 cursor-pointer shrink-0">Đã hiểu</button>
      </div>

      <!-- Giờ tập trung (NC-6) và nhắc nhở gần nhất (NC-4): luôn hiện ở đầu cửa sổ -->
      <div id="focus-banner" class="hidden"></div>
      <div id="next-reminder-banner" class="hidden"></div>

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
          <p id="offline-limit-row" class="hidden mt-3 text-xs text-slate-500"></p>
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
      <!-- TAB: VIỆC CỦA CON (NC-4, NC-6, NC-7) -->
      <div id="panel-plans" class="hidden space-y-5">
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
          <h2 class="text-lg font-bold text-slate-900">🎯 Giờ tập trung</h2>
          <p class="text-xs text-slate-500">Trong giờ tập trung chỉ mở được ứng dụng và trang web học tập. Con có thể tự bật để làm bài không bị xao nhãng.</p>
          <div id="focus-panel"></div>
        </div>
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
          <h2 class="text-lg font-bold text-slate-900">⏳ Nhắc nhở</h2>
          <form onsubmit="handleAddReminder(event)" class="flex flex-wrap gap-2">
            <input id="rem-title" type="text" maxlength="60" required placeholder="Ví dụ: Nộp bài Văn" class="flex-1 min-w-[180px] px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm" />
            <input id="rem-minutes" type="number" min="1" max="1440" value="30" required class="w-24 px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm" aria-label="Sau bao nhiêu phút" />
            <button type="submit" class="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold cursor-pointer">Đặt nhắc</button>
          </form>
          <p class="text-[11px] text-slate-400">Nhắc nhở con tự đặt chỉ lưu trên máy này, Bố/Mẹ không xem được.</p>
          <div id="reminders-list" class="space-y-2"></div>
        </div>
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-3">
          <h2 class="text-lg font-bold text-slate-900">🏆 Nhiệm vụ thưởng giờ</h2>
          <p class="text-xs text-slate-500">Làm xong nhiệm vụ Bố/Mẹ giao, con bấm "Con đã xong". Bố/Mẹ duyệt thì con được cộng thêm phút giải trí.</p>
          <div id="tasks-list" class="space-y-2"></div>
        </div>
      </div>

      <div id="panel-blocked" class="hidden bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-4">
        <div class="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center text-xl">🛑</div>
        <h2 class="text-lg font-bold text-slate-900">Trang web "<span id="blk-domain">casino-sim-01.example.com</span>" tạm thời không mở được</h2>
        <p class="text-xs text-slate-600">Đây không phải lỗi mạng. Trang này đang được hạn chế để bảo vệ con trên môi trường internet.</p>
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1.5">
          <div><span class="text-slate-400">Lý do:</span> <strong id="blk-reason" class="text-slate-800">Danh mục Cờ bạc độc hại</strong></div>
          <div><span class="text-slate-400">Người thiết lập quy tắc:</span> <strong id="blk-ruleby" class="text-slate-800">—</strong></div>
          <div><span class="text-slate-400">Thời gian ghi nhận:</span> <span id="blk-time" class="font-mono text-slate-600">—</span></div>
        </div>
        <div class="flex flex-wrap gap-2">
          <button onclick="openUnblockModal(selectedBlocked ? selectedBlocked.domain : 'casino-sim-01.example.com')" class="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-bold cursor-pointer">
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
          <p class="text-xs text-slate-500">Con được xem cùng loại thống kê như Bố/Mẹ (số liệu của máy này) và biết rõ mỗi khi Bố/Mẹ thay đổi khung giờ hoặc thêm lý do chặn/mở web.</p>
        </div>
        <div class="space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="text-xs font-bold uppercase text-slate-400">Con đã dùng gì trên máy này</div>
            <div class="flex gap-2">
              <button type="button" onclick="selectPeriod('day')" id="periodbtn-day" class="px-3 py-1.5 rounded-xl text-xs font-bold border cursor-pointer bg-teal-50 border-teal-600 text-teal-800">Hôm nay</button>
              <button type="button" onclick="selectPeriod('week')" id="periodbtn-week" class="px-3 py-1.5 rounded-xl text-xs font-bold border cursor-pointer border-slate-200 text-slate-600 bg-slate-50">7 ngày</button>
            </div>
          </div>
          <div id="report-summary" class="text-xs text-slate-600"></div>
          <div id="report-daily" class="hidden space-y-2"></div>
          <div class="text-xs font-semibold text-slate-700">📱 Ứng dụng dùng nhiều nhất</div>
          <div id="report-apps" class="space-y-2"></div>
          <div class="text-xs font-semibold text-slate-700">🌐 Tên miền hay truy cập nhất</div>
          <div id="report-domains" class="space-y-2"></div>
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

    <!-- FOOTER -->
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

  <!-- LỜI NHẮN KHẨN CỦA BỐ MẸ: không có nút đóng, chỉ đóng được bằng cách bấm một câu trả lời -->
  <div id="modal-message" class="hidden fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4" style="z-index:60" role="alertdialog" aria-modal="true" aria-labelledby="msg-title">
    <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
      <h3 id="msg-title" class="font-bold text-base text-slate-900">📣 Lời nhắn khẩn từ <span id="msg-sender">Bố/Mẹ</span></h3>
      <p id="msg-text" class="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-800 break-words select-text"></p>
      <p class="text-xs text-slate-500"><span id="msg-time"></span> <span id="msg-more"></span></p>
      <div class="flex flex-wrap justify-end gap-2">
        <button type="button" onclick="replyMessage('NEED_TALK')" class="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 cursor-pointer">Con cần nói chuyện</button>
        <button type="button" onclick="replyMessage('ON_IT')" class="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-bold cursor-pointer">Con làm ngay</button>
        <button type="button" onclick="replyMessage('READ')" class="px-4 py-2 rounded-xl bg-teal-600 text-white text-xs font-bold cursor-pointer">Con đã đọc</button>
      </div>
    </div>
  </div>

  <!-- MODAL XIN THÊM GIỜ -->
  <div id="modal-time" class="hidden fixed inset-0 bg-slate-900/40 flex items-center justify-center p-4 z-50">
    <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
      <h3 class="font-bold text-base text-slate-900">Xin thêm giờ</h3>
      <p class="text-xs text-slate-500">Yêu cầu sẽ gửi tới Bố/Mẹ kèm lý do. Bố/Mẹ duyệt thì con có thêm giờ ngay.</p>
      <div class="flex gap-2">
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
    let selectedPeriod = 'day';
    const TABS = ['overview', 'blocked_websites', 'plans', 'blocked', 'logs', 'lockscreen'];

    function minimizeToMiniTray() {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.minimize_to_mini_tray) {{
        window.pywebview.api.minimize_to_mini_tray();
      }}
    }}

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

    function selectPeriod(val) {{
      selectedPeriod = val;
      ['day', 'week'].forEach(key => {{
        document.getElementById('periodbtn-' + key).className =
          'px-3 py-1.5 rounded-xl text-xs font-bold border cursor-pointer ' +
          (key === val ? 'bg-teal-50 border-teal-600 text-teal-800' : 'border-slate-200 text-slate-600 bg-slate-50');
      }});
      renderReport();
    }}

    function formatDuration(sec) {{
      const minutes = Math.round((sec || 0) / 60);
      return minutes >= 60 ? Math.floor(minutes / 60) + ' giờ ' + (minutes % 60) + ' phút' : minutes + ' phút';
    }}

    // Thanh ngang minh họa: độ dài tỉ lệ với giá trị lớn nhất trong danh sách
    function barRow(label, valueText, value, max) {{
      const width = Math.round(100 * value / Math.max(1, max));
      return `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
          <div class="flex items-center justify-between gap-2"><span class="font-semibold text-slate-700 truncate">${{esc(label)}}</span><span class="text-slate-400 shrink-0">${{esc(valueText)}}</span></div>
          <div class="h-2 rounded-full bg-slate-200"><div class="h-2 rounded-full bg-teal-600" style="width:${{width}}%"></div></div>
        </div>`;
    }}

    function renderReport() {{
      const report = appState.report;
      const data = report ? report[selectedPeriod] : null;
      const empty = '<div class="text-xs text-slate-400">Chưa có dữ liệu.</div>';
      document.getElementById('report-summary').textContent = data
        ? 'Tổng thời gian dùng ứng dụng: ' + formatDuration(data.total_duration_sec) +
          ' • Bị chặn: ' + data.blocked_apps_count + ' lần ứng dụng, ' + data.blocked_domains_count + ' lần trang web'
        : '';

      const dailyBox = document.getElementById('report-daily');
      const series = (report && report.daily_series) || [];
      dailyBox.classList.toggle('hidden', selectedPeriod !== 'week' || !series.length);
      const maxDay = Math.max(1, ...series.map(d => d.minutes));
      dailyBox.innerHTML = series.map(d =>
        barRow('Ngày ' + d.date.slice(8, 10) + '/' + d.date.slice(5, 7), formatDuration(d.minutes * 60), d.minutes, maxDay)
      ).join('');

      const apps = (data && data.top_apps) || [];
      const maxApp = Math.max(1, ...apps.map(a => a.duration_sec));
      document.getElementById('report-apps').innerHTML = apps.map(a =>
        barRow(a.subject, formatDuration(a.duration_sec), a.duration_sec, maxApp)
      ).join('') || empty;

      const domains = (data && data.top_domains) || [];
      const maxDomain = Math.max(1, ...domains.map(d => d.queries));
      document.getElementById('report-domains').innerHTML = domains.map(d =>
        barRow(d.subject, d.queries + ' lần' + (d.blocked_count ? ' (chặn ' + d.blocked_count + ')' : ''), d.queries, maxDomain)
      ).join('') || empty;
    }}

    function renderMessage() {{
      const list = appState.messages || [];
      const current = list[0];
      document.getElementById('modal-message').classList.toggle('hidden', !current);
      if (!current) return;
      document.getElementById('msg-sender').textContent = current.sender;
      document.getElementById('msg-text').textContent = current.text;
      document.getElementById('msg-time').textContent = 'Gửi lúc ' + current.time;
      document.getElementById('msg-more').textContent = list.length > 1 ? '• Còn ' + (list.length - 1) + ' lời nhắn nữa' : '';
    }}

    function replyMessage(code) {{
      const current = (appState.messages || [])[0];
      if (current) callFeature('ack_message', current.id, code);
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

    async function handleDismissNotice() {{
      if (window.pywebview && window.pywebview.api) {{
        const res = await window.pywebview.api.dismiss_notice();
        if (res.ok) {{ appState = res.state; renderAll(); }}
      }}
    }}

    let isSubmitting = false;

    async function submitTimeExtension() {{
      if (isSubmitting) return;
      isSubmitting = true;
      try {{
        const reason = document.getElementById('req-time-reason').value;
        if (window.pywebview && window.pywebview.api) {{
          const res = await window.pywebview.api.send_child_request('TIME_EXTENSION', selectedMinutes, reason);
          if (res.ok) appState = res.state;
        }}
        document.getElementById('req-time-reason').value = '';
        closeModals();
        renderAll();
      }} finally {{
        setTimeout(() => {{ isSubmitting = false; }}, 800);
      }}
    }}

    async function submitUnblockRequest() {{
      if (isSubmitting) return;
      isSubmitting = true;
      try {{
        const domain = document.getElementById('req-unblock-domain').value;
        const reason = document.getElementById('req-unblock-reason').value;
        if (window.pywebview && window.pywebview.api) {{
          const res = await window.pywebview.api.send_child_request('UNBLOCK_DOMAIN', domain, reason);
          if (res.ok) appState = res.state;
        }}
        document.getElementById('req-unblock-reason').value = '';
        closeModals();
        renderAll();
      }} finally {{
        setTimeout(() => {{ isSubmitting = false; }}, 800);
      }}
    }}

    // -- Tính năng nâng cao: nhắc nhở (NC-4), giờ tập trung (NC-6), nhiệm vụ (NC-7) --
    async function callFeature(method, ...args) {{
      if (isSubmitting || !(window.pywebview && window.pywebview.api && window.pywebview.api[method])) return null;
      isSubmitting = true;
      try {{
        const res = await window.pywebview.api[method](...args);
        if (res && res.state) appState = res.state;
        if (res && !res.ok && res.message) alert(res.message);
        renderAll();
        return res;
      }} finally {{
        setTimeout(() => {{ isSubmitting = false; }}, 500);
      }}
    }}
    async function handleAddReminder(e) {{
      e.preventDefault();
      const titleEl = document.getElementById('rem-title');
      const minEl = document.getElementById('rem-minutes');
      const res = await callFeature('add_reminder', titleEl.value, minEl.value);
      if (res && res.ok) titleEl.value = '';
    }}
    function finishReminder(id) {{ callFeature('finish_reminder', id); }}
    function startFocus(minutes) {{ callFeature('start_focus', minutes); }}
    function stopFocus() {{ callFeature('stop_focus'); }}
    function claimTask(id) {{
      const noteEl = document.getElementById('task-note-' + id);
      callFeature('claim_task', id, noteEl ? noteEl.value : '');
    }}
    function fmtCountdown(sec) {{
      sec = Math.max(0, Math.floor(Number(sec) || 0));
      const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
      const mm = String(m).padStart(2, '0'), ss = String(s).padStart(2, '0');
      return h ? `${{h}}:${{mm}}:${{ss}}` : `${{mm}}:${{ss}}`;
    }}
    // Đếm ngược mượt giữa 2 lần làm mới 3 giây: tính từ due_ts / ends_ts theo đồng hồ máy
    function secondsUntil(ts, fallback) {{
      const n = Number(ts);
      return n > 0 ? Math.max(0, Math.round(n - Date.now() / 1000)) : Math.max(0, Number(fallback) || 0);
    }}

    // Chỉ thay innerHTML khi nội dung đổi: ô lời nhắn con đang gõ không bị xóa mỗi giây
    const _htmlCache = {{}};
    function setHtml(id, html) {{
      if (_htmlCache[id] === html) return;
      _htmlCache[id] = html;
      document.getElementById(id).innerHTML = html;
    }}

    function renderFeatures() {{
      const focus = appState.focus || {{}};
      const focusLeft = focus.active ? secondsUntil(focus.ends_ts, focus.remaining_seconds) : 0;
      const byParent = focus.started_by === 'PARENT';
      const banner = document.getElementById('focus-banner');
      if (focus.active && focusLeft > 0) {{
        banner.className = 'rounded-2xl px-4 py-3 border border-teal-300 bg-teal-50 text-teal-900 text-sm flex flex-wrap items-center justify-between gap-3';
        banner.innerHTML = `<span>🎯 <strong>Đang giờ tập trung</strong>, còn <strong class="font-mono">${{fmtCountdown(focusLeft)}}</strong>
          • ${{byParent ? 'Bố/Mẹ đặt' : 'Con tự đặt'}}${{focus.reason ? ': ' + esc(focus.reason) : ''}}</span>
          ${{byParent ? '' : '<button onclick="stopFocus()" class="px-3 py-1.5 rounded-lg bg-white border border-teal-300 text-teal-800 text-xs font-bold cursor-pointer">Dừng</button>'}}`;
      }} else {{
        banner.className = 'hidden';
      }}
      setHtml('focus-panel', (focus.active && focusLeft > 0)
        ? `<div class="p-4 rounded-xl bg-teal-50 border border-teal-200 text-sm text-teal-900">
             Còn <strong class="font-mono">${{fmtCountdown(focusLeft)}}</strong>.
             ${{byParent ? 'Giờ tập trung do Bố/Mẹ đặt, con không tự dừng được.' : '<button onclick="stopFocus()" class="ml-2 px-3 py-1.5 rounded-lg bg-white border border-teal-300 text-teal-800 text-xs font-bold cursor-pointer">Dừng giờ tập trung</button>'}}
           </div>`
        : `<div class="flex flex-wrap gap-2">
             ${{[15, 25, 45].map(m => `<button onclick="startFocus(${{m}})" class="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold cursor-pointer">${{m}} phút</button>`).join('')}}
           </div>`);

      const reminders = (appState.reminders || []).filter(r => r.status !== 'DONE');
      setHtml('reminders-list', reminders.length ? reminders.map(r => {{
        const left = secondsUntil(r.due_ts, r.remaining_seconds);
        const due = left <= 0 || r.status === 'DUE';
        return `<div class="p-3 rounded-xl border flex items-center justify-between gap-3 text-sm ${{due ? 'bg-orange-50 border-orange-200' : 'bg-slate-50 border-slate-200'}}">
          <div class="min-w-0">
            <div class="font-bold text-slate-800 break-words">${{esc(r.title)}}</div>
            <div class="text-[11px] text-slate-400">${{r.source === 'PARENT' ? 'Bố/Mẹ nhắc' : 'Con tự đặt'}}</div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <span class="font-mono text-xs font-bold ${{due ? 'text-orange-700' : 'text-slate-600'}}">${{due ? 'Đến hạn' : fmtCountdown(left)}}</span>
            <button onclick="finishReminder(${{Number(r.id)}})" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 text-xs font-semibold cursor-pointer">Con đã xong</button>
          </div>
        </div>`;
      }}).join('') : '<p class="text-xs text-slate-400">Không có nhắc nhở nào.</p>');

      const next = reminders.filter(r => secondsUntil(r.due_ts, r.remaining_seconds) > 0)
        .sort((a, b) => Number(a.due_ts) - Number(b.due_ts))[0];
      const nextBox = document.getElementById('next-reminder-banner');
      if (next && currentTab !== 'plans') {{
        nextBox.className = 'rounded-2xl px-4 py-2.5 border border-orange-200 bg-orange-50 text-orange-900 text-xs flex items-center justify-between gap-3';
        nextBox.innerHTML = `<span>⏳ ${{esc(next.title)}}: còn <strong class="font-mono">${{fmtCountdown(secondsUntil(next.due_ts, next.remaining_seconds))}}</strong></span>
          <button onclick="setTab('plans')" class="font-bold underline cursor-pointer">Xem</button>`;
      }} else {{
        nextBox.className = 'hidden';
      }}

      const tasks = appState.tasks || [];
      const open = tasks.filter(t => t.status === 'ASSIGNED').length;
      const badge = document.getElementById('badge-tasks');
      badge.textContent = open;
      badge.classList.toggle('hidden', open === 0 || sidebarCollapsed);
      const label = {{ ASSIGNED: 'Chưa xong', CLAIMED: 'Chờ Bố/Mẹ duyệt', APPROVED: 'Đã được thưởng', REJECTED: 'Bố/Mẹ bảo làm lại' }};
      const tone = {{ ASSIGNED: 'bg-slate-200 text-slate-600', CLAIMED: 'bg-amber-50 text-amber-700', APPROVED: 'bg-emerald-50 text-emerald-700', REJECTED: 'bg-rose-50 text-rose-700' }};
      setHtml('tasks-list', tasks.length ? tasks.map(t => {{
        const id = Number(t.id);
        return `<div class="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-sm">
          <div class="flex items-center justify-between gap-3">
            <div class="font-bold text-slate-800 break-words min-w-0">${{esc(t.title)}}</div>
            <div class="flex items-center gap-2 shrink-0">
              <span class="text-xs font-bold text-orange-700">+${{Number(t.reward_minutes) || 0}} phút</span>
              <span class="text-[10px] font-bold px-2 py-0.5 rounded-full ${{tone[t.status] || tone.ASSIGNED}}">${{label[t.status] || esc(t.status)}}</span>
            </div>
          </div>
          ${{t.parent_note ? `<div class="text-[11px] text-teal-700">💬 Bố/Mẹ nhắn: "${{esc(t.parent_note)}}"</div>` : ''}}
          ${{t.status === 'ASSIGNED' ? `<div class="flex flex-wrap gap-2">
            <input id="task-note-${{id}}" type="text" maxlength="200" placeholder="Nhắn Bố/Mẹ (không bắt buộc)" class="flex-1 min-w-[160px] px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs" />
            <button onclick="claimTask(${{id}})" class="px-3 py-1.5 rounded-lg bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold cursor-pointer">Con đã xong</button>
          </div>` : ''}}
        </div>`;
      }}).join('') : '<p class="text-xs text-slate-400">Bố/Mẹ chưa giao nhiệm vụ nào.</p>');
    }}

    function esc(v) {{
      return String(v === null || v === undefined ? '' : v)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }}
    function openUnblockByIdx(idx) {{
      const list = (appState.dnsRecentEvents || []).filter(e => e.action === 'BLOCKED');
      const item = list[idx];
      openUnblockModal(item ? item.domain : '');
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
      document.getElementById('hdr-child-upper').textContent = appState.child.name;
      if (document.getElementById('welcome-name')) document.getElementById('welcome-name').textContent = appState.child.name;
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
      if (document.getElementById('btn-blocked-count')) document.getElementById('btn-blocked-count').textContent = blockedList.length;
      document.getElementById('title-blocked-count').textContent = blockedList.length;
      document.getElementById('badge-pending').textContent = pendingReqs.length;

      // child_view.py báo máy bị gỡ qua agent.notice (chưa có cờ riêng); nhận cả cờ agent.revoked nếu TV1 thêm sau
      const notice = appState.agent.notice;
      const revoked = appState.agent.revoked === true || !!(notice && /đã gỡ máy này/i.test(notice.text || ''));

      const pairBox = document.getElementById('pairing-container');
      const revokedCard = `
          <div class="bg-orange-50 border border-orange-200 rounded-2xl p-4 shadow-sm flex items-start gap-3">
            <div class="w-9 h-9 rounded-xl bg-white border border-orange-200 text-orange-600 flex items-center justify-center shrink-0"><svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 17H7A5 5 0 0 1 7 7h2"/><path d="M15 7h2a5 5 0 0 1 4 8"/><line x1="8" y1="12" x2="12" y2="12"/><line x1="2" y1="2" x2="22" y2="22"/></svg></div>
            <div class="space-y-1">
              <div class="text-sm font-bold text-orange-900">Bố/Mẹ đã gỡ máy này khỏi OpenGuard Kids</div>
              <p class="text-xs text-orange-800">Máy không còn nhận luật mới và không gửi báo cáo cho Bố/Mẹ nữa. Nếu muốn kết nối lại, con nhờ Bố/Mẹ tạo mã ghép đôi mới rồi nhập ${{appState.agent.device ? 'ở đây sau khi phần mềm khởi động lại' : 'vào ô bên dưới'}}.</p>
            </div>
          </div>`;
      if (!appState.agent.device) {{
        pairBox.innerHTML = `
          <form onsubmit="handlePairSubmit(event)" class="bg-white border border-blue-200 rounded-2xl p-4 shadow-sm space-y-3">
            <div class="text-sm font-bold text-slate-800">Ghép đôi máy này với Bố/Mẹ</div>
            <p class="text-xs text-slate-500">Nhập mã 8 ký tự hiển thị ở mục "Kết nối thiết bị" trên ứng dụng của Bố/Mẹ.</p>
            <div class="flex flex-wrap gap-2">
              <input id="pair-code-input" type="text" maxlength="8" minlength="8" required placeholder="MÃ 8 KÝ TỰ" class="w-40 px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm font-mono uppercase tracking-widest" />
              <input id="pair-name-input" type="text" value="${{esc(appState.child.device.name)}}" placeholder="Tên máy tính" class="flex-1 min-w-[160px] px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm" />
              <button type="submit" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold cursor-pointer">Kết nối</button>
            </div>
          </form>`;
        if (revoked) pairBox.innerHTML = revokedCard + '<div class="h-3"></div>' + pairBox.innerHTML;
      }} else if (revoked) {{
        pairBox.innerHTML = revokedCard;
      }} else {{
        pairBox.innerHTML = `
          <div class="bg-white border border-slate-200 rounded-2xl px-4 py-3 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
            <div class="flex items-center gap-2 text-slate-600">
              <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
              <strong class="text-slate-800">${{esc(appState.agent.device.deviceName)}}</strong>
              <span>• ${{appState.agent.wsConnected ? 'Đang nhận lệnh từ Bố/Mẹ' : 'Chưa kết nối tới máy chủ của Bố/Mẹ'}}</span>
            </div>
          </div>`;
      }}

      const noticeBox = document.getElementById('notice-container');
      if (appState.agent.notice && !revoked) {{
        const nt = appState.agent.notice.type;
        const tone = nt === 'error' ? 'bg-amber-50 border-amber-300 text-amber-900'
          : nt === 'warning' ? 'bg-orange-50 border-orange-200 text-orange-800'
          : 'bg-emerald-50 border-emerald-200 text-emerald-800';
        noticeBox.className = 'rounded-2xl px-4 py-3 border text-xs font-semibold flex items-start justify-between gap-3 ' + tone;
        noticeBox.innerHTML = `<span>${{esc(appState.agent.notice.text)}}</span><button onclick="handleDismissNotice()" class="cursor-pointer">✕</button>`;
      }} else {{
        noticeBox.className = 'hidden';
      }}

      const offlineRow = document.getElementById('offline-limit-row');
      const offlineMin = Number(appState.offlineLimitMinutes) || 0;
      if (appState.agent.device && !revoked && offlineMin > 0) {{
        offlineRow.className = 'mt-3 text-xs text-slate-500 flex items-center gap-1.5';
        offlineRow.innerHTML = `<svg class="w-3.5 h-3.5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h.01"/><path d="M8.5 16.43a5 5 0 0 1 7 0"/><path d="M5 12.86a10 10 0 0 1 5.17-2.69"/><path d="M19 12.86a10 10 0 0 0-2-1.43"/><line x1="2" y1="2" x2="22" y2="22"/></svg><span>Khi mất kết nối, Bố/Mẹ cho phép <strong class="text-slate-700">${{offlineMin}} phút</strong> giải trí mỗi ngày.</span>`;
      }} else {{
        offlineRow.className = 'hidden';
      }}

      document.getElementById('schedules-list').innerHTML = (appState.allowedSchedules || []).map(s => `
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between">
          <div>
            <div class="font-bold text-sm text-slate-800">${{esc(s.title)}}</div>
            <div class="text-xs text-slate-400">${{esc(s.timeRange)}}</div>
          </div>
          <span class="text-xs font-bold px-3 py-1 rounded-full ${{
            s.status === 'Đang mở' ? 'bg-emerald-50 text-emerald-700' :
            s.status === 'Sắp hết' ? 'bg-amber-50 text-amber-700' : 'bg-slate-200 text-slate-600'
          }}">${{esc(s.status)}}</span>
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
              <span class="font-bold text-sm text-slate-900">${{esc(item.domain)}}</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-700">Đã chặn</span>
              <span class="text-[11px] font-mono text-slate-400">${{esc(item.time)}}</span>
            </div>
            <div class="text-xs text-slate-700 mt-1"><span class="text-slate-400">Lý do: </span><strong>${{esc(item.reason)}}</strong></div>
            <div class="text-[11px] text-slate-400 mt-0.5">Người đặt quy tắc: <strong class="text-slate-600">${{esc(item.ruleBy)}}</strong></div>
          </div>
          <div class="flex items-center gap-2">
            <button onclick="inspectBlockedDomain(${{idx}})" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 text-xs font-semibold cursor-pointer">Xem giải thích</button>
            <button onclick="openUnblockByIdx(${{idx}})" class="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold cursor-pointer">🚩 Xin mở trang</button>
          </div>
        </div>
      `).join('');

      document.getElementById('restricted-categories-grid').innerHTML = (appState.webCategories || []).map(cat => `
        <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
          <div>
            <div class="font-bold text-xs text-slate-800">${{esc(cat.name)}}</div>
            <div class="text-[11px] text-slate-500 mt-0.5 italic">Lý do: "${{esc(cat.reason)}}"</div>
          </div>
          <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">
            ${{cat.status === 'BLOCK' ? 'Chặn hoàn toàn' : 'Giới hạn giờ'}}
          </span>
        </div>
      `).join('');

      document.getElementById('allowed-websites-list').innerHTML = allowedList.map(item => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
          <div><span class="font-bold text-slate-800">${{esc(item.domain)}}</span> <span class="text-slate-500">— ${{esc(item.reason)}}</span></div>
          <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
            ${{item.action === 'SAFESEARCH' ? 'SafeSearch' : 'Cho phép'}}
          </span>
        </div>
      `).join('');

      const blk = selectedBlocked || blockedList[0] || {{ domain: 'Chưa có trang nào bị chặn', reason: '', ruleBy: '', time: '' }};
      document.getElementById('blk-domain').textContent = blk.domain;
      document.getElementById('blk-reason').textContent = blk.reason;
      document.getElementById('blk-ruleby').textContent = blk.ruleBy;
      document.getElementById('blk-time').textContent = blk.time;

      document.getElementById('policy-logs-list').innerHTML = (appState.policyChangeLogs || []).map(l => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
          <span class="font-semibold text-slate-700">${{esc(l.action)}}</span>
          <span class="text-slate-400">${{esc(l.time)}}</span>
        </div>
      `).join('');

      document.getElementById('requests-history-list').innerHTML = (appState.requestsHistory || []).map(r => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2 text-xs">
          <div>
            <div><span class="font-bold text-slate-800">${{esc(r.title)}}: </span><span class="text-slate-600">"${{esc(r.reason)}}"</span></div>
            ${{r.parentReply ? `<div class="text-[11px] text-teal-700 mt-0.5 font-medium">💬 Phản hồi của Bố/Mẹ: "${{esc(r.parentReply)}}"</div>` : ''}}
          </div>
          <span class="font-bold px-2.5 py-0.5 rounded-full ${{
            r.status === 'APPROVED' ? 'bg-emerald-50 text-emerald-700' :
            r.status === 'REJECTED' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'
          }}">${{r.status === 'APPROVED' ? 'Đã duyệt' : r.status === 'REJECTED' ? 'Từ chối' : 'Đang chờ'}}</span>
        </div>
      `).join('');

      renderReport();
      renderMessage();
      renderFeatures();
    }}

    // Đồng hồ đếm ngược chạy từng giây (không gọi agent)
    setInterval(() => {{ try {{ renderFeatures(); }} catch (e) {{}} }}, 1000);

    window.addEventListener('DOMContentLoaded', renderAll);

    // D?ng b? t?c thi khi pywebview da k?t n?i xong API
    window.addEventListener('pywebviewready', async () => {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.get_latest_state) {{
        try {{
          const res = await window.pywebview.api.get_latest_state();
          if (res && res.ok && res.state) {{
            appState = res.state;
            renderAll();
          }}
        }} catch (e) {{}}
      }}
    }});

    // D?nh k? 3 giy t? d?ng l?y d? li?u m?i nh?t t? my tnh v Backend
    setInterval(async () => {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.get_latest_state) {{
        try {{
          const res = await window.pywebview.api.get_latest_state();
          if (res && res.ok && res.state) {{
            appState = res.state;
            renderAll();
          }}
        }} catch (e) {{}}
      }}
    }}, 3000);
  </script>
</body>
</html>"""