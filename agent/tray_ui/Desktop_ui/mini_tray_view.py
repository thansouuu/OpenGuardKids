# File: agent/tray_ui/Desktop_ui/mini_tray_view.py
"""Giao diện HTML của ô nhỏ (Mini Tray) ở góc trái trên màn hình: luôn hiện, không có chế độ ẩn (F5)."""

import html as _html
from typing import Any, Dict

try:
    from .child_theme import CHILD_THEME_SCRIPT, TAILWIND_SCRIPT, btn, icon
except ImportError:  # desktop_ui.py nạp file này ngoài package
    from child_theme import CHILD_THEME_SCRIPT, TAILWIND_SCRIPT, btn, icon


def build_mini_tray_pywebview_html(initial_state: Dict[str, Any]) -> str:
    """Kết xuất HTML khít 100% khung cửa sổ ô nhỏ (376 x 64, không viền cửa sổ)."""
    st = initial_state.get("child", {}).get("screenTime", {})
    rem = max(0, int(st.get("entertainmentLimitMinutes", 0)) - int(st.get("entertainmentUsedMinutes", 0)))
    dev_name = _html.escape(str(initial_state.get("child", {}).get("device", {}).get("name", "")))

    return f"""<!DOCTYPE html>
<html lang="vi" class="w-screen h-screen m-0 p-0 overflow-hidden">
<head>
  <meta charset="UTF-8" />
  <title>OpenGuard Kids Tray</title>
  {TAILWIND_SCRIPT}
  {CHILD_THEME_SCRIPT}
</head>
<body class="w-screen h-screen m-0 p-0 font-sans select-none overflow-hidden">
  <div
    id="tray-pill"
    onclick="triggerOpenMain()"
    class="w-screen h-screen box-border flex items-center gap-3 px-3 bg-paper hover:bg-panel ring-1 ring-inset ring-ink/10 cursor-pointer transition-colors"
    title="Mở OpenGuard Kids"
  >
    <div class="relative size-9 shrink-0 rounded-lg bg-brand/10 text-brand flex items-center justify-center">
      {icon('shield')}
      <span class="absolute -bottom-0.5 -right-0.5 size-2.5 rounded-full bg-brand ring-2 ring-paper motion-safe:animate-pulse"></span>
    </div>
    <div class="min-w-0 flex-1 leading-tight">
      <div class="text-sm font-semibold truncate">OpenGuard Kids đang hoạt động</div>
      <div class="text-xs text-pencil truncate">
        Còn <span id="tray-rem" class="font-medium text-ink tabular-nums">{rem}p</span> giải trí · <span id="tray-dev">{dev_name}</span>
      </div>
    </div>
    <button
      type="button"
      onclick="event.stopPropagation(); triggerOpenMain();"
      class="{btn('primary', 'sm')}"
    >
      Mở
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
