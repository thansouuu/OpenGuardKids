"""
Module: config.py
Mục đích: Nạp các khóa bí mật của OGK-Server CHỈ từ biến môi trường (BE-09, F5 cấm ghi cứng khóa trong mã):
  - OGK_JWT_SECRET                  : ký JWT phiên Phụ huynh & Access Token thiết bị.
  - OGK_MASTER_AES_KEY              : khóa chính AES-256-GCM mã hóa khóa HMAC của thiết bị / TOTP trong CSDL.
  - OGK_DEFAULT_POLICY_HMAC_SECRET  : khóa máy chủ để ký chính sách khi trẻ chưa ghép đôi thiết bị nào.

Thứ tự nạp: biến môi trường của hệ thống -> file `backend/.env` (đã nằm trong .gitignore, không bao giờ lên Git).
Thiếu khóa nào thì máy chủ DỪNG khởi động, trừ khi `OGK_ENV=lab`: khi đó tự sinh khóa ngẫu nhiên mạnh
và ghi vào `backend/.env` để lần chạy sau vẫn dùng lại (đổi khóa AES sẽ làm hỏng dữ liệu đã mã hóa trong CSDL).
"""

import os
import secrets
from pathlib import Path
from typing import Dict

BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/ (app/core/config.py -> app/core -> app -> backend)
ENV_FILE = BACKEND_DIR / ".env"

REQUIRED_SECRETS = (
    "OGK_JWT_SECRET",
    "OGK_MASTER_AES_KEY",
    "OGK_DEFAULT_POLICY_HMAC_SECRET",
)
MIN_SECRET_LENGTH = 32


def _load_env_file(path: Path) -> None:
    """Đọc các dòng `KEY=VALUE` từ file .env; không ghi đè biến môi trường đã được đặt sẵn."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


def _generate_lab_secrets(missing: list) -> None:
    """Chế độ lab: sinh khóa ngẫu nhiên 64 ký tự cho các khóa còn thiếu và lưu vào backend/.env."""
    lines = ["", "# Tự sinh bởi config.py (OGK_ENV=lab) - KHÔNG commit file này"]
    for key in missing:
        value = secrets.token_urlsafe(48)
        os.environ[key] = value
        lines.append(f"{key}={value}")
    with ENV_FILE.open("a", encoding="utf-8") as env_file:
        env_file.write("\n".join(lines) + "\n")


def load_secrets() -> Dict[str, str]:
    _load_env_file(ENV_FILE)

    missing = [key for key in REQUIRED_SECRETS if not os.environ.get(key)]
    if missing:
        if os.environ.get("OGK_ENV", "").strip().lower() == "lab":
            _generate_lab_secrets(missing)
        else:
            raise RuntimeError(
                "Thiếu khóa bí mật: "
                + ", ".join(missing)
                + ". Đặt biến môi trường hoặc tạo backend/.env (xem backend/.env.example). "
                + "Môi trường lab: đặt OGK_ENV=lab để tự sinh khóa ngẫu nhiên."
            )

    too_short = [key for key in REQUIRED_SECRETS if len(os.environ[key]) < MIN_SECRET_LENGTH]
    if too_short:
        raise RuntimeError(
            f"Khóa bí mật quá ngắn (cần >= {MIN_SECRET_LENGTH} ký tự): " + ", ".join(too_short)
        )
    return {key: os.environ[key] for key in REQUIRED_SECRETS}


SECRETS = load_secrets()
JWT_SECRET = SECRETS["OGK_JWT_SECRET"]
MASTER_AES_KEY = SECRETS["OGK_MASTER_AES_KEY"]
DEFAULT_POLICY_HMAC_SECRET = SECRETS["OGK_DEFAULT_POLICY_HMAC_SECRET"]
