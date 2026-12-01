# File: main_desktop_view.py
"""Giao diện HTML của cửa sổ chính OpenGuard Kids trên máy của trẻ.

Mọi dữ liệu đến từ agent qua `window.pywebview.api` (xem agent_controller.py); trang này chỉ hiển thị.
Phong cách và bộ icon: child_theme.py.
"""

import json
from typing import Any, Dict

try:
    from .child_theme import CHILD_THEME_SCRIPT, ICONS_JS, INPUT, LABEL, btn, icon
except ImportError:  # desktop_ui.py nạp file này ngoài package
    from child_theme import CHILD_THEME_SCRIPT, ICONS_JS, INPUT, LABEL, btn, icon


_NAV = "nav w-full h-10 flex items-center gap-3 px-2.5 rounded-lg text-left text-sm cursor-pointer transition-colors"
_SEG = "h-8 flex-1 rounded-md px-3 text-xs cursor-pointer transition-[background-color,color,box-shadow] duration-200"
_CHIP = "inline-flex h-6 shrink-0 items-center rounded-md px-2 text-xs"

# Lớp dùng trong JavaScript (danh sách dựng bằng template literal)
JS_CLASSES = {
    "navOn": _NAV + " bg-fill text-ink font-medium",
    "navOff": _NAV + " text-pencil hover:bg-fill/60 hover:text-ink",
    "segOn": _SEG + " bg-paper font-medium text-ink shadow-sm",
    "segOff": _SEG + " text-pencil hover:text-ink",
    "primarySm": btn("primary", "sm"),
    "primaryMd": btn("primary", "md"),
    "pillSm": btn("pill", "sm"),
    "pillMd": btn("pill", "md"),
    "ghostSm": btn("ghost", "sm"),
    "ghostIcon": btn("ghost", "icon"),
    "input": INPUT,
    "fieldInBar": "h-9 min-w-0 rounded-lg bg-paper px-3 text-sm text-ink outline-none placeholder:text-pencil "
                  "focus-visible:ring-[3px] focus-visible:ring-ring/50",
    "label": LABEL,
    "row": "-mx-2 flex items-center justify-between gap-3 rounded-lg p-2 transition-colors hover:bg-fill",
    "chipBrand": _CHIP + " bg-brand/10 text-brand",
    "chipWarm": _CHIP + " bg-warm/10 text-warm",
    "chipNeutral": _CHIP + " bg-fill text-pencil",
}

_SECTION_LABEL = LABEL + " flex items-center gap-3 after:content-[''] after:h-px after:flex-1 after:bg-seam"
_BADGE = ("sidebar-label ml-auto inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-ink/5 px-1.5 "
          "text-2xs font-medium tabular-nums text-pencil")
_DIALOG_WRAP = "hidden fixed inset-0 flex items-center justify-center p-4 bg-black/10 backdrop-blur-[4px]"
_DIALOG = "dialog-in w-full max-w-md overflow-hidden rounded-lg bg-raised shadow-md ring-1 ring-ink/10"
_DIALOG_HEAD = "flex items-center justify-between gap-3 px-5 pt-4 pb-1"
_DIALOG_TITLE = "text-xs font-bold tracking-[0.14em] uppercase"
_DIALOG_FOOT = "flex flex-wrap justify-end gap-2 border-t border-seam bg-fill/40 px-5 py-3"
_TEXTAREA = ("w-full rounded-lg border border-seam bg-transparent p-2.5 text-sm text-ink outline-none placeholder:text-pencil "
             "focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50")
_FIELD_LABEL = "block pb-1.5 " + LABEL


def _nav(tab: str, ico: str, text: str, badge_id: str = "", hidden_badge: bool = False) -> str:
    badge = ""
    if badge_id:
        badge = f'<span id="{badge_id}" class="{"hidden " if hidden_badge else ""}{_BADGE}">0</span>'
    cls = JS_CLASSES["navOn"] if tab == "overview" else JS_CLASSES["navOff"]
    current = ' aria-current="page"' if tab == "overview" else ""
    return (
        f'<button onclick="setTab(\'{tab}\')" id="tabbtn-{tab}" class="{cls}" title="{text}"{current}>'
        f'<span class="nav-ic">{icon(ico)}</span><span class="sidebar-label truncate">{text}</span>{badge}</button>'
    )


def _action(onclick: str, ico: str, text: str) -> str:
    return (
        f'<button onclick="{onclick}" class="{JS_CLASSES["navOff"]}" title="{text}">'
        f'<span class="nav-ic">{icon(ico)}</span><span class="sidebar-label truncate">{text}</span></button>'
    )


def build_pywebview_html(initial_state: Dict[str, Any]) -> str:
    state_json = json.dumps(initial_state, ensure_ascii=False).replace("</", "<\\/")  # không thoát khỏi thẻ <script>
    classes_json = json.dumps(JS_CLASSES)
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OpenGuard Kids — Người Bạn Đồng Hành (Máy của Trẻ)</title>
  <script src="https://cdn.tailwindcss.com"></script>
  {CHILD_THEME_SCRIPT}
  <style>
    [aria-current="page"] .nav-ic {{ color: oklch(var(--brand)); }}
    #sidebar.collapsed {{ width: 4rem; }}
    #sidebar.collapsed .sidebar-label {{ display: none; }}
    #sidebar.collapsed .nav {{ justify-content: center; padding: 0; }}
    #sidebar.collapsed #brand-row {{ justify-content: center; padding: 0; }}
  </style>
</head>
<body class="h-screen flex overflow-hidden font-sans text-sm select-none">
  <!-- MENU BÊN TRÁI -->
  <aside id="sidebar" class="m-3 mr-0 flex w-60 shrink-0 flex-col justify-between overflow-y-auto rounded-xl bg-panel px-3 py-4 transition-[width] duration-300 ease-drawer">
    <div class="space-y-6">
      <div id="brand-row" class="flex items-center gap-2.5 px-1.5">
        <div class="size-8 shrink-0 rounded-lg bg-brand/10 text-brand flex items-center justify-center">{icon('shield')}</div>
        <div class="sidebar-label min-w-0 leading-tight">
          <div class="text-sm font-semibold truncate">OpenGuard Kids</div>
          <div class="text-xs text-pencil truncate">Người Bạn Đồng Hành</div>
        </div>
      </div>

      <nav class="space-y-5" aria-label="Menu">
        <div class="space-y-0.5">
          <div class="sidebar-label px-2.5 pb-1.5 {LABEL}">Của con</div>
          {_nav('overview', 'clock', 'Thời gian hôm nay')}
          {_nav('blocked_websites', 'globe', 'Website bị chặn', 'badge-blocked')}
          {_nav('plans', 'list-checks', 'Việc của con', 'badge-tasks', hidden_badge=True)}
          {_nav('logs', 'file-text', 'Nhật ký & báo cáo', 'badge-pending')}
        </div>
        <div class="space-y-0.5">
          <div class="sidebar-label px-2.5 pb-1.5 {LABEL}">Gửi Bố/Mẹ</div>
          {_action('openRequestModal()', 'hand', 'Xin thêm giờ')}
          {_action("openUnblockModal('')", 'flag', 'Báo trang chặn nhầm')}
        </div>
        <div class="space-y-0.5">
          <div class="sidebar-label px-2.5 pb-1.5 {LABEL}">Khi bị giới hạn</div>
          {_nav('blocked', 'ban', 'Trang giải thích chặn')}
          {_nav('lockscreen', 'phone', 'Hết giờ & khẩn cấp')}
        </div>
      </nav>
    </div>

    <div id="sidebar-footer" class="sidebar-label mt-6 rounded-lg bg-fill/60 p-3 space-y-0.5">
      <div class="text-3xs font-bold tracking-[0.14em] uppercase text-pencil">Máy này</div>
      <div id="sb-device-name" class="text-sm font-medium truncate">Máy này</div>
      <div class="text-xs text-pencil truncate">Hồ sơ: <span id="sb-child-name">Con</span></div>
    </div>
  </aside>

  <!-- NỘI DUNG BÊN PHẢI -->
  <div class="flex-1 flex flex-col min-w-0">
    <header class="flex min-h-16 items-center gap-3 px-6 pt-4 pb-2">
      <button onclick="toggleSidebar()" class="{btn('ghost', 'icon')}" title="Thu gọn / mở rộng menu" aria-label="Thu gọn / mở rộng menu">{icon('panel-left')}</button>
      <div class="min-w-0 leading-tight">
        <h1 class="text-lg font-semibold tracking-tight truncate">Máy của <span id="hdr-child-name">Con</span></h1>
        <div class="text-xs text-pencil truncate"><span id="hdr-device-name">Máy này</span></div>
      </div>

      <div class="ml-auto flex items-center gap-3">
        <span class="hidden sm:inline-flex h-7 items-center gap-2 rounded-md bg-fill px-2 text-xs font-medium">
          <span class="size-2 rounded-full bg-brand motion-safe:animate-pulse"></span>Đang chạy công khai
        </span>
        <span class="hidden md:inline text-xs text-pencil">Còn <span id="hdr-remaining" class="font-medium text-ink tabular-nums">0</span> phút</span>
        <span id="hdr-avatar" class="size-8 rounded-full flex items-center justify-center text-2xs font-bold" style="background: color-mix(in oklab, #0891b2 35%, oklch(var(--paper)))" aria-hidden="true">C</span>
        <span id="hdr-child-upper" class="sr-only">Con</span>
        <span class="h-5 w-px bg-seam"></span>
        <button onclick="minimizeToMiniTray()" class="{btn('ghost', 'icon')}" title="Thu về ô nhỏ" aria-label="Thu về ô nhỏ">{icon('minimize')}</button>
      </div>
    </header>

    <main class="flex-1 overflow-y-auto">
      <div class="mx-auto w-full max-w-3xl px-6 pt-2 pb-10 space-y-6">
        <div id="pairing-container"></div>
        <div id="notice-container" class="hidden"></div>

        <div id="startup-notice" class="flex items-center gap-3 rounded-lg bg-fill px-4 py-2.5">
          <span class="text-brand">{icon('sparkles')}</span>
          <p class="flex-1 text-xs">
            <span class="font-semibold">Xin chào <span id="welcome-name">Con</span>!</span>
            Người Bạn Đồng Hành đang chạy công khai để giúp con dùng máy lành mạnh. Không chụp màn hình, không đọc tin nhắn riêng tư.
          </p>
          <button onclick="document.getElementById('startup-notice').classList.add('hidden')" class="{btn('pill', 'sm')}">Đã hiểu</button>
        </div>

        <!-- Giờ tập trung (NC-6) và nhắc nhở gần nhất (NC-4): luôn hiện ở đầu cửa sổ -->
        <div id="focus-banner" class="hidden"></div>
        <div id="next-reminder-banner" class="hidden"></div>

        <!-- THỜI GIAN HÔM NAY -->
        <section id="panel-overview" class="reveal space-y-8">
          <div class="flex flex-wrap items-center gap-6">
            <div class="relative size-28 shrink-0">
              <svg class="size-28 -rotate-90" viewBox="0 0 88 88" aria-hidden="true">
                <circle cx="44" cy="44" r="36" stroke-width="7" fill="transparent" style="stroke: oklch(var(--fill))" />
                <circle id="svg-progress" cx="44" cy="44" r="36" stroke-width="7" stroke-dasharray="226.19" stroke-dashoffset="226.19" stroke-linecap="round" fill="transparent" style="stroke: oklch(var(--brand))" />
              </svg>
              <div class="absolute inset-0 flex flex-col items-center justify-center leading-none">
                <span id="ov-remaining" class="text-2xl font-semibold tabular-nums">0</span>
                <span class="mt-1 text-3xs font-bold tracking-[0.14em] uppercase text-pencil">phút</span>
              </div>
            </div>
            <div class="min-w-0 flex-1 space-y-1">
              <div class="{LABEL}">Giải trí còn lại hôm nay</div>
              <p class="text-sm">Con đã dùng <span id="ov-used" class="font-medium tabular-nums">0p</span> trên <span id="ov-limit" class="font-medium tabular-nums">0p</span> được phép.</p>
              <p class="text-xs text-pencil">Con sẽ được nhắc trước 10 phút để kịp lưu bài.</p>
            </div>
          </div>

          <div class="space-y-2">
            <h2 class="{_SECTION_LABEL}">Hôm nay con được dùng</h2>
            <div id="schedules-list"></div>
            <p id="offline-limit-row" class="hidden"></p>
          </div>
        </section>

        <!-- WEBSITE BỊ CHẶN -->
        <section id="panel-blocked_websites" class="hidden reveal space-y-8">
          <div class="space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <h2 class="text-lg font-semibold">Website bị chặn <span id="title-blocked-count" class="text-pencil tabular-nums">0</span></h2>
              <label class="relative w-64 max-w-full">
                <span class="sr-only">Tìm tên miền hoặc lý do</span>
                <span class="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-pencil">{icon('search', 'size-3.5')}</span>
                <input id="search-blocked" oninput="renderAll()" type="text" placeholder="Tìm tên miền hoặc lý do" class="{INPUT} pl-8" />
              </label>
            </div>
            <div id="blocked-websites-list"></div>
          </div>

          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Nhóm nội dung đang hạn chế</h3>
            <div id="restricted-categories-grid" class="grid grid-cols-1 sm:grid-cols-2 gap-2"></div>
          </div>

          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Trang được phép</h3>
            <div id="allowed-websites-list"></div>
          </div>
        </section>

        <!-- VIỆC CỦA CON (NC-4, NC-6, NC-7) -->
        <section id="panel-plans" class="hidden reveal space-y-8">
          <div class="space-y-2">
            <h2 class="{_SECTION_LABEL}">Giờ tập trung</h2>
            <p class="text-xs text-pencil">Trong giờ tập trung chỉ mở được ứng dụng và trang web học tập.</p>
            <div id="focus-panel"></div>
          </div>
          <div class="space-y-2">
            <h2 class="{_SECTION_LABEL}">Nhắc nhở</h2>
            <form onsubmit="handleAddReminder(event)" class="flex flex-wrap gap-1.5 rounded-lg bg-fill/60 p-1.5">
              <input id="rem-title" type="text" maxlength="60" required placeholder="Ví dụ: Nộp bài Văn" aria-label="Việc cần nhắc" class="{JS_CLASSES['fieldInBar']} flex-1 min-w-[180px]" />
              <input id="rem-minutes" type="number" min="1" max="1440" value="30" required aria-label="Sau bao nhiêu phút" class="{JS_CLASSES['fieldInBar']} w-24 tabular-nums" />
              <button type="submit" class="{btn('primary', 'md')}">{icon('alarm')}Đặt nhắc</button>
            </form>
            <p class="text-xs text-pencil">Nhắc nhở con tự đặt chỉ lưu trên máy này, Bố/Mẹ không xem được.</p>
            <div id="reminders-list"></div>
          </div>
          <div class="space-y-2">
            <h2 class="{_SECTION_LABEL}">Nhiệm vụ thưởng giờ</h2>
            <p class="text-xs text-pencil">Làm xong, con bấm "Con đã xong". Bố/Mẹ duyệt thì con được cộng thêm phút giải trí.</p>
            <div id="tasks-list" class="space-y-2"></div>
          </div>
        </section>

        <!-- TRANG GIẢI THÍCH KHI CHẶN (NT4) -->
        <section id="panel-blocked" class="hidden reveal max-w-xl space-y-5">
          <div class="size-10 rounded-lg bg-warm/10 text-warm flex items-center justify-center">{icon('ban', 'size-5')}</div>
          <div class="space-y-1">
            <h2 class="text-lg font-semibold break-words">Trang "<span id="blk-domain">—</span>" tạm thời không mở được</h2>
            <p class="text-sm text-pencil">Đây không phải lỗi mạng. Trang này đang được hạn chế để bảo vệ con.</p>
          </div>
          <dl class="grid grid-cols-[auto_1fr] items-baseline gap-x-6 gap-y-2 rounded-xl bg-panel p-4 text-sm">
            <dt class="{LABEL}">Lý do</dt><dd id="blk-reason" class="font-medium break-words">—</dd>
            <dt class="{LABEL}">Người đặt</dt><dd id="blk-ruleby">—</dd>
            <dt class="{LABEL}">Thời gian</dt><dd id="blk-time" class="font-mono text-xs">—</dd>
          </dl>
          <div class="flex flex-wrap gap-1.5 rounded-lg bg-fill/60 p-1.5">
            <button onclick="openUnblockModal(selectedBlocked ? selectedBlocked.domain : '')" class="{btn('primary', 'md')}">{icon('flag')}Con nghĩ trang này bị chặn nhầm</button>
            <button onclick="setTab('blocked_websites')" class="{btn('pill', 'md')}">Xem tất cả</button>
            <button onclick="setTab('overview')" class="{btn('ghost', 'md')}">{icon('arrow-left')}Quay lại</button>
          </div>
        </section>

        <!-- NHẬT KÝ & BÁO CÁO (NT5) -->
        <section id="panel-logs" class="hidden reveal space-y-8">
          <div class="space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <h2 class="text-lg font-semibold">Báo cáo chung</h2>
              <div class="flex w-48 gap-1 rounded-lg bg-fill p-1" role="group" aria-label="Khoảng thời gian">
                <button type="button" onclick="selectPeriod('day')" id="periodbtn-day" aria-pressed="true" class="{JS_CLASSES['segOn']}">Hôm nay</button>
                <button type="button" onclick="selectPeriod('week')" id="periodbtn-week" aria-pressed="false" class="{JS_CLASSES['segOff']}">7 ngày</button>
              </div>
            </div>
            <p class="text-xs text-pencil">Con và Bố/Mẹ cùng xem một loại số liệu của máy này.</p>
            <div id="report-summary" class="text-sm"></div>
            <div id="report-daily" class="hidden"></div>
          </div>
          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Ứng dụng dùng nhiều nhất</h3>
            <div id="report-apps"></div>
          </div>
          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Tên miền hay truy cập</h3>
            <div id="report-domains"></div>
          </div>
          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Bố/Mẹ đã thay đổi luật</h3>
            <div id="policy-logs-list"></div>
          </div>
          <div class="space-y-2">
            <h3 class="{_SECTION_LABEL}">Phản hồi yêu cầu</h3>
            <div id="requests-history-list"></div>
          </div>
        </section>

        <!-- HẾT GIỜ & KHẨN CẤP 111 (NT6) -->
        <section id="panel-lockscreen" class="hidden reveal mx-auto max-w-md pt-6 text-center space-y-5">
          <div class="mx-auto size-10 rounded-lg bg-fill text-pencil flex items-center justify-center">{icon('clock', 'size-5')}</div>
          <div class="space-y-1">
            <h2 class="text-lg font-semibold">Đã hết giờ giải trí hôm nay</h2>
            <p class="text-sm text-pencil">Trò chơi tạm nghỉ để con nghỉ ngơi. Kênh hỗ trợ khẩn cấp và cổng thông tin trường học vẫn luôn mở.</p>
          </div>
          <div class="rounded-xl bg-panel p-4 space-y-1">
            <div class="flex items-center justify-center gap-2 text-sm font-semibold">{icon('phone')}Tổng đài Quốc gia Bảo vệ Trẻ em: 111</div>
            <div class="text-xs text-pencil">Miễn phí · Cứu hộ khẩn cấp: 113 / 114 / 115</div>
          </div>
          <button onclick="openRequestModal()" class="{btn('primary', 'md')}">{icon('hand')}Xin thêm giờ với Bố/Mẹ</button>
        </section>
      </div>
    </main>

    <footer class="flex flex-wrap items-center justify-between gap-2 px-6 py-3 text-xs text-pencil">
      <div class="flex items-center gap-2">
        <span class="size-2 rounded-full bg-brand"></span>
        <span>Biểu tượng khay đang hoạt động</span>
      </div>
      <div class="tabular-nums">Còn <span id="ftr-remaining">0</span> phút · Giới nghiêm <span id="ftr-curfew">—</span></div>
    </footer>
  </div>

  <!-- LỜI NHẮN KHẨN CỦA BỐ MẸ: không có nút đóng, chỉ đóng được bằng cách bấm một câu trả lời -->
  <div id="modal-message" class="{_DIALOG_WRAP}" style="z-index:60" role="alertdialog" aria-modal="true" aria-labelledby="msg-title">
    <div class="{_DIALOG}">
      <div class="{_DIALOG_HEAD}">
        <h3 id="msg-title" class="{_DIALOG_TITLE} flex items-center gap-2">{icon('megaphone', 'size-3.5')}Lời nhắn khẩn từ <span id="msg-sender">Bố/Mẹ</span></h3>
      </div>
      <div class="px-5 py-3 space-y-2">
        <p id="msg-text" class="rounded-lg bg-fill p-4 text-sm break-words select-text"></p>
        <p class="text-xs text-pencil"><span id="msg-time"></span> <span id="msg-more"></span></p>
      </div>
      <div class="{_DIALOG_FOOT}">
        <button type="button" onclick="replyMessage('NEED_TALK')" class="{btn('ghost', 'md')}">Con cần nói chuyện</button>
        <button type="button" onclick="replyMessage('ON_IT')" class="{btn('pill', 'md')}">Con làm ngay</button>
        <button type="button" onclick="replyMessage('READ')" class="{btn('primary', 'md')}">Con đã đọc</button>
      </div>
    </div>
  </div>

  <!-- MODAL XIN THÊM GIỜ -->
  <div id="modal-time" class="{_DIALOG_WRAP} z-50" role="dialog" aria-modal="true" aria-labelledby="time-title">
    <div class="{_DIALOG}">
      <div class="{_DIALOG_HEAD}">
        <h3 id="time-title" class="{_DIALOG_TITLE}">Xin thêm giờ</h3>
        <button type="button" onclick="closeModals()" class="{btn('ghost', 'icon')}" title="Đóng" aria-label="Đóng">{icon('x')}</button>
      </div>
      <div class="px-5 py-3 space-y-4">
        <div class="flex gap-1 rounded-lg bg-fill p-1" role="group" aria-label="Số phút xin thêm">
          <button type="button" onclick="selectMinutes('15 phút')" id="minbtn-15" aria-pressed="true" class="{JS_CLASSES['segOn']}">+15 phút</button>
          <button type="button" onclick="selectMinutes('30 phút')" id="minbtn-30" aria-pressed="false" class="{JS_CLASSES['segOff']}">+30 phút</button>
          <button type="button" onclick="selectMinutes('45 phút')" id="minbtn-45" aria-pressed="false" class="{JS_CLASSES['segOff']}">+45 phút</button>
        </div>
        <div>
          <label for="req-time-reason" class="{_FIELD_LABEL}">Lý do</label>
          <textarea id="req-time-reason" rows="3" placeholder="Ví dụ: con cần thêm thời gian làm xong bài tập nhóm" class="{_TEXTAREA}"></textarea>
        </div>
      </div>
      <div class="{_DIALOG_FOOT}">
        <button type="button" onclick="closeModals()" class="{btn('ghost', 'md')}">Hủy</button>
        <button type="button" onclick="submitTimeExtension()" class="{btn('primary', 'md')}">Gửi yêu cầu</button>
      </div>
    </div>
  </div>

  <!-- MODAL BÁO TRANG BỊ CHẶN NHẦM -->
  <div id="modal-unblock" class="{_DIALOG_WRAP} z-50" role="dialog" aria-modal="true" aria-labelledby="unblock-title">
    <div class="{_DIALOG}">
      <div class="{_DIALOG_HEAD}">
        <h3 id="unblock-title" class="{_DIALOG_TITLE}">Báo trang bị chặn nhầm</h3>
        <button type="button" onclick="closeModals()" class="{btn('ghost', 'icon')}" title="Đóng" aria-label="Đóng">{icon('x')}</button>
      </div>
      <div class="px-5 py-3 space-y-4">
        <div>
          <label for="req-unblock-domain" class="{_FIELD_LABEL}">Tên miền / ứng dụng</label>
          <input id="req-unblock-domain" type="text" value="" placeholder="Ví dụ: scratch.mit.edu" class="{INPUT}" />
        </div>
        <div>
          <label for="req-unblock-reason" class="{_FIELD_LABEL}">Lý do</label>
          <textarea id="req-unblock-reason" rows="3" placeholder="Ví dụ: cô giáo giao trang này để làm bài tập lập trình" class="{_TEXTAREA}"></textarea>
        </div>
      </div>
      <div class="{_DIALOG_FOOT}">
        <button type="button" onclick="closeModals()" class="{btn('ghost', 'md')}">Hủy</button>
        <button type="button" onclick="submitUnblockRequest()" class="{btn('primary', 'md')}">Gửi Bố/Mẹ duyệt</button>
      </div>
    </div>
  </div>

  <script>
    let appState = {state_json};
    const C = {classes_json};
    {ICONS_JS}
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
      document.getElementById('sidebar').classList.toggle('collapsed', sidebarCollapsed);
      renderFeatures();
    }}

    function setTab(tabId) {{
      const changed = currentTab !== tabId;
      currentTab = tabId;
      TABS.forEach(t => {{
        const panel = document.getElementById('panel-' + t);
        panel.classList.toggle('hidden', t !== tabId);
        const btn = document.getElementById('tabbtn-' + t);
        if (btn) {{
          btn.className = t === tabId ? C.navOn : C.navOff;
          if (t === tabId) btn.setAttribute('aria-current', 'page'); else btn.removeAttribute('aria-current');
        }}
      }});
      if (changed) {{
        // Phát lại hiệu ứng hiện dần cho màn vừa mở
        const panel = document.getElementById('panel-' + tabId);
        panel.classList.remove('reveal'); void panel.offsetWidth; panel.classList.add('reveal');
      }}
      renderAll();
    }}

    function selectMinutes(val) {{
      selectedMinutes = val;
      ['15', '30', '45'].forEach(num => {{
        const el = document.getElementById('minbtn-' + num);
        const active = val.startsWith(num);
        el.className = active ? C.segOn : C.segOff;
        el.setAttribute('aria-pressed', active ? 'true' : 'false');
      }});
    }}

    function selectPeriod(val) {{
      selectedPeriod = val;
      ['day', 'week'].forEach(key => {{
        const el = document.getElementById('periodbtn-' + key);
        el.className = key === val ? C.segOn : C.segOff;
        el.setAttribute('aria-pressed', key === val ? 'true' : 'false');
      }});
      renderReport();
    }}

    function formatDuration(sec) {{
      const minutes = Math.round((sec || 0) / 60);
      return minutes >= 60 ? Math.floor(minutes / 60) + ' giờ ' + (minutes % 60) + ' phút' : minutes + ' phút';
    }}

    function emptyLine(text) {{ return `<p class="py-2 text-xs text-pencil">${{esc(text)}}</p>`; }}

    // Thanh ngang minh họa: độ dài tỉ lệ với giá trị lớn nhất trong danh sách
    function barRow(label, valueText, value, max) {{
      const width = Math.round(100 * value / Math.max(1, max));
      return `
        <div class="py-1.5 space-y-1.5">
          <div class="flex items-center justify-between gap-2 text-sm"><span class="truncate">${{esc(label)}}</span><span class="shrink-0 text-xs text-pencil tabular-nums">${{esc(valueText)}}</span></div>
          <div class="h-1.5 rounded-sm bg-fill"><div class="h-1.5 rounded-sm bg-brand" style="width:${{width}}%"></div></div>
        </div>`;
    }}

    function renderReport() {{
      const report = appState.report;
      const data = report ? report[selectedPeriod] : null;
      const empty = emptyLine('Chưa có dữ liệu.');
      document.getElementById('report-summary').textContent = data
        ? 'Tổng thời gian dùng ứng dụng: ' + formatDuration(data.total_duration_sec) +
          ' · Bị chặn: ' + data.blocked_apps_count + ' lần ứng dụng, ' + data.blocked_domains_count + ' lần trang web'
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
      document.getElementById('msg-more').textContent = list.length > 1 ? '· Còn ' + (list.length - 1) + ' lời nhắn nữa' : '';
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
    document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModals(); }});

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
        banner.className = 'flex flex-wrap items-center gap-3 rounded-lg bg-brand/10 px-4 py-2.5 text-sm';
        setHtml('focus-banner', `<span class="text-brand">${{ic('target')}}</span>
          <span class="flex-1"><span class="font-semibold">Đang giờ tập trung</span>, còn <span class="font-mono font-medium tabular-nums">${{fmtCountdown(focusLeft)}}</span>
          <span class="text-pencil">· ${{byParent ? 'Bố/Mẹ đặt' : 'Con tự đặt'}}${{focus.reason ? ': ' + esc(focus.reason) : ''}}</span></span>
          ${{byParent ? '' : `<button onclick="stopFocus()" class="${{C.pillSm}}">Dừng</button>`}}`);
      }} else {{
        banner.className = 'hidden';
      }}
      setHtml('focus-panel', (focus.active && focusLeft > 0)
        ? `<div class="flex flex-wrap items-center gap-3 rounded-lg bg-brand/10 p-3 text-sm">
             <span>Còn <span class="font-mono font-medium tabular-nums">${{fmtCountdown(focusLeft)}}</span>.</span>
             ${{byParent ? '<span class="text-pencil">Giờ tập trung do Bố/Mẹ đặt, con không tự dừng được.</span>' : `<button onclick="stopFocus()" class="${{C.pillSm}}">Dừng giờ tập trung</button>`}}
           </div>`
        : `<div class="flex flex-wrap gap-1.5 rounded-lg bg-fill/60 p-1.5">
             ${{[15, 25, 45].map((m, i) => `<button onclick="startFocus(${{m}})" class="${{i === 0 ? C.primaryMd : C.pillMd}}">${{i === 0 ? ic('target') : ''}}${{m}} phút</button>`).join('')}}
           </div>`);

      const reminders = (appState.reminders || []).filter(r => r.status !== 'DONE');
      setHtml('reminders-list', reminders.length ? reminders.map(r => {{
        const left = secondsUntil(r.due_ts, r.remaining_seconds);
        const due = left <= 0 || r.status === 'DUE';
        return `<div class="${{C.row}}">
          <div class="min-w-0">
            <div class="text-sm font-medium break-words">${{esc(r.title)}}</div>
            <div class="text-xs text-pencil">${{r.source === 'PARENT' ? 'Bố/Mẹ nhắc' : 'Con tự đặt'}}</div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            ${{due ? `<span class="${{C.chipWarm}}">Đến hạn</span>` : `<span class="font-mono text-xs tabular-nums text-pencil">${{fmtCountdown(left)}}</span>`}}
            <button onclick="finishReminder(${{Number(r.id)}})" class="${{C.pillSm}}">Con đã xong</button>
          </div>
        </div>`;
      }}).join('') : emptyLine('Chưa có nhắc nhở nào. Đặt một nhắc ở trên, đến giờ máy sẽ báo con.'));

      const next = reminders.filter(r => secondsUntil(r.due_ts, r.remaining_seconds) > 0)
        .sort((a, b) => Number(a.due_ts) - Number(b.due_ts))[0];
      const nextBox = document.getElementById('next-reminder-banner');
      if (next && currentTab !== 'plans') {{
        nextBox.className = 'flex items-center gap-3 rounded-lg bg-fill px-4 py-2 text-xs';
        setHtml('next-reminder-banner', `<span class="text-pencil">${{ic('alarm', 'size-3.5')}}</span>
          <span class="flex-1">${{esc(next.title)}}: còn <span class="font-mono font-medium tabular-nums">${{fmtCountdown(secondsUntil(next.due_ts, next.remaining_seconds))}}</span></span>
          <button onclick="setTab('plans')" class="${{C.ghostSm}}">Xem</button>`);
      }} else {{
        nextBox.className = 'hidden';
      }}

      const tasks = appState.tasks || [];
      const open = tasks.filter(t => t.status === 'ASSIGNED').length;
      const badge = document.getElementById('badge-tasks');
      badge.textContent = open;
      badge.classList.toggle('hidden', open === 0 || sidebarCollapsed);
      const label = {{ ASSIGNED: 'Chưa xong', CLAIMED: 'Chờ Bố/Mẹ duyệt', APPROVED: 'Đã được thưởng', REJECTED: 'Bố/Mẹ bảo làm lại' }};
      const tone = {{ ASSIGNED: C.chipNeutral, CLAIMED: C.chipWarm, APPROVED: C.chipBrand, REJECTED: C.chipWarm }};
      setHtml('tasks-list', tasks.length ? tasks.map(t => {{
        const id = Number(t.id);
        return `<div class="rounded-lg bg-fill/60 p-3 space-y-2">
          <div class="flex items-center justify-between gap-3">
            <div class="min-w-0 flex items-center gap-2 text-sm font-medium break-words"><span class="text-pencil">${{ic('trophy', 'size-3.5')}}</span>${{esc(t.title)}}</div>
            <div class="flex items-center gap-2 shrink-0">
              <span class="text-xs font-medium tabular-nums text-brand">+${{Number(t.reward_minutes) || 0}} phút</span>
              <span class="${{tone[t.status] || tone.ASSIGNED}}">${{label[t.status] || esc(t.status)}}</span>
            </div>
          </div>
          ${{t.parent_note ? `<div class="flex items-start gap-1.5 text-xs text-pencil">${{ic('message', 'size-3.5')}}<span>Bố/Mẹ nhắn: "${{esc(t.parent_note)}}"</span></div>` : ''}}
          ${{t.status === 'ASSIGNED' ? `<div class="flex flex-wrap gap-1.5">
            <input id="task-note-${{id}}" type="text" maxlength="200" placeholder="Nhắn Bố/Mẹ (không bắt buộc)" class="${{C.fieldInBar}} h-8 flex-1 min-w-[160px] text-xs" />
            <button onclick="claimTask(${{id}})" class="${{C.pillSm}} bg-paper">Con đã xong</button>
          </div>` : ''}}
        </div>`;
      }}).join('') : emptyLine('Bố/Mẹ chưa giao nhiệm vụ nào.'));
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
    function initials(name) {{
      const parts = String(name || '').trim().split(/\\s+/).filter(Boolean);
      return (parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] || '?').slice(0, 2)).toUpperCase();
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
      document.getElementById('hdr-avatar').textContent = initials(appState.child.name);
      if (document.getElementById('welcome-name')) document.getElementById('welcome-name').textContent = appState.child.name;
      document.getElementById('hdr-device-name').textContent = appState.child.device.name;
      document.getElementById('hdr-remaining').textContent = remaining;
      document.getElementById('ov-remaining').textContent = remaining;
      document.getElementById('ov-used').textContent = st.entertainmentUsedMinutes + 'p';
      document.getElementById('ov-limit').textContent = st.entertainmentLimitMinutes + 'p';
      document.getElementById('ftr-remaining').textContent = remaining;
      document.getElementById('ftr-curfew').textContent = appState.policies.curfewStart || '—';

      const circumference = 2 * Math.PI * 36;
      const offset = circumference * (1 - remaining / Math.max(1, st.entertainmentLimitMinutes));
      document.getElementById('svg-progress').setAttribute('stroke-dashoffset', offset);

      document.getElementById('badge-blocked').textContent = blockedList.length;
      document.getElementById('title-blocked-count').textContent = blockedList.length;
      document.getElementById('badge-pending').textContent = pendingReqs.length;

      // child_view.py báo máy bị gỡ qua agent.notice (chưa có cờ riêng); nhận cả cờ agent.revoked nếu có sau này
      const notice = appState.agent.notice;
      const revoked = appState.agent.revoked === true || !!(notice && /đã gỡ máy này/i.test(notice.text || ''));

      const pairBox = document.getElementById('pairing-container');
      const revokedCard = `
          <div class="flex items-start gap-3 rounded-lg bg-warm/10 px-4 py-3">
            <span class="mt-0.5 text-warm">${{ic('link-off')}}</span>
            <div class="space-y-0.5">
              <div class="text-sm font-semibold">Bố/Mẹ đã gỡ máy này khỏi OpenGuard Kids</div>
              <p class="text-xs text-pencil">Máy không còn nhận luật mới và không gửi báo cáo cho Bố/Mẹ nữa. Muốn kết nối lại, con nhờ Bố/Mẹ tạo mã ghép đôi mới rồi nhập ${{appState.agent.device ? 'ở đây sau khi phần mềm khởi động lại' : 'vào ô bên dưới'}}.</p>
            </div>
          </div>`;
      let pairHtml;
      if (!appState.agent.device) {{
        pairHtml = `
          <form onsubmit="handlePairSubmit(event)" class="rounded-xl bg-panel p-4 space-y-3">
            <div class="space-y-0.5">
              <div class="${{C.label}}">Ghép đôi với Bố/Mẹ</div>
              <p class="text-xs text-pencil">Nhập mã 8 ký tự ở mục "Kết nối thiết bị" trên ứng dụng của Bố/Mẹ.</p>
            </div>
            <div class="flex flex-wrap gap-2">
              <input id="pair-code-input" type="text" maxlength="8" minlength="8" required placeholder="Mã 8 ký tự" aria-label="Mã ghép đôi" class="${{C.input}} w-40 font-mono uppercase tracking-widest" />
              <input id="pair-name-input" type="text" value="${{esc(appState.child.device.name)}}" placeholder="Tên máy tính" aria-label="Tên máy tính" class="${{C.input}} flex-1 min-w-[160px]" />
              <button type="submit" class="${{C.primaryMd}}">Kết nối</button>
            </div>
          </form>`;
        if (revoked) pairHtml = revokedCard + '<div class="h-3"></div>' + pairHtml;
      }} else if (revoked) {{
        pairHtml = revokedCard;
      }} else {{
        pairHtml = `
          <div class="flex items-center gap-2 text-xs text-pencil">
            <span class="size-2 rounded-full ${{appState.agent.wsConnected ? 'bg-brand' : 'bg-pencil/50'}}"></span>
            <span class="font-medium text-ink">${{esc(appState.agent.device.deviceName)}}</span>
            <span>· ${{appState.agent.wsConnected ? 'Đang nhận lệnh từ Bố/Mẹ' : 'Chưa kết nối tới máy chủ của Bố/Mẹ'}}</span>
          </div>`;
      }}
      setHtml('pairing-container', pairHtml);

      const noticeBox = document.getElementById('notice-container');
      if (appState.agent.notice && !revoked) {{
        const nt = appState.agent.notice.type;
        noticeBox.className = 'flex items-start gap-3 rounded-lg px-4 py-2.5 text-xs font-medium ' +
          (nt === 'error' || nt === 'warning' ? 'bg-warm/10 text-warm' : 'bg-fill text-ink');
        setHtml('notice-container', `<span class="flex-1 py-1">${{esc(appState.agent.notice.text)}}</span>
          <button onclick="handleDismissNotice()" class="${{C.ghostIcon}} -my-1 -mr-2" title="Ẩn thông báo" aria-label="Ẩn thông báo">${{ic('x')}}</button>`);
      }} else {{
        noticeBox.className = 'hidden';
      }}

      const offlineRow = document.getElementById('offline-limit-row');
      const offlineMin = Number(appState.offlineLimitMinutes) || 0;
      if (appState.agent.device && !revoked && offlineMin > 0) {{
        offlineRow.className = 'mt-2 flex items-center gap-1.5 text-xs text-pencil';
        offlineRow.innerHTML = `${{ic('wifi-off', 'size-3.5')}}<span>Khi mất kết nối, Bố/Mẹ cho phép <span class="font-medium text-ink">${{offlineMin}} phút</span> giải trí mỗi ngày.</span>`;
      }} else {{
        offlineRow.className = 'hidden';
      }}

      const scheduleTone = {{ 'Đang mở': C.chipBrand, 'Sắp hết': C.chipWarm }};
      setHtml('schedules-list', (appState.allowedSchedules || []).map(s => `
        <div class="${{C.row}}">
          <div class="min-w-0">
            <div class="text-sm font-medium">${{esc(s.title)}}</div>
            <div class="text-xs text-pencil">${{esc(s.timeRange)}}</div>
          </div>
          <span class="${{scheduleTone[s.status] || C.chipNeutral}}">${{esc(s.status)}}</span>
        </div>
      `).join(''));

      const q = (document.getElementById('search-blocked')?.value || '').toLowerCase();
      const filteredBlocked = blockedList.filter(item =>
        item.domain.toLowerCase().includes(q) || (item.reason || '').toLowerCase().includes(q)
      );
      setHtml('blocked-websites-list', filteredBlocked.map((item, idx) => `
        <div class="${{C.row}} flex-wrap">
          <div class="min-w-0">
            <div class="text-sm font-medium break-all">${{esc(item.domain)}}</div>
            <div class="mt-0.5 text-xs text-pencil">${{esc(item.reason)}} · ${{esc(item.ruleBy)}} · <span class="font-mono">${{esc(item.time)}}</span></div>
          </div>
          <div class="flex items-center gap-1.5">
            <button onclick="inspectBlockedDomain(${{idx}})" class="${{C.ghostSm}}">Xem giải thích</button>
            <button onclick="openUnblockByIdx(${{idx}})" class="${{C.pillSm}}">${{ic('flag', 'size-3.5')}}Xin mở trang</button>
          </div>
        </div>
      `).join('') || emptyLine(q ? 'Không có trang nào khớp.' : 'Chưa có trang nào bị chặn.'));

      setHtml('restricted-categories-grid', (appState.webCategories || []).map(cat => `
        <div class="flex items-center justify-between gap-2 rounded-lg bg-fill/60 p-3">
          <div class="min-w-0">
            <div class="text-sm font-medium">${{esc(cat.name)}}</div>
            <div class="mt-0.5 text-xs text-pencil">${{esc(cat.reason)}}</div>
          </div>
          <span class="${{cat.status === 'BLOCK' ? C.chipWarm : C.chipNeutral}}">${{cat.status === 'BLOCK' ? 'Chặn hoàn toàn' : 'Giới hạn giờ'}}</span>
        </div>
      `).join('') || '<div class="sm:col-span-2">' + emptyLine('Bố/Mẹ chưa bật nhóm nội dung nào.') + '</div>');

      setHtml('allowed-websites-list', allowedList.map(item => `
        <div class="${{C.row}}">
          <div class="min-w-0 text-sm"><span class="font-medium">${{esc(item.domain)}}</span> <span class="text-xs text-pencil">${{esc(item.reason)}}</span></div>
          <span class="${{C.chipNeutral}}">${{item.action === 'SAFESEARCH' ? 'SafeSearch' : 'Cho phép'}}</span>
        </div>
      `).join('') || emptyLine('Chưa có trang nào.'));

      const blk = selectedBlocked || blockedList[0] || {{ domain: 'Chưa có trang nào bị chặn', reason: '—', ruleBy: '—', time: '—' }};
      document.getElementById('blk-domain').textContent = blk.domain;
      document.getElementById('blk-reason').textContent = blk.reason;
      document.getElementById('blk-ruleby').textContent = blk.ruleBy;
      document.getElementById('blk-time').textContent = blk.time;

      setHtml('policy-logs-list', (appState.policyChangeLogs || []).map(l => `
        <div class="${{C.row}}">
          <span class="text-sm">${{esc(l.action)}}</span>
          <span class="shrink-0 text-xs text-pencil tabular-nums">${{esc(l.time)}}</span>
        </div>
      `).join('') || emptyLine('Bố/Mẹ chưa thay đổi luật nào.'));

      const reqTone = {{ APPROVED: C.chipBrand, REJECTED: C.chipWarm }};
      setHtml('requests-history-list', (appState.requestsHistory || []).map(r => `
        <div class="${{C.row}}">
          <div class="min-w-0">
            <div class="text-sm"><span class="font-medium">${{esc(r.title)}}:</span> <span class="text-pencil">"${{esc(r.reason)}}"</span></div>
            ${{r.parentReply ? `<div class="mt-0.5 flex items-start gap-1.5 text-xs text-pencil">${{ic('message', 'size-3.5')}}<span>Bố/Mẹ: "${{esc(r.parentReply)}}"</span></div>` : ''}}
          </div>
          <span class="${{reqTone[r.status] || C.chipNeutral}}">${{r.status === 'APPROVED' ? 'Đã duyệt' : r.status === 'REJECTED' ? 'Từ chối' : 'Đang chờ'}}</span>
        </div>
      `).join('') || emptyLine('Con chưa gửi yêu cầu nào.'));

      renderReport();
      renderMessage();
      renderFeatures();
    }}

    // Đồng hồ đếm ngược chạy từng giây (không gọi agent)
    setInterval(() => {{ try {{ renderFeatures(); }} catch (e) {{}} }}, 1000);

    window.addEventListener('DOMContentLoaded', renderAll);

    // Đồng bộ ngay khi pywebview đã nối xong API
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

    // Cứ 3 giây lấy trạng thái mới nhất từ agent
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
