"""
Module: mailer.py
Mục đích: Gửi email của OGK-Server (hiện dùng cho "Quên mật khẩu", NC-11a).

  - Có cấu hình SMTP (biến môi trường hoặc backend/.env): gửi thật.
        OGK_SMTP_HOST        máy chủ SMTP (bắt buộc để gửi thật)
        OGK_SMTP_PORT        587 (starttls, mặc định) | 465 (ssl) | 25/2525 (none)
        OGK_SMTP_SECURITY    starttls (mặc định) | ssl | none  (nếu bỏ trống mà cổng là 465 thì tự dùng ssl)
        OGK_SMTP_USER / OGK_SMTP_PASSWORD   tài khoản đăng nhập SMTP (mật khẩu ứng dụng / SMTP key / API key)
        OGK_SMTP_FROM        địa chỉ người gửi (mặc định = OGK_SMTP_USER). Phải là địa chỉ nhà cung cấp cho phép gửi.
        OGK_SMTP_FROM_NAME   tên hiển thị (mặc định "OpenGuard Kids")
  - Không cấu hình SMTP (chế độ lab): KHÔNG gửi đi đâu cả, chỉ ghi thư vào `backend/outbox/*.txt`
    (đã nằm trong .gitignore). Log chỉ ghi ĐƯỜNG DẪN tệp, không ghi nội dung thư (có liên kết đặt lại mật khẩu).

Gửi thư chạy ở tác vụ nền (BackgroundTasks) nên không làm chậm / lộ khác biệt thời gian của API.
Nhập khóa Gmail một lần:          python mailer.py setup            (hỏi địa chỉ + mật khẩu ứng dụng, ghi backend/.env, gửi thư thử)
Kiểm tra cấu hình ngoài server:   python mailer.py check            (in cấu hình, KHÔNG in mật khẩu)
                                  python mailer.py send ban@gmail.com   (gửi thư thử, in rõ lỗi nếu có)
"""

import logging
import os
import re
import smtplib
import socket
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("ogk.mailer")

OUTBOX_DIR = Path(__file__).resolve().parents[2] / "outbox"
DEFAULT_WEB_URL = "http://localhost:5173"
SMTP_TIMEOUT_SECONDS = 15

# Lý do lỗi gần nhất (chỉ để chẩn đoán qua `python mailer.py send ...`; không chứa nội dung thư)
last_error: str = ""


def public_web_url(scheme: Optional[str] = None) -> str:
    """
    Địa chỉ web phụ huynh đặt trong liên kết gửi qua email.
    - Đặt OGK_PUBLIC_WEB_URL thì dùng đúng giá trị đó (ví dụ địa chỉ triển khai).
    - Không đặt (chạy local): http://localhost:5173, hoặc https://localhost:5173 khi yêu cầu tới backend là HTTPS
      (tức đang chạy `npm run dev:https`). Chỉ dựa vào giao thức của kết nối, KHÔNG dùng header Host/Origin do client gửi
      (tránh tấn công "đầu độc liên kết đặt lại mật khẩu").
    """
    explicit = os.getenv("OGK_PUBLIC_WEB_URL", "").strip().rstrip("/")
    if explicit:
        return explicit
    return ("https" if scheme == "https" else "http") + "://localhost:5173"


def smtp_configured() -> bool:
    return bool(os.getenv("OGK_SMTP_HOST", "").strip())


def smtp_settings() -> Dict[str, object]:
    """Cấu hình SMTP hiệu lực (đã chuẩn hóa)."""
    port = int(os.getenv("OGK_SMTP_PORT", "587").strip() or "587")
    security = os.getenv("OGK_SMTP_SECURITY", "").strip().lower()
    if not security:
        security = "ssl" if port == 465 else "starttls"
    user = os.getenv("OGK_SMTP_USER", "").strip()
    return {
        "host": os.getenv("OGK_SMTP_HOST", "").strip(),
        "port": port,
        "security": security,
        "user": user,
        "password": os.getenv("OGK_SMTP_PASSWORD", ""),
        "from_addr": os.getenv("OGK_SMTP_FROM", "").strip() or user or "noreply@openguardkids.local",
        "from_name": os.getenv("OGK_SMTP_FROM_NAME", "OpenGuard Kids").strip() or "OpenGuard Kids",
    }


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value)[:60] or "mail"


def _explain_smtp_error(exc: Exception, cfg: Dict[str, object]) -> str:
    """Câu giải thích lỗi SMTP bằng tiếng Việt (không chứa mật khẩu)."""
    host, port = cfg["host"], cfg["port"]
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return (
            "Đăng nhập SMTP bị từ chối: tài khoản hoặc mật khẩu không đúng. Gmail cần 'Mật khẩu ứng dụng' 16 ký tự TẠO TRONG CHÍNH "
            "TÀI KHOẢN GỬI (không dùng mật khẩu đăng nhập thường; tài khoản phải bật Xác minh 2 bước; tạo lại nếu đã xóa hoặc nghi sai). "
            "Brevo/SendGrid/Resend cần SMTP key/API key đúng."
        )
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "Nhà cung cấp từ chối địa chỉ người gửi (OGK_SMTP_FROM): phải trùng tài khoản hoặc là địa chỉ đã xác minh."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "Nhà cung cấp từ chối địa chỉ người nhận (bản thử nghiệm/sandbox thường chỉ cho gửi tới địa chỉ của chính bạn)."
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return f"Hết thời gian chờ khi kết nối {host}:{port} (mạng chặn cổng SMTP hoặc sai cổng/OGK_SMTP_SECURITY)."
    if isinstance(exc, (ConnectionRefusedError, socket.gaierror)):
        return f"Không kết nối được tới {host}:{port} (sai OGK_SMTP_HOST/OGK_SMTP_PORT hoặc tường lửa chặn)."
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return (
            f"Máy chủ {host}:{port} ngắt kết nối giữa chừng. Nếu đã kết nối được mà bị ngắt lúc đăng nhập thì thường là "
            "tài khoản/mật khẩu không được chấp nhận (Gmail: tạo lại 'Mật khẩu ứng dụng' đúng tài khoản gửi); "
            "nếu bị ngắt ngay khi kết nối thì kiểm tra tường lửa/antivirus chặn cổng SMTP hoặc thử OGK_SMTP_PORT=465 với OGK_SMTP_SECURITY=ssl."
        )
    if isinstance(exc, smtplib.SMTPNotSupportedError):
        return f"Máy chủ {host}:{port} không hỗ trợ kiểu bảo mật/xác thực đã chọn: thử OGK_SMTP_SECURITY=ssl với cổng 465, hoặc starttls với cổng 587."
    return f"Gửi thư thất bại: {type(exc).__name__}: {exc}"


def _open_session(cfg: Dict[str, object]) -> smtplib.SMTP:
    """Mở kết nối SMTP theo cấu hình (ssl hoặc starttls hoặc không mã hóa) và chào EHLO."""
    if cfg["security"] == "ssl":
        server: smtplib.SMTP = smtplib.SMTP_SSL(str(cfg["host"]), int(cfg["port"]), timeout=SMTP_TIMEOUT_SECONDS)
    else:
        server = smtplib.SMTP(str(cfg["host"]), int(cfg["port"]), timeout=SMTP_TIMEOUT_SECONDS)
    server.ehlo()
    if cfg["security"] == "starttls":
        server.starttls()
        server.ehlo()
    return server


def _close_quietly(server: smtplib.SMTP) -> None:
    try:
        server.quit()
    except Exception:
        try:
            server.close()
        except Exception:
            pass


def _write_outbox(to_email: str, subject: str, body: str) -> str:
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTBOX_DIR / f"{int(time.time() * 1000)}_{_safe_filename(to_email)}.txt"
    path.write_text(f"To: {to_email}\nSubject: {subject}\n\n{body}\n", encoding="utf-8")
    return str(path)


def fallback_enabled() -> bool:
    """SMTP lỗi thì vẫn ghi thư vào outbox để demo local không bị đứng. Tắt (=0) khi chạy thật."""
    return os.getenv("OGK_MAIL_FALLBACK_OUTBOX", "1").strip() != "0"


def send_mail(to_email: str, subject: str, body: str, html: Optional[str] = None) -> str:
    """
    Gửi thư (văn bản thuần, kèm bản HTML nếu có). Trả "smtp" nếu đã gửi qua SMTP; đường dẫn tệp trong outbox ở chế độ lab;
    "" nếu SMTP lỗi (lỗi chỉ được ghi log, không ném ra ngoài; thư vẫn được lưu vào outbox làm dự phòng, trừ khi
    OGK_MAIL_FALLBACK_OUTBOX=0). Không bao giờ ghi nội dung thư vào log.
    """
    global last_error
    last_error = ""
    if smtp_configured():
        cfg: Dict[str, object] = {}
        try:
            cfg = smtp_settings()
            msg = EmailMessage()
            msg["From"] = formataddr((str(cfg["from_name"]), str(cfg["from_addr"])))
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.set_content(body)
            if html:
                msg.add_alternative(html, subtype="html")

            server = _open_session(cfg)
            try:
                if cfg["user"]:
                    try:
                        server.login(str(cfg["user"]), str(cfg["password"]))
                    except smtplib.SMTPServerDisconnected:
                        # Gmail (và vài máy chủ khác) ngắt kết nối thay vì trả "535 sai mật khẩu" khi nhận AUTH PLAIN với
                        # thông tin không được chấp nhận. Thử lại bằng AUTH LOGIN để nhận được câu trả lời rõ ràng
                        # (đúng thì gửi được, sai thì ra lỗi đăng nhập thật thay vì "ngắt kết nối").
                        _close_quietly(server)
                        server = _open_session(cfg)
                        server.esmtp_features["auth"] = "LOGIN"
                        server.login(str(cfg["user"]), str(cfg["password"]))
                server.send_message(msg)
            finally:
                _close_quietly(server)
            logger.info("Đã gửi email qua SMTP %s:%s tới %s", cfg["host"], cfg["port"], to_email)
            return "smtp"
        except Exception as exc:
            last_error = _explain_smtp_error(exc, cfg or {"host": os.getenv("OGK_SMTP_HOST"), "port": os.getenv("OGK_SMTP_PORT")})
            logger.error("Gửi email qua SMTP thất bại: %s", last_error)
            if fallback_enabled():
                logger.warning("Đã lưu thư dự phòng vào %s (mở tệp để lấy liên kết)", _write_outbox(to_email, subject, body))
            return ""

    path = _write_outbox(to_email, subject, body)
    logger.info("Chưa cấu hình SMTP: thư gửi tới %s được ghi vào %s", to_email, path)
    return path


def send_mail_background(to_email: str, subject: str, body: str, html: Optional[str] = None) -> None:
    """
    Gửi thư ở luồng nền và trả về NGAY. Dùng cho thư thông báo gửi từ bên trong một yêu cầu HTTP (ví dụ trẻ xin thêm giờ):
    SMTP chậm hoặc sai cấu hình có thể mất tới ~30 giây, không được làm treo yêu cầu của máy trẻ (agent chờ tối đa 8 giây).
    Lỗi gửi chỉ được ghi log (send_mail đã tự xử lý), không bao giờ ném ra ngoài.
    """
    import threading

    def _run() -> None:
        try:
            send_mail(to_email, subject, body, html)  # tra tên lúc chạy: test có thể thay send_mail
        except Exception:
            logger.exception("Gửi thư nền thất bại")

    threading.Thread(target=_run, name="ogk-mail", daemon=True).start()


def latest_outbox_file(to_email: Optional[str] = None) -> Optional[Path]:
    """Dùng trong test / lab: thư mới nhất trong outbox (có thể lọc theo người nhận)."""
    if not OUTBOX_DIR.exists():
        return None
    files = sorted(OUTBOX_DIR.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if to_email:
        key = _safe_filename(to_email)
        files = [f for f in files if key in f.name]
    return files[0] if files else None


# ------------------------------------------------------------------------------
# Dòng lệnh chẩn đoán:  python mailer.py check | send <email>
# ------------------------------------------------------------------------------
ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def upsert_env_file(path: Path, updates: Dict[str, str]) -> None:
    """Ghi/ cập nhật các dòng KEY=VALUE trong tệp .env (giữ nguyên các dòng khác; không nhân đôi khóa)."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    remaining = dict(updates)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.lstrip().startswith("#") and key in remaining:
            out.append(f"{key}={remaining.pop(key)}")
        else:
            out.append(line)
    if remaining:
        out.append("")
        out.append("# Gửi email thật (python mailer.py setup)")
        out.extend(f"{k}={v}" for k, v in remaining.items())
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def setup_gmail(input_fn=input, getpass_fn=None, env_path: Path = ENV_PATH) -> Dict[str, str]:
    """Hỏi địa chỉ Gmail + mật khẩu ứng dụng (không hiện khi gõ), ghi vào backend/.env và nạp vào tiến trình."""
    import getpass

    getpass_fn = getpass_fn or getpass.getpass
    print("Gửi email thật bằng Gmail. Cần: (1) bật Xác minh 2 bước cho tài khoản Google,")
    print("(2) tạo 'Mật khẩu ứng dụng' tại https://myaccount.google.com/apppasswords (16 ký tự).")
    address = input_fn("Địa chỉ Gmail dùng để gửi: ").strip()
    password = getpass_fn("Mật khẩu ứng dụng (gõ sẽ không hiện, dán được): ").replace(" ", "").strip()
    if "@" not in address or len(password) < 8:
        raise ValueError("Địa chỉ Gmail hoặc mật khẩu ứng dụng không hợp lệ.")
    values = {
        "OGK_SMTP_HOST": "smtp.gmail.com",
        "OGK_SMTP_PORT": "587",
        "OGK_SMTP_SECURITY": "starttls",
        "OGK_SMTP_USER": address,
        "OGK_SMTP_PASSWORD": password,
        "OGK_SMTP_FROM": address,
    }
    upsert_env_file(env_path, values)
    os.environ.update(values)
    print(f"Đã lưu cấu hình vào {env_path} (tệp này nằm trong .gitignore, không lên Git).")
    return values


def _cli(argv: list) -> int:
    from app.core import config  # noqa: F401  nạp backend/.env vào biến môi trường (giống lúc chạy server)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = argv[1] if len(argv) > 1 else "check"
    if cmd == "setup":
        try:
            values = setup_gmail()
        except (ValueError, KeyboardInterrupt, EOFError) as exc:
            print("Đã hủy:", exc)
            return 1
        return _cli(["mailer", "send", values["OGK_SMTP_USER"]])
    if cmd == "check":
        if not smtp_configured():
            print("Chưa cấu hình SMTP (thiếu OGK_SMTP_HOST): thư sẽ được ghi vào backend/outbox, KHÔNG gửi thật.")
            return 1
        cfg = smtp_settings()
        print(f"SMTP: {cfg['host']}:{cfg['port']}  bảo mật={cfg['security']}")
        print(f"Tài khoản: {cfg['user'] or '(không đăng nhập)'}   Mật khẩu: {'đã đặt (%d ký tự)' % len(str(cfg['password'])) if cfg['password'] else 'CHƯA ĐẶT'}")
        print(f"Người gửi: {cfg['from_name']} <{cfg['from_addr']}>")
        print(f"Địa chỉ web trong liên kết (OGK_PUBLIC_WEB_URL): {public_web_url()}")
        return 0
    if cmd == "send" and len(argv) > 2:
        if not smtp_configured():
            print("Chưa cấu hình SMTP: không gửi thật. Xem backend/.env.example.")
            return 1
        result = send_mail(argv[2], "OpenGuard Kids: thư thử SMTP", "Nếu bạn đọc được thư này thì cấu hình SMTP của OGK-Server đã đúng.")
        if result == "smtp":
            print(f"OK: đã gửi thư thử tới {argv[2]}. Hãy kiểm tra hộp thư (kể cả thư rác).")
            return 0
        print("LỖI:", last_error or "không rõ nguyên nhân")
        return 2
    print("Cách dùng: python -m app.services.mailer setup | check | send <email nhận>")
    return 64


if __name__ == "__main__":
    sys.exit(_cli(sys.argv))
