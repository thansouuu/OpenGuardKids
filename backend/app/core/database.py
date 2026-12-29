"""
Module: database.py
Mục đích: Kết nối SQLite, bật chế độ WAL (Write-Ahead Logging - đọc/ghi đồng thời)
          và kiểm tra ràng buộc khóa ngoại (Foreign Keys).
Tuân thủ Mục 2.2 trong Đặc tả Kỹ thuật OGK-Server.
"""

import os
from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# BE-17: đường dẫn TUYỆT ĐỐI tới backend/ogk_server.db. Trước đây `./ogk_server.db` phụ thuộc thư mục đang đứng khi
# chạy uvicorn, nên chạy từ thư mục gốc sẽ tạo ra 1 CSDL khác (dữ liệu "biến mất").
DEFAULT_DB_PATH = os.path.join(str(Path(__file__).resolve().parents[2]), "ogk_server.db")
DATABASE_URL = os.getenv("OGK_DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    future=True,
)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    """
    Tự động kích hoạt chế độ WAL (Write-Ahead Logging) và Foreign Keys
    ngay khi mỗi kết nối SQLite được thiết lập để tránh lỗi 'database is locked'
    khi Agent gửi nhịp tim/sự kiện đồng thời với Phụ huynh xem báo cáo.
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
    finally:
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Cấp phiên kết nối CSDL (DB Session) cho mỗi HTTP request / tác vụ."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Khởi tạo toàn bộ các bảng CSDL nếu chưa tồn tại."""
    import app.models as models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


# Cột thêm sau khi CSDL đã có dữ liệu (create_all không sửa bảng cũ): (bảng, cột, kiểu SQL kèm mặc định)
_ADDED_COLUMNS = [
    ("policies", "offline_weekday_limit_minutes", "INTEGER NOT NULL DEFAULT 30"),
    ("policies", "offline_weekend_limit_minutes", "INTEGER NOT NULL DEFAULT 45"),
    ("policies", "break_reminder_minutes", "INTEGER NOT NULL DEFAULT 0"),
    ("policies", "break_length_minutes", "INTEGER NOT NULL DEFAULT 5"),
    # NC-11a: CSDL tạo từ bản đầu của bảng password_resets (chưa có đếm lần nhập sai TOTP / IP yêu cầu)
    ("password_resets", "failed_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("password_resets", "requested_ip", "VARCHAR(64)"),
    # Agent báo đang ở chế độ thực thi (khóa máy thật) hay chế độ thử
    ("devices", "enforcing", "BOOLEAN NOT NULL DEFAULT 0"),
    ("policies", "block_reasons_json", "TEXT NOT NULL DEFAULT '{}'"),
]


def _add_missing_columns() -> None:
    """Migration tối giản cho SQLite: thêm cột mới có giá trị mặc định vào CSDL đã tạo trước đó (NC-1, NC-4)."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        for table, column, ddl in _ADDED_COLUMNS:
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table});")}
            if column not in existing:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl};")
