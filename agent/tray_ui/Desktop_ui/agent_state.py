# File: agent_state.py
"""
Trạng thái RỖNG ban đầu của giao diện máy con.

KHÔNG có dữ liệu mẫu: mọi số liệu (thời gian còn lại, tên miền bị chặn, nhật ký đổi luật...) lấy từ OGK-Agent đang chạy
qua IPC `127.0.0.1` (xem `agent_controller.py`). Dữ liệu giả trên máy trẻ sẽ đánh lừa trẻ và người chấm.
"""

import os
import sys
from typing import Any, Dict

_TRAY_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TRAY_DIR not in sys.path:
    sys.path.insert(0, _TRAY_DIR)

from child_view import empty_state  # noqa: E402

INITIAL_AGENT_STATE: Dict[str, Any] = empty_state()
