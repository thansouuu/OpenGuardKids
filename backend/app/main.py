"""
Module: app/main.py
Mục đích: Lắp ráp ứng dụng FastAPI (OGK-Server): vòng đời (CSDL SQLite WAL + tác vụ nền), middleware,
          các router REST/WebSocket, kiểm tra sức khỏe và tham số chạy máy chủ (HTTP/HTTPS).
Điểm vào cho uvicorn nằm ở `backend/main.py` (`uvicorn main:app`) và chỉ re-export `app` từ đây.
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import admin, auth, enroll, features, policy, reports, telemetry
from app.core.database import get_db, init_db
from app.middleware import install_middleware, parse_extra_cors_origins
from app.workers import (
    RETENTION_DAYS,
    background_retention_worker,
    offline_device_worker,
    purge_expired_events_90d,
)

logger = logging.getLogger("ogk.server")

BACKEND_DIR = Path(__file__).resolve().parents[1]
API_VERSION = "1.0.0"
_EXTRA_CORS_ORIGINS = parse_extra_cors_origins()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi tạo bảng CSDL SQLite (WAL mode) và kích hoạt các tác vụ nền (dọn 90 ngày, quét thiết bị ngoại tuyến)."""
    init_db()
    purge_expired_events_90d()
    cleanup_task = asyncio.create_task(background_retention_worker())
    offline_task = asyncio.create_task(offline_device_worker())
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
    version=API_VERSION,
    lifespan=lifespan,
)
install_middleware(app, _EXTRA_CORS_ORIGINS)

for _router_module in (auth, enroll, policy, telemetry, reports, features, admin):
    app.include_router(_router_module.router)


@app.get("/", tags=["Health & System Info"])
@app.get("/api/v1/health", tags=["Health & System Info"])
def health_check(request: Request, db: Session = Depends(get_db)):
    """Kiểm tra trạng thái hoạt động của OGK-Server, chế độ SQLite WAL + Foreign Keys và kênh TLS (BE-10)."""
    journal_mode = db.execute(text("PRAGMA journal_mode;")).scalar()
    foreign_keys = db.execute(text("PRAGMA foreign_keys;")).scalar()
    return {
        "status": "ok",
        "service": "OGK-Server",
        "version": API_VERSION,
        "sqlite_journal_mode": str(journal_mode).lower(),
        "sqlite_foreign_keys": int(foreign_keys or 0),
        "retention_days": RETENTION_DAYS,
        "tls": request.url.scheme == "https",
    }


TLS_CERT_FILE = os.getenv("OGK_TLS_CERTFILE", str(BACKEND_DIR / "certs" / "cert.pem"))
TLS_KEY_FILE = os.getenv("OGK_TLS_KEYFILE", str(BACKEND_DIR / "certs" / "key.pem"))


def server_run_options() -> dict:
    """
    Tham số chạy `python main.py`.
    - BE-10 (F5: TLS 1.2+): có chứng chỉ (python scripts/gen_cert.py) thì HTTPS cổng 8443, ngược lại HTTP cổng 8000.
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
