"""
Module: tray_ui/tray_manager.py
Mục đích: TrayUIManager, biểu tượng khay hệ thống minh bạch (NT1, NT3, NT4, NT5) và chống lạm dụng F5: không có chế độ ẩn, không hiển thị được thì agent tự dừng.
"""

import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from tray_ui.ipc_client import LocalIPCClient  # noqa: F401  (re-export; dùng cho kiểu dữ liệu)
from tray_ui.ipc_server import LocalIPCServer  # noqa: F401  (re-export)


class AntiAbuseVisibilityError(RuntimeError):
    """
    Ngoại lệ bắn ra theo quy định Chống lạm dụng (Mục F5 BẮT BUỘC):
    'Sản phẩm không được có chế độ ẩn. Nếu không thể hiển thị biểu tượng, agent phải tự dừng.'
    """


class TrayUIManager:
    """
    Quản lý biểu tượng khay hệ thống (Tray Icon), thông báo minh bạch (NT1),
    nút xin thêm giờ / báo chặn nhầm (NT3), và cơ chế tự dừng khi không hiển thị được biểu tượng (F5).
    """

    def __init__(
        self,
        ipc_client: Optional[LocalIPCClient] = None,
        hidden_mode: bool = False,
        can_display_icon: bool = True,
        on_self_stop_callback: Optional[Callable[[str], None]] = None,
    ):
        self.ipc_client = ipc_client
        self.hidden_mode = hidden_mode
        self.can_display_icon = can_display_icon
        self.on_self_stop_callback = on_self_stop_callback

        self.is_icon_visible: bool = False
        self.startup_notification_shown: bool = False
        self.notifications_history: List[Dict[str, Any]] = []

    def enforce_anti_stealth_and_start(self) -> bool:
        """
        Kiểm tra nghiêm ngặt điều kiện hiển thị minh bạch theo Mục F5 & Nguyên tắc NT1:
        'Sản phẩm không được có chế độ ẩn. Nếu không thể hiển thị biểu tượng, agent phải tự dừng.'
        """
        if self.hidden_mode or not self.can_display_icon:
            self.is_icon_visible = False
            stop_reason = (
                "Chống lạm dụng (Mục F5): OpenGuard Kids cấm tuyệt đối chế độ chạy ẩn! "
                "Không thể hiển thị biểu tượng khay hệ thống nên Agent tự động dừng hoạt động."
            )
            if self.on_self_stop_callback:
                self.on_self_stop_callback(stop_reason)
            raise AntiAbuseVisibilityError(stop_reason)

        self.is_icon_visible = True
        self.notify(
            title="🛡️ OpenGuard Kids đang đồng hành cùng con (NT1)",
            message=(
                "Hệ thống hỗ trợ quản lý thời gian và lọc web an toàn đã khởi động minh bạch. "
                "Ứng dụng chỉ tính thời gian sử dụng thực tế, tuyệt đối không chụp màn hình hay ghi phím gõ."
            ),
            category="STARTUP_NT1",
        )
        self.startup_notification_shown = True
        return True

    def notify(self, title: str, message: str, category: str = "INFO") -> Dict[str, Any]:
        """Ghi nhận và hiển thị thông báo minh bạch cho trẻ trên khay hệ thống."""
        item = {
            "ts": int(time.time()),
            "title": title,
            "message": message,
            "category": category,
        }
        self.notifications_history.append(item)
        # Giữ tối đa 200 thông báo gần nhất để không phình RAM khi agent chạy nhiều ngày
        if len(self.notifications_history) > 200:
            del self.notifications_history[: len(self.notifications_history) - 200]
        return item

    def get_notifications_since(self, since_ts: int = 0) -> List[Dict[str, Any]]:
        """Thông báo có ts > since_ts (cho GET /ipc/notifications)."""
        return [dict(n) for n in self.notifications_history if int(n.get("ts", 0)) > int(since_ts)]

    def notify_quota_warning(self, remaining_minutes: int, warning_type: str = "BUDGET_LOW") -> Dict[str, Any]:
        """Cảnh báo trước 10, 5 và 1 phút hoặc thông báo ân hạn 60 giây lưu bài (NT1 & F1)."""
        if warning_type == "CURFEW_APPROACHING":
            msg = f"Chỉ còn {remaining_minutes} phút nữa là đến khung giờ nghỉ ngơi. Con nhớ chuẩn bị lưu bài nhé!"
        elif remaining_minutes <= 1:
            msg = (
                "Chỉ còn 1 phút giải trí! Hệ thống sẽ dành thêm 60 giây ân hạn "
                "để con kịp lưu tài liệu hoặc bấm 'Xin thêm giờ' nếu đang làm dở bài."
            )
        else:
            msg = f"Thời gian giải trí hôm nay còn {remaining_minutes} phút. Con có thể bấm 'Xin thêm giờ' nếu cần nhé!"

        return self.notify(
            title=f"⏰ Thông báo thời gian (Còn {remaining_minutes} phút)",
            message=msg,
            category="QUOTA_WARNING_NT1",
        )

    def notify_explainable_block(self, target_subject: str, reason: str, rule_owner: str = "Phụ huynh") -> Dict[str, Any]:
        """
        Thông báo giải thích rõ lý do khi chặn ứng dụng hoặc trang web (NT4 BẮT BUỘC):
        'Khi chặn ứng dụng hoặc trang web, hiển thị lý do và ai đặt ra luật đó; không im lặng.'
        """
        return self.notify(
            title=f"🌱 Giải thích quy tắc hạn chế: {target_subject}",
            message=f"Lý do: {reason} | Người đặt quy tắc: {rule_owner}. Con có thể gửi ý kiến nếu bị chặn nhầm.",
            category="EXPLAINABLE_BLOCK_NT4",
        )

    def request_more_time(self, minutes: int = 15, reason: str = "Con xin thêm 15 phút để hoàn thành bài tập") -> Tuple[int, Any]:
        """Nút 'Xin thêm giờ' dành cho trẻ trên Tray UI (NT3)."""
        if not self.ipc_client:
            raise RuntimeError("Chưa kết nối kênh IPC cục bộ tới OGK-Agent Service.")
        return self.ipc_client.send_child_request("TIME_EXTENSION", str(minutes), reason)

    def report_misblocked_domain(self, domain: str, reason: str = "Trang web này phục vụ bài học ở trường của con") -> Tuple[int, Any]:
        """Nút 'Con nghĩ trang này bị chặn nhầm' dành cho trẻ trên Tray UI (NT3)."""
        if not self.ipc_client:
            raise RuntimeError("Chưa kết nối kênh IPC cục bộ tới OGK-Agent Service.")
        return self.ipc_client.send_child_request("UNBLOCK_DOMAIN", domain, reason)
