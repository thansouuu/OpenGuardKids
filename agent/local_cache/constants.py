"""
Module: local_cache/constants.py
Mục đích: Hằng số dùng chung của kho đệm cục bộ: thư mục gốc agent, thời hạn giữ dữ liệu 90 ngày (F3), 9 loại sự kiện hợp lệ.
"""

import os
import sys

AGENT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agent/
if AGENT_ROOT not in sys.path:
    sys.path.insert(0, AGENT_ROOT)

RETENTION_DAYS = 90
RETENTION_SECONDS = RETENTION_DAYS * 86400

# 9 loại sự kiện hợp lệ duy nhất theo mục F3
VALID_F3_EVENT_TYPES = {
    "app_start",
    "app_stop",
    "domain_query",
    "blocked_app",
    "blocked_domain",
    "quota_warning",
    "locked",
    "unlock_request",
    "override_granted",
}
