"""
Package: agent/tray_ui
Giao diện khay hệ thống minh bạch (System Tray UI), tự dừng khi bị ẩn (Anti-Stealth F5) & kênh IPC bảo mật bằng Token.
"""

from .ipc_client import LocalIPCClient
from .ipc_server import LocalIPCServer
from .tray_manager import AntiAbuseVisibilityError, TrayUIManager

__all__ = [
    "AntiAbuseVisibilityError",
    "LocalIPCClient",
    "LocalIPCServer",
    "TrayUIManager",
]
