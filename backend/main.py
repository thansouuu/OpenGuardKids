"""
Điểm vào của OGK-Server (giữ nguyên lệnh quen thuộc):
    uvicorn main:app          # chạy trực tiếp bằng uvicorn
    python main.py            # HTTP 8000, hoặc HTTPS 8443 nếu có certs/ (xem app.main.server_run_options)
Toàn bộ mã nằm trong package `app/`; tệp này chỉ re-export.
"""

import logging

from app.main import app, logger, server_run_options

__all__ = ["app"]

if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    run_options = server_run_options()
    if "ssl_certfile" not in run_options:
        logger.warning("Chưa có chứng chỉ TLS -> chạy HTTP (chỉ dùng khi phát triển). Tạo bằng: python scripts/gen_cert.py")
    uvicorn.run("main:app", **run_options)
