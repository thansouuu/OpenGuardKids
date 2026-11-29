"""
Module: agent_core/settings.py
Mục đích: Hằng số và hàm cấu hình dùng chung của OGK-Agent (thư mục gốc, thư mục dữ liệu, cổng IPC, địa chỉ server, nhật ký).
"""

import logging
import logging.handlers
import os
from typing import List, Optional

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agent/

DEFAULT_IPC_PORT = 18153
# Mã thoát của agent khi tự dừng vì không hiển thị được biểu tượng (F5); dịch vụ đọc mã này
EXIT_TRAY_UNAVAILABLE = 42
DEFAULT_SERVER_URL = os.getenv("OGK_SERVER_URL", "http://127.0.0.1:8000")


def default_data_dir() -> str:
    """Thư mục dữ liệu của agent (cùng quy tắc với LocalAgentCache)."""
    return os.getenv("OGK_AGENT_DATA_DIR", os.path.join(AGENT_DIR, "data"))


def configure_logging(verbose: bool = False, log_file: Optional[str] = None) -> None:
    handlers: List[logging.Handler] = [logging.StreamHandler()]
    if log_file:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(log_file)), exist_ok=True)
            handlers.append(
                logging.handlers.RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            )
        except OSError:
            pass
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )
