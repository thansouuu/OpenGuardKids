"""
Module: sync_client/errors.py
Mục đích: Ngoại lệ của bộ đồng bộ: ghim chứng chỉ lệch (F5) và chính sách sai chữ ký / hạ cấp phiên bản (F4).
"""

import ssl


class CertificatePinningError(ssl.SSLError):
    """Ngoại lệ bắn ra khi chứng chỉ TLS của máy chủ không khớp với mã băm SHA-256 đã ghim (Mục F5)."""


class PolicyIntegrityError(ValueError):
    """Ngoại lệ bắn ra khi gói chính sách bị sửa đổi (sai chữ ký HMAC-SHA256) hoặc bị hạ cấp phiên bản (Mục F4)."""
