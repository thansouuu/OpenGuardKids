"""
Gán vai trò cho một tài khoản đã đăng ký. Chỉ chạy được ngay trên máy chủ (cần quyền ghi CSDL), không có API tương đương.

Chạy từ thư mục backend/:
    python scripts/set_role.py <email> admin     # cấp quyền quản trị hệ thống
    python scripts/set_role.py <email> parent    # trả về phụ huynh thường
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.models import User  # noqa: E402

ALLOWED_ROLES = ("parent", "admin")  # child-view không phải tài khoản: đó là token chỉ đọc gắn với hồ sơ trẻ


def set_role(db, email: str, role: str) -> bool:
    if role not in ALLOWED_ROLES:
        raise ValueError(f"Vai trò phải là một trong: {', '.join(ALLOWED_ROLES)}")
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user:
        return False
    user.role = role
    db.commit()
    return True


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[2] not in ALLOWED_ROLES:
        sys.exit(__doc__)
    init_db()
    with SessionLocal() as session:
        if not set_role(session, sys.argv[1], sys.argv[2]):
            sys.exit("Không tìm thấy tài khoản với email này.")
    print(f"Đã đặt vai trò '{sys.argv[2]}'.")
