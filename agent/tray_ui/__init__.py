"""
Package: agent/tray_ui
Giao diện khay hệ thống minh bạch (System Tray UI), tự dừng khi bị ẩn (Anti-Stealth F5) & kênh IPC bảo mật bằng Token.
"""

from .tray_manager import (
    AntiAbuseVisibilityError,
    LocalIPCClient,
    LocalIPCServer,
    TrayUIManager,
)

__all__ = [
    "AntiAbuseVisibilityError",
    "LocalIPCClient",
    "LocalIPCServer",
    "TrayUIManager",
]
