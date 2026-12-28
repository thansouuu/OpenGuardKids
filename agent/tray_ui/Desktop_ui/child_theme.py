# File: child_theme.py
"""Token màu, phông, chuyển động và bộ icon dùng chung cho giao diện máy con.

Phong cách: giấy mát, mực gần đen, phẳng (chỉ thứ nổi mới có bóng), góc 4px, nhãn chữ hoa nhỏ, icon nét 2px (không emoji).
Ràng buộc A2 của đề: máy con giữ tông xanh ngọc / cam ấm và KHÔNG dùng đỏ cảnh báo kiểu phần mềm gián điệp, nên:
  - xanh ngọc (`brand`) là màu nhấn DUY NHẤT: nút chính của mỗi màn, vòng thời gian, dấu "đang chọn";
  - cam ấm (`warm`) thay cho đỏ ở mọi cảnh báo, luôn ở dạng chữ hoặc nền pha nhạt, không khối đặc lớn.
Sáng / tối tự theo cài đặt Windows (prefers-color-scheme).
"""

import json
import os
import sys


def _tailwind_tag() -> str:
    """Nhúng Tailwind có sẵn trong sản phẩm để giao diện không vỡ khi mất mạng; thiếu tệp mới tải từ Internet."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(base, "vendor", "tailwind-3.4.17.js"), encoding="utf-8") as handle:
            return "<script>" + handle.read() + "</script>"
    except OSError:
        return '<script src="https://cdn.tailwindcss.com/3.4.17"></script>'


TAILWIND_SCRIPT = _tailwind_tag()

# Mỗi màu là bộ ba "L C H" của oklch để Tailwind ghép được độ trong suốt (bg-fill/60, ring-ink/10, ...)
CHILD_THEME_SCRIPT = """<link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {
      theme: {
        extend: {
          fontFamily: {
            sans: ['"Be Vietnam Pro"', '"Segoe UI Variable"', '"Segoe UI"', 'sans-serif'],
            mono: ['ui-monospace', '"Cascadia Mono"', 'Consolas', 'monospace'],
          },
          colors: {
            paper: 'oklch(var(--paper) / <alpha-value>)',
            ink: 'oklch(var(--ink) / <alpha-value>)',
            primary: 'oklch(var(--primary) / <alpha-value>)',
            'primary-fg': 'oklch(var(--primary-fg) / <alpha-value>)',
            fill: 'oklch(var(--fill) / <alpha-value>)',
            pencil: 'oklch(var(--pencil) / <alpha-value>)',
            seam: 'oklch(var(--seam) / <alpha-value>)',
            ring: 'oklch(var(--ring) / <alpha-value>)',
            panel: 'oklch(var(--panel) / <alpha-value>)',
            raised: 'oklch(var(--raised) / <alpha-value>)',
            brand: 'oklch(var(--brand) / <alpha-value>)',
            'brand-fg': 'oklch(var(--brand-fg) / <alpha-value>)',
            warm: 'oklch(var(--warm) / <alpha-value>)',
          },
          borderRadius: { sm: '2.4px', md: '3.2px', lg: '4px', xl: '5.6px' },
          fontSize: { '3xs': '10px', '2xs': '11px' },
          transitionTimingFunction: {
            drawer: 'cubic-bezier(0.32, 0.72, 0, 1)',
            spring: 'cubic-bezier(0.34, 1.56, 0.64, 1)',
            exit: 'cubic-bezier(0.55, 0, 1, 0.45)',
          },
        },
      },
    };
  </script>
  <style>
    :root {
      color-scheme: light;
      --paper: 0.995 0.002 265;
      --ink: 0.145 0.008 265;
      --primary: 0.205 0.008 265;
      --primary-fg: 0.985 0.003 265;
      --fill: 0.97 0.003 265;
      --pencil: 0.556 0.008 265;
      --seam: 0.922 0.003 265;
      --ring: 0.708 0.008 265;
      --panel: 0.985 0.003 265;
      --raised: 0.995 0.002 265;
      --brand: 0.56 0.1 183;
      --brand-fg: 0.985 0.003 265;
      --warm: 0.6 0.16 50;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        color-scheme: dark;
        --paper: 0.18 0.008 265;
        --ink: 0.985 0.003 265;
        --primary: 0.922 0.003 265;
        --primary-fg: 0.205 0.008 265;
        --fill: 0.269 0.008 265;
        --pencil: 0.72 0.012 265;
        --seam: 0.3 0.008 265;
        --ring: 0.556 0.008 265;
        --panel: 0.2 0.008 265;
        --raised: 0.215 0.008 265;
        --brand: 0.74 0.11 180;
        --brand-fg: 0.18 0.008 265;
        --warm: 0.77 0.14 60;
      }
    }
    html, body {
      background: oklch(var(--paper));
      color: oklch(var(--ink));
      -webkit-font-smoothing: antialiased;
      scrollbar-color: oklch(var(--pencil) / 0.4) transparent;
    }
    ::selection { background: oklch(var(--ink) / 0.18); }
    :focus-visible { outline: 3px solid oklch(var(--ring) / 0.5); outline-offset: 0; }

    /* Nội dung hiện ra từ một lớp mờ nhẹ, lần lượt từng khối */
    .reveal > * { animation: rise 520ms cubic-bezier(0.32, 0.72, 0, 1) both; }
    .reveal > :nth-child(2) { animation-delay: 70ms; }
    .reveal > :nth-child(n + 3) { animation-delay: 140ms; }
    @keyframes rise { from { opacity: 0; translate: 0 10px; filter: blur(4px); } }
    .dialog-in { animation: dialog-in 240ms cubic-bezier(0.32, 0.72, 0, 1) both; }
    @keyframes dialog-in { from { opacity: 0; translate: 0 4px; scale: 0.96; } }
    .badge-in { animation: badge-in 450ms cubic-bezier(0.34, 1.56, 0.64, 1) both; }
    @keyframes badge-in { from { opacity: 0; scale: 0.6; } }
    #svg-progress { transition: stroke-dashoffset 600ms cubic-bezier(0.32, 0.72, 0, 1); }

    @media (prefers-reduced-motion: reduce) {
      *, ::before, ::after {
        animation-duration: 0.01ms !important;
        animation-delay: 0s !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        transition-delay: 0s !important;
      }
    }
  </style>"""

# Công thức lớp dùng lại (nút, ô nhập, nhãn nhóm)
BTN_BASE = (
    "inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-lg outline-none cursor-pointer "
    "transition-[background-color,color,transform] duration-150 select-none active:scale-[0.97] "
    "focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50"
)
BTN = {
    "primary": BTN_BASE + " bg-brand font-medium text-brand-fg hover:bg-brand/85",
    "pill": BTN_BASE + " bg-fill/60 text-ink hover:bg-fill",
    "ghost": BTN_BASE + " text-pencil hover:bg-fill hover:text-ink",
    "outline": BTN_BASE + " border border-seam bg-paper font-medium hover:bg-fill",
}
SIZE = {"sm": " h-8 gap-1.5 px-2.5 text-xs", "md": " h-9 gap-2 px-3.5 text-sm", "icon": " size-8"}
INPUT = (
    "h-9 w-full min-w-0 rounded-lg border border-seam bg-transparent px-2.5 text-sm text-ink outline-none "
    "placeholder:text-pencil focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
)
LABEL = "text-2xs font-bold tracking-[0.14em] uppercase text-pencil"


def btn(variant: str = "pill", size: str = "md") -> str:
    return BTN[variant] + SIZE[size]


# Icon nét 2px theo kiểu Lucide (một bộ duy nhất, không emoji)
ICONS = {
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "list-checks": '<path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/><path d="M13 6h8"/><path d="M13 12h8"/><path d="M13 18h8"/>',
    "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "hand": '<path d="M18 11V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2"/><path d="M14 10V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v2"/><path d="M10 10.5V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/>',
    "flag": '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" x2="4" y1="22" y2="15"/>',
    "ban": '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "panel-left": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',
    "minimize": '<polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="14" x2="21" y1="10" y2="3"/><line x1="3" x2="10" y1="21" y2="14"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "alarm": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2 2"/><path d="M5 3 2 6"/><path d="m22 6-3-3"/>',
    "trophy": '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
    "message": '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
    "megaphone": '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "sparkles": '<path d="M9.94 15.5A2 2 0 0 0 8.5 14.06l-6.13-1.58a.5.5 0 0 1 0-.96L8.5 9.94A2 2 0 0 0 9.94 8.5l1.58-6.13a.5.5 0 0 1 .96 0L14.06 8.5A2 2 0 0 0 15.5 9.94l6.13 1.58a.5.5 0 0 1 0 .96L15.5 14.06a2 2 0 0 0-1.44 1.44l-1.58 6.13a.5.5 0 0 1-.96 0z"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    "link-off": '<path d="M9 17H7A5 5 0 0 1 7 7h2"/><path d="M15 7h2a5 5 0 0 1 4 8"/><line x1="8" y1="12" x2="12" y2="12"/><line x1="2" y1="2" x2="22" y2="22"/>',
    "wifi-off": '<path d="M12 20h.01"/><path d="M8.5 16.43a5 5 0 0 1 7 0"/><path d="M5 12.86a10 10 0 0 1 5.17-2.69"/><path d="M19 12.86a10 10 0 0 0-2-1.43"/><line x1="2" y1="2" x2="22" y2="22"/>',
    "app": '<rect width="14" height="20" x="5" y="2" rx="2"/><path d="M12 18h.01"/>',
}


def icon(name: str, cls: str = "size-4") -> str:
    """SVG nội tuyến; màu theo currentColor."""
    return (
        f'<svg class="{cls} shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'
    )


# Cùng bộ icon cho JavaScript (template literal dựng danh sách)
ICONS_JS = (
    "const ICONS = " + json.dumps(ICONS) + ";\n"
    "    function ic(name, cls) { return '<svg class=\"' + (cls || 'size-4') + ' shrink-0\" viewBox=\"0 0 24 24\" fill=\"none\" "
    "stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">' + ICONS[name] + '</svg>'; }"
)
