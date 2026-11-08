"""
Module: local_cache/secret_store.py
Mục đích: LocalSecretProtector: khóa mã hóa ngẫu nhiên bọc bằng DPAPI máy, mã hóa AES-256-GCM các trường nhạy cảm (token, khóa HMAC) trong SQLite (F5).
"""

import logging
import base64
import hashlib
import hmac
import os
import sys
from typing import Optional

from local_cache.dpapi import _dpapi_protect
from local_cache.dpapi import _dpapi_unprotect

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_AESGCM = True
except ImportError:
    HAS_AESGCM = False

logger = logging.getLogger("ogk.agent.cache")


class LocalSecretProtector:
    """
    Bảo vệ các trường nhạy cảm (refresh_token, hmac_secret, access_token) trên đĩa theo mục F5.

    Khóa AES-256-GCM (thứ tự ưu tiên):
      1. Biến môi trường `OGK_AGENT_STORAGE_KEY` (hoặc tham số `env_key`) - dùng cho vận hành/kiểm thử.
      2. Khóa NGẪU NHIÊN 32 byte sinh một lần và lưu trong `key_path`, được bọc bằng Windows DPAPI phạm vi MÁY
         (`ogk_storage.key`): sao chép tệp CSDL sang máy khác thì không giải mã được. Đây thay cho khóa suy ra từ
         COMPUTERNAME mà ai trên máy cũng tính ra (AG-17).
      3. (chỉ khi không có `key_path`) khóa suy ra cũ - giữ để đọc dữ liệu đã lưu trước đây.

    Dữ liệu mã hóa bằng khóa suy ra cũ vẫn đọc được (tự dùng khóa cũ khi khóa mới không giải mã được) và sẽ được
    mã hóa lại bằng khóa mới ở lần ghi kế tiếp. Không còn nhánh mã hóa "XOR stream" tự chế: thiếu thư viện
    `cryptography` thì dùng DPAPI, và nếu cũng không có thì báo lỗi rõ ràng.
    """

    KEY_FILE_HEADER = b"OGKKEY1:"

    def __init__(self, env_key: Optional[str] = None, key_path: Optional[str] = None):
        machine_id = os.getenv("COMPUTERNAME", "OGK-WIN-NODE") + "|" + os.getenv("PROCESSOR_IDENTIFIER", "x64")
        self._legacy_key = hashlib.sha256(f"ogk-dpapi-derived-{machine_id}".encode("utf-8")).digest()

        explicit = env_key or os.getenv("OGK_AGENT_STORAGE_KEY", "")
        if explicit:
            self._aes_key = hashlib.sha256(explicit.encode("utf-8")).digest()
        elif key_path:
            self._aes_key = self._load_or_create_key(key_path)
        else:
            self._aes_key = self._legacy_key

    # ------------------------------------------------------------------
    def _load_or_create_key(self, key_path: str) -> bytes:
        try:
            with open(key_path, "rb") as fh:
                blob = fh.read().strip()
            if blob.startswith(self.KEY_FILE_HEADER + b"dpapi:"):
                raw = _dpapi_unprotect(base64.b64decode(blob[len(self.KEY_FILE_HEADER + b"dpapi:"):]))
                if raw and len(raw) == 32:
                    return raw
                logger.error("Không giải mã được khóa lưu trữ bằng DPAPI (%s); dùng khóa cũ để đọc dữ liệu hiện có.", key_path)
                return self._legacy_key
            if blob.startswith(self.KEY_FILE_HEADER + b"plain:"):
                raw = bytes.fromhex(blob[len(self.KEY_FILE_HEADER + b"plain:"):].decode("ascii"))
                if len(raw) == 32:
                    return raw
        except FileNotFoundError:
            pass
        except Exception:
            logger.exception("Không đọc được tệp khóa %s", key_path)
            return self._legacy_key

        key = os.urandom(32)
        protected = _dpapi_protect(key, machine_scope=True)
        if protected is not None:
            payload = self.KEY_FILE_HEADER + b"dpapi:" + base64.b64encode(protected)
        else:
            logger.warning("DPAPI không khả dụng: lưu khóa ở dạng thường (chỉ nên xảy ra ngoài Windows).")
            payload = self.KEY_FILE_HEADER + b"plain:" + key.hex().encode("ascii")
        try:
            os.makedirs(os.path.dirname(os.path.abspath(key_path)), exist_ok=True)
            with open(key_path, "wb") as fh:
                fh.write(payload)
            try:
                os.chmod(key_path, 0o600)
            except OSError:
                pass
        except OSError:
            logger.exception("Không ghi được tệp khóa %s; khóa chỉ tồn tại trong RAM phiên này.", key_path)
        return key

    # ------------------------------------------------------------------
    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        if HAS_AESGCM:
            aesgcm = AESGCM(self._aes_key)
            nonce = os.urandom(12)
            ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
            return "aesgcm:" + base64.urlsafe_b64encode(nonce + ct).decode("ascii")

        protected = _dpapi_protect(plaintext.encode("utf-8"), machine_scope=False)
        if protected is not None:
            return "dpapi:" + base64.urlsafe_b64encode(protected).decode("ascii")
        raise RuntimeError(
            "Không thể mã hóa dữ liệu nhạy cảm: thiếu thư viện 'cryptography' và DPAPI không khả dụng "
            "(pip install cryptography)."
        )

    def decrypt(self, token: str) -> str:
        if not token:
            return ""
        if token.startswith("aesgcm:") and HAS_AESGCM:
            raw = base64.urlsafe_b64decode(token[len("aesgcm:"):].encode("ascii"))
            nonce, ct = raw[:12], raw[12:]
            try:
                return AESGCM(self._aes_key).decrypt(nonce, ct, None).decode("utf-8")
            except Exception:
                if self._aes_key == self._legacy_key:
                    raise
                # Dữ liệu cũ mã hóa bằng khóa suy ra: đọc được, sẽ được mã hóa lại bằng khóa mới ở lần ghi sau
                return AESGCM(self._legacy_key).decrypt(nonce, ct, None).decode("utf-8")

        if token.startswith("dpapi:") and sys.platform == "win32":
            raw = base64.urlsafe_b64decode(token[len("dpapi:"):].encode("ascii"))
            data = _dpapi_unprotect(raw)
            if data is None:
                raise ValueError("Không thể giải mã DPAPI blob.")
            return data.decode("utf-8")

        if token.startswith("hmacstream:"):
            # Định dạng CŨ (chỉ đọc để di chuyển dữ liệu): không còn được sinh ra nữa.
            raw = base64.urlsafe_b64decode(token[len("hmacstream:"):].encode("ascii"))
            nonce, mac, xored = raw[:12], raw[12:28], raw[28:]
            expected_mac = hmac.new(self._legacy_key, nonce + xored, hashlib.sha256).digest()[:16]
            if not hmac.compare_digest(mac, expected_mac):
                raise ValueError("Dữ liệu lưu trữ bị sửa đổi trái phép (MAC mismatch).")
            keystream = hashlib.pbkdf2_hmac("sha256", self._legacy_key, nonce, 1000, dklen=len(xored))
            return bytes(a ^ b for a, b in zip(xored, keystream)).decode("utf-8")

        return token


# ==============================================================================
# 2. THIẾT LẬP ĐẶC QUYỀN CỤC BỘ ACL TRÊN WINDOWS (MỤC 2.2 & F5 BẮT BUỘC)
# ==============================================================================
