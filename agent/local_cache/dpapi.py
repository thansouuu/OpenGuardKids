"""
Module: local_cache/dpapi.py
Mục đích: Gọi Windows DPAPI (CryptProtectData / CryptUnprotectData) qua ctypes để bọc khóa và bí mật cục bộ (F5).
"""

import logging
import ctypes
import ctypes.wintypes
import sys
from typing import Optional

logger = logging.getLogger("ogk.agent.cache")


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _blob(raw: bytes):
    buf = ctypes.create_string_buffer(raw, len(raw))
    return DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _dpapi_protect(raw: bytes, machine_scope: bool = False) -> Optional[bytes]:
    """Windows DPAPI CryptProtectData. machine_scope=True: gắn với MÁY (CRYPTPROTECT_LOCAL_MACHINE), mọi tài khoản trên máy giải mã được."""
    if sys.platform != "win32":
        return None
    try:
        in_blob, _keep = _blob(raw)
        out_blob = DATA_BLOB()
        flags = 0x4 if machine_scope else 0
        if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(in_blob), None, None, None, None, flags, ctypes.byref(out_blob)):
            data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            ctypes.windll.kernel32.LocalFree(out_blob.pbData)
            return data
    except Exception:
        logger.exception("DPAPI CryptProtectData thất bại")
    return None


def _dpapi_unprotect(raw: bytes) -> Optional[bytes]:
    if sys.platform != "win32":
        return None
    try:
        in_blob, _keep = _blob(raw)
        out_blob = DATA_BLOB()
        if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)):
            data = ctypes.string_at(out_blob.pbData, out_blob.cbData)
            ctypes.windll.kernel32.LocalFree(out_blob.pbData)
            return data
    except Exception:
        logger.exception("DPAPI CryptUnprotectData thất bại")
    return None
