"""
Module: sync_client/fingerprint.py
Mục đích: Dấu vân tay phần cứng gửi kèm khi ghép đôi thiết bị (Mục 2.3).
"""

import hashlib
import platform
import uuid


def get_hardware_fingerprint() -> str:
    """Tạo mã định danh phần cứng duy nhất (device_fingerprint) của máy tính để gửi lúc ghép đôi (Mục 2.3)."""
    raw_info = f"{platform.node()}|{platform.machine()}|{platform.processor()}|{uuid.getnode()}"
    return "fp_" + hashlib.sha256(raw_info.encode("utf-8")).hexdigest()[:32]
