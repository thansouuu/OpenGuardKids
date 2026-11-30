"""
Module: process_monitor/localclock.py
Mục đích: Giờ ĐỊA PHƯƠNG của agent theo múi giờ đã GHIM, không theo múi giờ hiện tại của Windows.

Tài khoản thường trên Windows 10/11 được phép đổi múi giờ. Nếu agent đổi giờ đáng tin cậy (epoch) sang giờ địa phương
theo múi giờ của Windows, trẻ đổi múi giờ là thoát được giờ giới nghiêm / lịch tuần, và đổi sang múi giờ "đã sang ngày
mai" thì hạn mức trong ngày bị đặt lại. Vì vậy agent ghim độ lệch UTC lúc ghép đôi (lúc có phụ huynh) và luôn dùng độ
lệch đó; múi giờ Windows khác độ lệch đã ghim thì báo như chỉnh đồng hồ.

GIỚI HẠN: ghim theo ĐỘ LỆCH cố định nên không tự theo giờ mùa hè (DST). Việt Nam không dùng DST; nơi có DST hoặc khi
gia đình chuyển múi giờ thì ghép đôi lại để ghim độ lệch mới.
"""

import datetime
import time
from typing import Optional

MAX_OFFSET_MINUTES = 14 * 60

_pinned_offset_minutes: Optional[int] = None


def system_offset_minutes(ts: Optional[float] = None) -> int:
    """Độ lệch UTC (phút) theo múi giờ hiện tại của Windows."""
    lt = time.localtime(time.time() if ts is None else ts)
    return int(lt.tm_gmtoff // 60)


def valid_offset(value) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return None
    return minutes if -MAX_OFFSET_MINUTES <= minutes <= MAX_OFFSET_MINUTES else None


def set_pinned_offset_minutes(value) -> None:
    """Ghim độ lệch UTC (phút). None = bỏ ghim (dùng múi giờ của Windows)."""
    global _pinned_offset_minutes
    _pinned_offset_minutes = None if value is None else valid_offset(value)


def get_pinned_offset_minutes() -> Optional[int]:
    return _pinned_offset_minutes


def effective_offset_minutes(ts: Optional[float] = None) -> int:
    return _pinned_offset_minutes if _pinned_offset_minutes is not None else system_offset_minutes(ts)


def _tz(ts: Optional[float] = None) -> datetime.timezone:
    return datetime.timezone(datetime.timedelta(minutes=effective_offset_minutes(ts)))


def local_datetime(ts: Optional[float] = None) -> datetime.datetime:
    """Giờ địa phương (naive) của mốc `ts` (epoch giây)."""
    ts = time.time() if ts is None else float(ts)
    return datetime.datetime.fromtimestamp(ts, _tz(ts)).replace(tzinfo=None)


def local_today() -> datetime.date:
    return local_datetime().date()


def local_to_timestamp(naive_local: datetime.datetime) -> float:
    """Ngược lại của local_datetime: giờ địa phương (naive) -> epoch giây."""
    return naive_local.replace(tzinfo=_tz()).timestamp()


def strftime_local(fmt: str, ts: Optional[float] = None) -> str:
    return local_datetime(ts).strftime(fmt)


def format_offset(minutes: int) -> str:
    sign = "+" if minutes >= 0 else "-"
    h, m = divmod(abs(int(minutes)), 60)
    return f"UTC{sign}{h}" + (f":{m:02d}" if m else "")
