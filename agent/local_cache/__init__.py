"""
Package: agent/local_cache
Kho dữ liệu đệm cục bộ SQLite (WAL mode), mã hóa DPAPI/AES-GCM, phân quyền ACL và hàng đợi sự kiện F3.
"""

from .acl import enforce_directory_acl_windows
from .cache_manager import LocalAgentCache
from .constants import RETENTION_DAYS, RETENTION_SECONDS, VALID_F3_EVENT_TYPES
from .secret_store import LocalSecretProtector

from .event_writer import AsyncEventWriter

enforce_directory_acl = enforce_directory_acl_windows

__all__ = [
    "LocalAgentCache",
    "LocalSecretProtector",
    "AsyncEventWriter",
    "enforce_directory_acl_windows",
    "enforce_directory_acl",
    "VALID_F3_EVENT_TYPES",
    "RETENTION_DAYS",
    "RETENTION_SECONDS",
]
