"""
Module: app/middleware.py
Mục đích: Toàn bộ middleware HTTP của OGK-Server, lắp theo đúng thứ tự trong `install_middleware`:
  1. Giới hạn tần suất toàn /api theo IP (BE-08)         - lớp TRONG cùng
  2. CORS cho web phụ huynh (Vite / Netlify)             - bọc ngoài lớp 1 để phản hồi 429 vẫn có header CORS
  3. Header bảo mật HTTP + ép HTTPS (F5)                 - lớp NGOÀI CÙNG: mọi phản hồi (401, 429, lỗi CORS) đều có header
"""

import os
from typing import List

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.rate_limit import GLOBAL_API_LIMIT, client_ip, limiter, too_many_requests

HSTS_MAX_AGE_SECONDS = int(os.getenv("OGK_HSTS_MAX_AGE", "31536000"))  # 1 năm
HTTPS_PORT = int(os.getenv("OGK_HTTPS_PORT", "8443"))

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def parse_extra_cors_origins() -> List[str]:
    """
    Triển khai web ở địa chỉ khác (ví dụ Netlify): đặt OGK_CORS_ORIGINS=https://ten-site.netlify.app (cách nhau bằng dấu phẩy).
    Chỉ nhận địa chỉ có giao thức http(s) cụ thể; KHÔNG nhận "*" vì đang dùng allow_credentials.
    """
    return [
        o.strip().rstrip("/")
        for o in os.getenv("OGK_CORS_ORIGINS", "").split(",")
        if o.strip().startswith(("http://", "https://")) and "*" not in o
    ]


def request_is_https(request: Request) -> bool:
    """HTTPS thật (uvicorn có chứng chỉ), hoặc đặt OGK_COOKIE_SECURE=1 khi chạy sau proxy giải mã TLS (cùng quy ước với cookie)."""
    return request.url.scheme == "https" or os.getenv("OGK_COOKIE_SECURE", "").strip() == "1"


def _hostname_allows_hsts(request: Request) -> bool:
    """Không gửi HSTS cho `localhost`: trình duyệt nhớ theo TÊN MIỀN (không theo cổng), sẽ ép mọi cổng localhost sang HTTPS."""
    host = (request.url.hostname or "").lower()
    return host != "localhost" and not host.endswith(".localhost")


async def global_api_rate_limit(request: Request, call_next):
    """BE-08: lưới an toàn giới hạn tần suất toàn bộ /api theo IP (các route nhạy cảm có giới hạn chặt hơn riêng)."""
    if request.url.path.startswith("/api/"):
        limit, window_sec = GLOBAL_API_LIMIT
        retry_after = limiter.hit("global_api", client_ip(request), limit, window_sec)
        if retry_after is not None:
            exc = too_many_requests(retry_after)
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)
    return await call_next(request)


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


def install_middleware(app: FastAPI, extra_cors_origins: List[str]) -> None:
    """Starlette: middleware khai báo SAU bọc NGOÀI middleware khai báo trước."""
    app.middleware("http")(global_api_rate_limit)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[*DEFAULT_CORS_ORIGINS, *extra_cors_origins],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(security_headers_and_https)
