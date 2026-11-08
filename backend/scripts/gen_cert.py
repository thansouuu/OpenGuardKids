"""
Module: gen_cert.py
Mục đích: Sinh chứng chỉ TLS tự ký cho OGK-Server (BE-10, F5 yêu cầu TLS 1.2+) và in fingerprint SHA-256
          để OGK-Agent ghim chứng chỉ (biến môi trường OGK_PINNED_CERT_SHA256, agent/sync_client/client.py).

Cách dùng (trong thư mục backend/):
    python gen_cert.py                      # tạo certs/cert.pem + certs/key.pem cho localhost, 127.0.0.1
    python gen_cert.py --host 192.168.1.10  # thêm IP/tên máy trong mạng LAN để máy con kết nối
Sau đó chạy:
    python -m uvicorn main:app --host 127.0.0.1 --port 8443 --ssl-certfile certs/cert.pem --ssl-keyfile certs/key.pem

Thư mục certs/ nằm trong backend/.gitignore: KHÔNG commit khóa riêng (key.pem) lên Git.
"""

import argparse
import datetime
import hashlib
import ipaddress
import sys
from pathlib import Path
from typing import List

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

DEFAULT_HOSTS = ["localhost", "127.0.0.1"]
CERT_VALID_DAYS = 365


def _san_entries(hosts: List[str]) -> List[x509.GeneralName]:
    entries: List[x509.GeneralName] = []
    for host in hosts:
        try:
            entries.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            entries.append(x509.DNSName(host))
    return entries


def cert_sha256_fingerprint(cert_pem: bytes) -> str:
    """SHA-256 của chứng chỉ dạng DER, chữ thường — đúng định dạng `compute_cert_sha256` của agent."""
    cert = x509.load_pem_x509_certificate(cert_pem)
    return hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest().lower()


def generate_self_signed_cert(out_dir: Path, hosts: List[str]) -> str:
    """Tạo khóa ECDSA P-256 + chứng chỉ tự ký có SAN cho `hosts`; trả về fingerprint SHA-256."""
    out_dir.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "OGK-Server"),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "OpenGuard Kids (lab)")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=CERT_VALID_DAYS))
        .add_extension(x509.SubjectAlternativeName(_san_entries(hosts)), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    key_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    (out_dir / "key.pem").write_bytes(key_pem)
    (out_dir / "cert.pem").write_bytes(cert_pem)
    return cert_sha256_fingerprint(cert_pem)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định không in được tiếng Việt
    parser = argparse.ArgumentParser(description="Sinh chứng chỉ TLS tự ký cho OGK-Server (BE-10).")
    parser.add_argument("--host", action="append", default=[], help="Thêm tên máy / IP vào SAN (lặp lại được)")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "certs"), help="Thư mục lưu chứng chỉ")
    args = parser.parse_args()

    hosts = DEFAULT_HOSTS + [h for h in args.host if h not in DEFAULT_HOSTS]
    fingerprint = generate_self_signed_cert(Path(args.out), hosts)
    print(f"Đã tạo {args.out}/cert.pem và key.pem cho: {', '.join(hosts)}")
    print("Ghim chứng chỉ cho OGK-Agent:")
    print(f"OGK_PINNED_CERT_SHA256={fingerprint}")


if __name__ == "__main__":
    main()
