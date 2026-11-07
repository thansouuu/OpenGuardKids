"""
Module: mailer.py
Mục đích: Gửi thư cho phụ huynh (NC-5 thông báo, NC-11a đặt lại mật khẩu).

- Có biến môi trường `OGK_SMTP_HOST` thì gửi qua SMTP (STARTTLS; `OGK_SMTP_PORT`, `OGK_SMTP_USER`,
  `OGK_SMTP_PASSWORD`, `OGK_MAIL_FROM`).
- Mặc định (lab) chỉ ghi thư ra `backend/outbox/` (đã .gitignore) và log, không gửi đi đâu.
Lỗi gửi thư không bao giờ làm hỏng API gọi nó.
"""

import logging
import os
import smtplib
import time
import secrets
from email.message import EmailMessage
from pathlib import Path

logger = logging.getLogger("ogk.mailer")

OUTBOX_DIR = Path(__file__).resolve().parent / "outbox"


def send_mail(to_address: str, subject: str, body: str) -> bool:
    message = EmailMessage()
    message["From"] = os.getenv("OGK_MAIL_FROM", "OpenGuard Kids <no-reply@openguardkids.local>")
    message["To"] = to_address
    message["Subject"] = subject
    message.set_content(body)

    try:
        host = os.getenv("OGK_SMTP_HOST", "").strip()
        if host:
            with smtplib.SMTP(host, int(os.getenv("OGK_SMTP_PORT", "587")), timeout=10) as smtp:
                smtp.starttls()
                user = os.getenv("OGK_SMTP_USER", "")
                if user:
                    smtp.login(user, os.getenv("OGK_SMTP_PASSWORD", ""))
                smtp.send_message(message)
        else:
            OUTBOX_DIR.mkdir(exist_ok=True)
            name = f"{int(time.time())}-{secrets.token_hex(4)}.eml"
            (OUTBOX_DIR / name).write_bytes(bytes(message))
        logger.info("Đã gửi thư '%s' tới %s", subject, to_address)
        return True
    except Exception:
        logger.exception("Gửi thư '%s' thất bại", subject)
        return False
