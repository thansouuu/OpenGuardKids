"""
Module: sync_client/tls.py
Mục đích: TLS 1.2+ và ghim chứng chỉ SHA-256 (F5): băm chứng chỉ, kiểm tra ghim, tạo SSL context, kết nối HTTPS có ghim.
"""

import logging
import hashlib
import hmac
import http.client
import os
import ssl
from typing import Optional

from sync_client.errors import CertificatePinningError

logger = logging.getLogger("ogk.agent.sync")


def compute_cert_sha256(der_cert_bytes: bytes) -> str:
    """Tính mã băm SHA-256 (hex viết thường) của chứng chỉ X.509 dạng DER."""
    if not der_cert_bytes:
        return ""
    return hashlib.sha256(der_cert_bytes).hexdigest().lower()


def verify_certificate_pin(der_cert_bytes: bytes, expected_sha256_pin: str) -> bool:
    """
    Kiểm tra chứng chỉ máy chủ khớp với mã băm SHA-256 đã ghim (Certificate Pinning - Mục F5 BẮT BUỘC):
    'Kênh truyền: TLS 1.2+ (có thể dùng CA tự ký trong môi trường phòng lab);
     agent ghim chứng chỉ (certificate pinning) và từ chối kết nối khi không khớp.'
    """
    clean_expected = (expected_sha256_pin or "").replace(":", "").strip().lower()
    if not clean_expected:
        return True
    actual = compute_cert_sha256(der_cert_bytes)
    if not actual or not hmac.compare_digest(actual, clean_expected):
        raise CertificatePinningError(
            f"Từ chối kết nối TLS (Certificate Pinning Mismatch): "
            f"Kỳ vọng SHA-256={clean_expected}, nhưng nhận được={actual}."
        )
    return True


def build_tls12_ssl_context(
    ca_file: Optional[str] = None,
    allow_self_signed_lab: bool = False,
    pinned: bool = False,
) -> ssl.SSLContext:
    """
    SSLContext tối thiểu TLS 1.2 (F5). MẶC ĐỊNH BẬT xác thực chứng chỉ (AG-16):
    - có `ca_file` (CA tự ký của phòng lab): xác thực đầy đủ chuỗi + tên máy chủ theo CA đó;
    - `pinned=True` (đã ghim SHA-256): bỏ xác thực chuỗi CA, thay bằng so khớp vân tay chứng chỉ NGAY TRÊN
      kết nối đang dùng (xem PinnedHTTPSConnection / _open_tls_socket) - MITM không có đúng chứng chỉ thì bị từ chối;
    - `allow_self_signed_lab=True` hoặc biến môi trường OGK_ALLOW_INSECURE_LAB=1: tắt xác thực (CHỈ để thử nghiệm);
    - còn lại: dùng kho CA của hệ điều hành.
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if ca_file and os.path.exists(ca_file):
        ctx.load_verify_locations(cafile=ca_file)
    elif pinned:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    elif allow_self_signed_lab or os.getenv("OGK_ALLOW_INSECURE_LAB", "") == "1":
        logger.warning("TẮT xác thực chứng chỉ TLS (OGK_ALLOW_INSECURE_LAB) - chỉ dùng trong phòng lab!")
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    else:
        ctx.load_default_certs()
    return ctx


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS kiểm tra vân tay chứng chỉ ngay sau bắt tay TLS và TRƯỚC KHI gửi bất kỳ byte yêu cầu nào."""

    def __init__(self, host, port=None, expected_pin: str = "", **kwargs):
        super().__init__(host, port, **kwargs)
        self.expected_pin = expected_pin

    def connect(self):
        super().connect()
        if self.expected_pin:
            try:
                verify_certificate_pin(self.sock.getpeercert(binary_form=True) or b"", self.expected_pin)
            except CertificatePinningError:
                self.close()
                raise
