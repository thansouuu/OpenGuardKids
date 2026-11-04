# File: child_theme.py
"""Bảng màu giao diện máy con: xanh ngọc và cam ấm, không dùng đỏ cảnh báo kiểu phần mềm gián điệp."""

CHILD_THEME_SCRIPT = """<script>
    tailwind.config = {
      theme: {
        extend: {
          fontFamily: { sans: ['Segoe UI Variable', 'Segoe UI', 'system-ui', 'sans-serif'] },
          colors: {
            teal: { 50: '#ecfbf8', 100: '#d0f5ee', 200: '#a3eadd', 300: '#6cd9c8', 400: '#38c0ae', 500: '#1aa596', 600: '#0f857a', 700: '#0e6b63', 800: '#0f5650', 900: '#0f4743' },
            blue: { 50: '#ecfbf8', 100: '#d0f5ee', 200: '#a3eadd', 300: '#6cd9c8', 400: '#38c0ae', 500: '#1aa596', 600: '#0f857a', 700: '#0e6b63', 800: '#0f5650', 900: '#0f4743' },
            // Nhãn "rose/red" trong giao diện được hiển thị bằng cam ấm
            rose: { 50: '#fff5ec', 100: '#ffe8d3', 200: '#ffd0a6', 300: '#ffb26e', 400: '#fd9440', 500: '#f4791f', 600: '#d96012', 700: '#b34c11', 800: '#8f3e15', 900: '#743414' },
            red: { 50: '#fff5ec', 100: '#ffe8d3', 200: '#ffd0a6', 300: '#ffb26e', 400: '#fd9440', 500: '#f4791f', 600: '#d96012', 700: '#b34c11', 800: '#8f3e15', 900: '#743414' },
            slate: { 50: '#f4f9f7', 100: '#e8f1ee', 200: '#d6e4df', 300: '#b8ccc5', 400: '#88a097', 500: '#627a71', 600: '#4b6058', 700: '#394a44', 800: '#26332f', 900: '#16211e' },
          },
        },
      },
    };
  </script>"""
