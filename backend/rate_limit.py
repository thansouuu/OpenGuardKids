"""
Module: rate_limit.py
Mục đích: Giới hạn tần suất request theo địa chỉ IP (BE-08, Mục 2.2 & F5) để chống dò mật khẩu,
          dò mã ghép đôi 8 ký tự và spam đăng ký. Cửa sổ trượt (sliding window) lưu trong RAM,
          không cần thư viện ngoài.

Lưu ý: IP lấy từ `request.client.host`. Nếu sau này đặt server sau reverse proxy (nginx), mọi request sẽ
có cùng IP của proxy -> cần cấu hình uvicorn `--proxy-headers --forwarded-allow-ips=<IP proxy>` để lấy IP thật.
Không tự đọc `X-Forwarded-For` vì client có thể giả mạo header này.
"""

import threading
import time
from collections import OrderedDict, deque
from typing import Deque, Optional, Tuple

from fastapi import HTTPException, Request, status

# Giới hạn theo từng nhóm: (số request tối đa, cửa sổ giây)
LOGIN_LIMIT = (20, 60)          # dò mật khẩu nhiều tài khoản từ 1 IP (khóa 15 phút/tài khoản vẫn giữ nguyên)
REGISTER_LIMIT = (10, 60)       # spam tạo tài khoản
PAIR_LIMIT = (10, 60)           # dò mã ghép đôi 8 ký tự
REFRESH_LIMIT = (30, 60)        # xoay vòng token thiết bị
URGENT_LIMIT = (30, 60)         # lệnh khẩn, gồm giờ tập trung (NC-6)
FORGOT_LIMIT = (5, 60)          # yêu cầu gửi thư đặt lại mật khẩu (NC-11a)
RESET_LIMIT = (10, 60)          # đổi mật khẩu bằng token (NC-11a), tách bucket để gửi thư không chặn bước đặt lại
GLOBAL_API_LIMIT = (600, 60)    # lưới an toàn cho toàn bộ /api (web phụ huynh poll ~25 request/phút)

MAX_TRACKED_KEYS = 50000        # giới hạn bộ nhớ: bỏ khóa cũ nhất khi vượt


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: "OrderedDict[Tuple[str, str], Deque[float]]" = OrderedDict()
        self._lock = threading.Lock()

    def hit(self, bucket: str, key: str, limit: int, window_sec: int) -> Optional[int]:
        """Ghi nhận 1 request; trả về số giây cần chờ nếu đã vượt giới hạn, ngược lại None."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.get((bucket, key))
            if hits is None:
                if len(self._hits) >= MAX_TRACKED_KEYS:
                    self._hits.popitem(last=False)
                hits = deque()
                self._hits[(bucket, key)] = hits
            else:
                self._hits.move_to_end((bucket, key))
            while hits and hits[0] <= now - window_sec:
                hits.popleft()
            if len(hits) >= limit:
                return max(1, int(hits[0] + window_sec - now) + 1)
            hits.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowRateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def too_many_requests(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Quá nhiều yêu cầu từ địa chỉ IP này. Vui lòng thử lại sau {retry_after} giây.",
        headers={"Retry-After": str(retry_after)},
    )


def rate_limit(bucket: str, limit_window: Tuple[int, int]):
    """Tạo dependency FastAPI giới hạn tần suất cho 1 nhóm route: `dependencies=[Depends(rate_limit(...))]`."""
    limit, window_sec = limit_window

    def dependency(request: Request) -> None:
        retry_after = limiter.hit(bucket, client_ip(request), limit, window_sec)
        if retry_after is not None:
            raise too_many_requests(retry_after)

    return dependency
