"""
Package: agent/sync_client
Bộ đồng bộ OGK-Server: Ghép đôi thiết bị 8 ký tự, TLS Certificate Pinning, xác thực HMAC-SHA256, Heartbeat 60s & Lệnh khẩn.
"""

from .client import (
    AgentSyncClient,
    CertificatePinningError,
    PolicyIntegrityError,
    build_tls12_ssl_context,
    compute_cert_sha256,
    get_hardware_fingerprint,
    verify_certificate_pin,
)

__all__ = [
    "AgentSyncClient",
    "CertificatePinningError",
    "PolicyIntegrityError",
    "build_tls12_ssl_context",
    "compute_cert_sha256",
    "get_hardware_fingerprint",
    "verify_certificate_pin",
]
