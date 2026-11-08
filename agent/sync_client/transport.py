"""
Module: sync_client/transport.py
Mục đích: Tầng truyền tải HTTP/HTTPS có ghim chứng chỉ (F5) và vòng gọi API.
"""

import http.client
import json
import socket
import ssl
from urllib.parse import urlparse
from typing import Any, Dict, Optional, Tuple

from sync_client.errors import CertificatePinningError
from sync_client.tls import verify_certificate_pin
from sync_client.tls import build_tls12_ssl_context
from sync_client.tls import PinnedHTTPSConnection


class TransportMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # 1. TẦNG TRUYỀN TẢI HTTP/HTTPS CÓ KIỂM TRA CERTIFICATE PINNING (MỤC F5)
    # --------------------------------------------------------------------------
    def _open_tls_socket(self, host: str, port: int) -> ssl.SSLSocket:
        """Mở socket TLS đã xác thực (CA/hệ điều hành) và đã so khớp vân tay chứng chỉ - dùng cho WebSocket (wss)."""
        ctx = build_tls12_ssl_context(ca_file=self.ca_file, pinned=bool(self.pinned_cert_sha256))
        raw = socket.create_connection((host, port), timeout=8.0)
        try:
            tls = ctx.wrap_socket(raw, server_hostname=host)
            if self.pinned_cert_sha256:
                verify_certificate_pin(tls.getpeercert(binary_form=True) or b"", self.pinned_cert_sha256)
            return tls
        except Exception:
            raw.close()
            raise

    def _http_roundtrip(self, method: str, url: str, body: Optional[bytes], headers: Dict[str, str]) -> Tuple[int, str]:
        """Một request HTTP/HTTPS. Với HTTPS: TLS >= 1.2, xác thực chứng chỉ và ghim vân tay TRÊN CHÍNH kết nối này."""
        parsed = urlparse(url)
        is_https = parsed.scheme.lower() == "https"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if is_https else 80)
        target = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
        if is_https:
            ctx = build_tls12_ssl_context(ca_file=self.ca_file, pinned=bool(self.pinned_cert_sha256))
            conn: http.client.HTTPConnection = PinnedHTTPSConnection(
                host, port, expected_pin=self.pinned_cert_sha256, timeout=8.0, context=ctx
            )
        else:
            conn = http.client.HTTPConnection(host, port, timeout=8.0)
        try:
            conn.request(method, target, body=body, headers=headers)
            resp = conn.getresponse()
            return resp.status, resp.read().decode("utf-8", errors="ignore")
        finally:
            conn.close()

    def _request_json(
        self,
        method: str,
        path: str,
        payload: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Any]:
        req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if headers:
            req_headers.update(headers)

        # Nếu dùng TestClient trong kiểm thử tích hợp
        if self.custom_transport is not None:
            resp = self.custom_transport.request(
                method=method.upper(),
                url=path,
                json=payload,
                headers=req_headers,
            )
            try:
                return (resp.status_code, resp.json())
            except Exception:
                return (resp.status_code, {})

        url = f"{self.server_url}{path}"
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
        try:
            status, text = self._http_roundtrip(method.upper(), url, body_bytes, req_headers)
        except CertificatePinningError:
            raise
        except Exception as e:
            return (0, {"detail": str(e)})
        try:
            return (status, json.loads(text) if text else {})
        except ValueError:
            return (status, {"detail": text})
