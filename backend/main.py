"""
Module: main.py
Mục đích: Điểm khởi chạy máy chủ FastAPI (OGK-Server), cấu hình CORS,
          khởi tạo CSDL SQLite (WAL mode), gắn toàn bộ các router REST API & WebSocket,
          và chạy tác vụ nền tự động xóa dữ liệu sự kiện quá 90 ngày (Mục F3 BẮT BUỘC).
"""

import asyncio
import datetime
from contextlib import asynccontextmanager
import logging
import os
import sys
import time
from typing import Optional

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

# Đảm bảo import nội bộ hoạt động dù chạy từ thư mục gốc hay thư mục backend/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, get_db, init_db
from models import Event, Notification, PasswordReset
from notify import scan_offline_devices
from rate_limit import GLOBAL_API_LIMIT, client_ip, limiter, too_many_requests
from routers import auth, enroll, features, policy, reports, telemetry

logger = logging.getLogger("ogk.server")

RETENTION_DAYS = 90
RETENTION_SECONDS = RETENTION_DAYS * 86400


def purge_expired_events_90d(db: Optional[Session] = None) -> int:
    """
    Tự động xóa các bản ghi trong bảng `events` có `ts < now - 90 ngày` (Mục F3 BẮT BUỘC).
    Trả về số lượng bản ghi đã được dọn dẹp.
    """
    own_session = False
    if db is None:
        db = SessionLocal()
        own_session = True
    try:
        cutoff_ts = int(time.time()) - RETENTION_SECONDS
        deleted_count = (
            db.query(Event)
            .filter(Event.ts < cutoff_ts)
            .delete(synchronize_session=False)
        )
        # Thông báo (NC-5) giữ cùng thời hạn 90 ngày; token đặt lại mật khẩu đã hết hạn thì xóa luôn (NC-11a)
        cutoff_dt = datetime.datetime.fromtimestamp(cutoff_ts, datetime.timezone.utc).replace(tzinfo=None)
        db.query(Notification).filter(Notification.created_at < cutoff_dt).delete(synchronize_session=False)
        now_dt = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        db.query(PasswordReset).filter(PasswordReset.expires_at < now_dt).delete(synchronize_session=False)
        db.commit()
        return deleted_count
    finally:
        if own_session:
            db.close()


def run_retention_once() -> bool:
    """
    Chạy 1 lượt dọn dữ liệu 90 ngày. BE-17: trước đây lỗi bị nuốt bằng `except: pass`, dữ liệu quá hạn có thể
    nằm lại mãi (vi phạm F3) mà không ai biết; nay ghi log lỗi kèm stack trace và trả về False.
    """
    try:
        deleted = purge_expired_events_90d()
        if deleted:
            logger.info("Đã xóa %d sự kiện quá %d ngày", deleted, RETENTION_DAYS)
        return True
    except Exception:
        logger.exception("Dọn dữ liệu quá %d ngày thất bại, sẽ thử lại sau", RETENTION_DAYS)
        return False


def run_offline_scan_once() -> int:
    """NC-5: thiết bị không có heartbeat quá 10 phút -> ngoại tuyến + thông báo cho phụ huynh."""
    db = SessionLocal()
    try:
        return scan_offline_devices(db)
    except Exception:
        logger.exception("Quét thiết bị mất kết nối thất bại, sẽ thử lại sau")
        return 0
    finally:
        db.close()


async def _offline_device_worker() -> None:
    while True:
        await asyncio.sleep(60)
        run_offline_scan_once()


async def _background_retention_worker() -> None:
    """Tác vụ nền định kỳ chạy mỗi 6 giờ để xóa dữ liệu sự kiện cũ hơn 90 ngày."""
    while True:
        run_retention_once()
        await asyncio.sleep(6 * 3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi tạo bảng CSDL SQLite (WAL mode) và kích hoạt tiến trình dọn dẹp 90 ngày."""
    init_db()
    purge_expired_events_90d()
    cleanup_task = asyncio.create_task(_background_retention_worker())
    offline_task = asyncio.create_task(_offline_device_worker())
    try:
        yield
    finally:
        cleanup_task.cancel()
        offline_task.cancel()


app = FastAPI(
    title="OpenGuard Kids Server (OGK-Server)",
    description=(
        "Máy chủ trung tâm quản lý chính sách kiểm soát phụ huynh, đồng bộ sự kiện tối thiểu 7 trường (F3/NT2), "
        "ký toàn vẹn HMAC-SHA256 (F4), xác thực Argon2id/AES-GCM (F5) và kênh lệnh khẩn WebSocket < 5s."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def global_api_rate_limit(request: Request, call_next):
    """
    BE-08: lưới an toàn giới hạn tần suất toàn bộ /api theo IP (các route nhạy cảm có giới hạn chặt hơn riêng).
    Khai báo TRƯỚC CORSMiddleware để CORS bọc ngoài: phản hồi 429 vẫn có header CORS, trình duyệt đọc được lỗi.
    """
    if request.url.path.startswith("/api/"):
        limit, window_sec = GLOBAL_API_LIMIT
        retry_after = limiter.hit("global_api", client_ip(request), limit, window_sec)
        if retry_after is not None:
            exc = too_many_requests(retry_after)
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)
    return await call_next(request)


# Cấu hình CORS cho phép Dashboard Phụ huynh & Màn hình Minh bạch của Trẻ kết nối kèm Cookie.
# Triển khai web ở địa chỉ khác (ví dụ Netlify): đặt OGK_CORS_ORIGINS=https://ten-site.netlify.app (cách nhau bằng dấu phẩy).
# Chỉ nhận địa chỉ có giao thức http(s) cụ thể; KHÔNG nhận "*" vì đang dùng allow_credentials.
_EXTRA_CORS_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("OGK_CORS_ORIGINS", "").split(",")
    if o.strip().startswith(("http://", "https://")) and "*" not in o
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *_EXTRA_CORS_ORIGINS,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------------------------------------------
# HEADER BẢO MẬT HTTP + ÉP HTTPS (F5). Khai báo SAU CORSMiddleware nên là lớp NGOÀI CÙNG: mọi phản hồi (kể cả 401, 429,
# lỗi CORS) đều có header, và yêu cầu HTTP thường bị chuyển hướng trước khi chạm tới bất kỳ xử lý nào.
# ---------------------------------------------------------------------------------------------------------------
HSTS_MAX_AGE_SECONDS = int(os.getenv("OGK_HSTS_MAX_AGE", "31536000"))  # 1 năm
HTTPS_PORT = int(os.getenv("OGK_HTTPS_PORT", "8443"))


def request_is_https(request: Request) -> bool:
    """HTTPS thật (uvicorn có chứng chỉ), hoặc đặt OGK_COOKIE_SECURE=1 khi chạy sau proxy giải mã TLS (cùng quy ước với cookie)."""
    return request.url.scheme == "https" or os.getenv("OGK_COOKIE_SECURE", "").strip() == "1"


def _hostname_allows_hsts(request: Request) -> bool:
    """Không gửi HSTS cho `localhost`: trình duyệt nhớ theo TÊN MIỀN (không theo cổng), sẽ ép mọi cổng localhost sang HTTPS."""
    host = (request.url.hostname or "").lower()
    return host != "localhost" and not host.endswith(".localhost")


@app.middleware("http")
async def security_headers_and_https(request: Request, call_next):
    if os.getenv("OGK_REQUIRE_HTTPS", "").strip() == "1" and not request_is_https(request):
        target = request.url.replace(scheme="https", port=HTTPS_PORT)
        return JSONResponse(
            status_code=308,
            content={"detail": "Chỉ chấp nhận HTTPS. Hãy dùng địa chỉ https."},
            headers={"Location": str(target)},
        )
    response = await call_next(request)
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "no-referrer")
    headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        # API chỉ trả JSON: không cho nhúng, không chạy script, không lưu đệm dữ liệu cá nhân
        headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        headers.setdefault("Cache-Control", "no-store")
    if request_is_https(request) and _hostname_allows_hsts(request):
        headers.setdefault("Strict-Transport-Security", f"max-age={HSTS_MAX_AGE_SECONDS}; includeSubDomains")
    return response


# Gắn 5 cụm Router theo kiến trúc trong road_backend.txt
app.include_router(auth.router)
app.include_router(enroll.router)
app.include_router(policy.router)
app.include_router(telemetry.router)
app.include_router(reports.router)
app.include_router(features.router)


@app.get("/demo", tags=["Frontend Demo UI"], include_in_schema=False)
def serve_demo_frontend():
    """Trả về giao diện Web Dashboard & Bộ mô phỏng OGK-Agent trực tiếp tại http://localhost:8000/demo."""
    demo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "demo.html")
    return FileResponse(demo_path, media_type="text/html")


@app.get("/", tags=["Health & System Info"])
@app.get("/api/v1/health", tags=["Health & System Info"])
def health_check(request: Request, db: Session = Depends(get_db)):
    """Kiểm tra trạng thái hoạt động của OGK-Server, chế độ SQLite WAL + Foreign Keys và kênh TLS (BE-10)."""
    journal_mode = db.execute(text("PRAGMA journal_mode;")).scalar()
    foreign_keys = db.execute(text("PRAGMA foreign_keys;")).scalar()
    return {
        "status": "ok",
        "service": "OGK-Server",
        "version": "1.0.0",
        "sqlite_journal_mode": str(journal_mode).lower(),
        "sqlite_foreign_keys": int(foreign_keys or 0),
        "retention_days": RETENTION_DAYS,
        "tls": request.url.scheme == "https",
    }


TLS_CERT_FILE = os.getenv("OGK_TLS_CERTFILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "certs", "cert.pem"))
TLS_KEY_FILE = os.getenv("OGK_TLS_KEYFILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "certs", "key.pem"))


def server_run_options() -> dict:
    """
    Tham số chạy `python main.py`.
    - BE-10 (F5: TLS 1.2+): có chứng chỉ (python gen_cert.py) thì HTTPS cổng 8443, ngược lại HTTP cổng 8000.
      ssl của Python 3.10+ mặc định chặn TLS < 1.2 cho PROTOCOL_TLS_SERVER mà uvicorn sử dụng.
    - BE-17: mặc định chỉ nghe 127.0.0.1 và tắt auto-reload (trước đây `0.0.0.0` + `reload=True` mở server cho cả
      mạng LAN ở chế độ phát triển). Máy con ở máy khác trong LAN: đặt OGK_HOST=0.0.0.0 (nên kèm TLS).
      Bật reload khi code: OGK_RELOAD=1.
    """
    options = {
        "host": os.getenv("OGK_HOST", "127.0.0.1"),
        "reload": os.getenv("OGK_RELOAD", "").strip() == "1",
        # Mục 1.3: không tin X-Forwarded-For (uvicorn mặc định tin header này từ 127.0.0.1, ai trên máy chủ cũng
        # gửi được IP giả vào nhật ký kiểm toán). Chạy sau reverse proxy thật thì bật lại và khai báo IP proxy.
        "proxy_headers": False,
    }
    if os.path.exists(TLS_CERT_FILE) and os.path.exists(TLS_KEY_FILE):
        options.update(port=8443, ssl_certfile=TLS_CERT_FILE, ssl_keyfile=TLS_KEY_FILE)
    else:
        options.update(port=8000)
    return options


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    run_options = server_run_options()
    if "ssl_certfile" not in run_options:
        logger.warning("Chưa có chứng chỉ TLS -> chạy HTTP (chỉ dùng khi phát triển). Tạo bằng: python gen_cert.py")
    uvicorn.run("main:app", **run_options)
