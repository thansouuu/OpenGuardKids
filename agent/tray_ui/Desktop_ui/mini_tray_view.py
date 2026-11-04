# File: agent/tray_ui/Desktop_ui/mini_tray_view.py
"""Giao diện HTML của thanh Mini Tray ở góc trái trên màn hình."""

import html as _html
from typing import Any, Dict

try:
    from .child_theme import CHILD_THEME_SCRIPT
except ImportError:  # desktop_ui.py nạp file này ngoài package
    from child_theme import CHILD_THEME_SCRIPT


def build_mini_tray_pywebview_html(initial_state: Dict[str, Any]) -> str:
    """Kết xuất HTML nền trắng, căn khít 100% tỉ lệ khung cửa sổ Mini Tray."""
    st = initial_state.get("child", {}).get("screenTime", {})
    rem = max(0, int(st.get("entertainmentLimitMinutes", 0)) - int(st.get("entertainmentUsedMinutes", 0)))
    dev_name = _html.escape(str(initial_state.get("child", {}).get("device", {}).get("name", "")))

    return f"""<!DOCTYPE html>
<html lang="vi" class="w-screen h-screen m-0 p-0 bg-white overflow-hidden">
<head>
  <meta charset="UTF-8" />
  <title>OpenGuard Kids Tray</title>
  <script src="https://cdn.tailwindcss.com"></script>
  {CHILD_THEME_SCRIPT}
</head>
<body class="w-screen h-screen m-0 p-0 bg-white text-slate-800 font-sans select-none overflow-hidden">
  <div
    id="tray-pill"
    onclick="triggerOpenMain()"
    class="w-screen h-screen box-border px-3.5 bg-white hover:bg-slate-50 border border-slate-300 flex items-center justify-between gap-2.5 cursor-pointer transition"
    title="Nhấp vào đây để mở giao diện chính OpenGuard Kids"
  >
    <div class="flex items-center gap-2.5 min-w-0 flex-1">
      <div class="relative w-10 h-10 rounded-xl bg-teal-50 border border-teal-200 flex items-center justify-center text-lg shrink-0">
        🛡️
        <span class="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-emerald-500 border-2 border-white animate-pulse"></span>
      </div>
      <div class="min-w-0 flex-1 leading-tight space-y-0.5">
        <div class="text-[12px] font-bold text-slate-900 whitespace-nowrap">
          OpenGuard Kids đang hoạt động
        </div>
        <div class="text-[11px] text-teal-700 font-medium truncate">
          <span id="tray-dev">{dev_name}</span> • Còn <strong id="tray-rem">{rem}p</strong> giải trí
        </div>
        <div class="text-[10px] text-slate-400 truncate">
          Nhấp vào đây để mở giao diện chính →
        </div>
      </div>
    </div>

    <button
      type="button"
      onclick="event.stopPropagation(); triggerOpenMain();"
      class="px-3 py-1.5 rounded-xl bg-teal-600 hover:bg-teal-500 active:bg-teal-700 text-white text-[11px] font-bold shrink-0 shadow-sm"
    >
      Mở App
    </button>
  </div>

  <script>
    function triggerOpenMain() {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.open_main_window) {{
        window.pywebview.api.open_main_window();
      }} else {{
        window.addEventListener('pywebviewready', function onReady() {{
          window.removeEventListener('pywebviewready', onReady);
          if (window.pywebview && window.pywebview.api) {{
            window.pywebview.api.open_main_window();
          }}
        }});
      }}
    }}

    setInterval(async () => {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.get_tray_summary) {{
        try {{
          const info = await window.pywebview.api.get_tray_summary();
          if (info) {{
            document.getElementById('tray-rem').textContent = info.remaining + 'p';
            document.getElementById('tray-dev').textContent = info.deviceName;
          }}
        }} catch (e) {{}}
      }}
    }}, 2500);
  </script>
</body>
</html>"""