"""
Module: run_live_monitor.py
Mục đích: Script chạy thử nghiệm trực tiếp trên màn hình Windows của lập trình viên.
Hiển thị thời gian thực (Real-time Console Dashboard):
- Ứng dụng con đang dùng (Active Window & Process Name).
- Phân loại (STUDY vs ENTERTAINMENT vs SYSTEM).
- Thời gian nhàn rỗi (User Idle Detection - nếu rời máy thì không đếm).
- Ngân sách giải trí còn lại và cảnh báo minh bạch (NT1).
"""

import sys
import io
import time
import datetime

# Cấu hình UTF-8 cho Console Windows
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from .models import AppCategory, ScreenTimePolicy
    from .classifier import AppClassifier
    from .tracker import WindowTracker
    from .manager import ScreenTimeManager
except ImportError:
    from models import AppCategory, ScreenTimePolicy
    from classifier import AppClassifier
    from tracker import WindowTracker
    from manager import ScreenTimeManager


def on_warning_notification(remaining_minutes: int, reason: str):
    """Callback nhận cảnh báo minh bạch (NT1)."""
    print("\n" + "🔔" * 25)
    if reason == "BUDGET_LOW":
        print(f"⚠️ [CẢNH BÁO MINH BẠCH - NT1]: Chỉ còn {remaining_minutes} phút giải trí trong ngày!")
    elif reason == "CURFEW_APPROACHING":
        print(f"⚠️ [CẢNH BÁO MINH BẠCH - NT1]: Sắp đến giờ giới nghiêm (còn {remaining_minutes} phút)!")
    print("🔔" * 25 + "\n")


def on_enforce_action(action: str, process_name: str, reason: str):
    """Callback khi hệ thống thực thi hạn chế ứng dụng."""
    print(f"\n🛑 [THỰC THI HẠN CHẾ]: Ứng dụng '{process_name}' bị hạn chế vì lý do: {reason}!")


def main():
    print("=" * 70)
    print("🚀 OPENGUARD KIDS - GIÁM SÁT TIẾN TRÌNH & SCREEN-TIME (LIVE CONSOLE)")
    print("   Tuân thủ nguyên tắc: NT1 (Minh bạch) - NT2 (Tối thiểu hóa dữ liệu) - NT3 (Quyền lên tiếng)")
    print("=" * 70)

    # Khởi tạo Policy giả lập: 30 phút giải trí/ngày, cảnh báo ở các mốc 10, 5, 1 phút
    policy = ScreenTimePolicy(
        daily_entertainment_limit_minutes=30,
        curfew_enabled=True,
        curfew_start_hour=22,
        curfew_start_minute=0,
        curfew_end_hour=6,
        curfew_end_minute=0,
        warning_thresholds=[10, 5, 1]
    )

    classifier = AppClassifier()
    # Để demo Idle nhanh, đặt ngưỡng 10 giây không chạm chuột/phím sẽ coi là Idle
    tracker = WindowTracker(classifier=classifier, idle_threshold_seconds=10.0)

    manager = ScreenTimeManager(
        policy=policy,
        tracker=tracker,
        on_warning=on_warning_notification,
        on_action=on_enforce_action
    )

    print("👉 Hãy thử chuyển qua lại giữa các cửa sổ (VS Code, Chrome, Game, Notepad)...")
    print("👉 Hãy thử buông chuột trong 10 giây để xem chế độ Idle tự động kích hoạt.")
    print("🛑 Nhấn Ctrl + C để dừng script.\n")

    last_tick_time = time.time()

    try:
        while True:
            time.sleep(2.0)
            now = time.time()
            elapsed = now - last_tick_time
            last_tick_time = now

            # Kiểm tra trạng thái Idle
            idle_seconds = tracker.get_idle_duration_seconds()
            is_idle = tracker.is_user_idle()

            # Gọi tick để cập nhật
            window = manager.tick(elapsed_seconds=elapsed)

            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            rem_sec = manager.get_remaining_entertainment_seconds()
            rem_min = int(rem_sec // 60)
            rem_rem_sec = int(rem_sec % 60)

            if is_idle:
                print(f"[{now_str}] 💤 [NGƯỜI DÙNG VẮNG MẶT / IDLE ({idle_seconds:.1f}s)]: Tạm dừng đếm giờ!")
            elif window:
                icon = "📚" if window.category == AppCategory.STUDY else ("🎮" if window.category == AppCategory.ENTERTAINMENT else "⚙️")
                print(
                    f"[{now_str}] {icon} [{window.category.value:13}] "
                    f"App: {window.process_name:20} | Title: {window.window_title[:30]:30} | "
                    f"Giải trí còn: {rem_min:02d}m{rem_rem_sec:02d}s"
                )
            else:
                print(f"[{now_str}] 🖥️ Không có cửa sổ ứng dụng người dùng nào đang kích hoạt.")

    except KeyboardInterrupt:
        print("\n\n" + "=" * 70)
        print("📊 TỔNG KẾT PHIÊN LÀM VIỆC (LOCAL METRICS):")
        print(f"   - Thời gian học tập hôm nay : {manager.study_seconds_used:.1f} giây")
        print(f"   - Thời gian giải trí hôm nay: {manager.entertainment_seconds_used:.1f} giây")
        print("   - Thống kê chi tiết từng ứng dụng (NT2 metadata):")
        for app, sec in manager.app_usage_seconds.items():
            print(f"     + {app:25}: {sec:.1f} giây")
        print("=" * 70)
        print("✅ Đã dừng bộ giám sát an toàn.")


if __name__ == "__main__":
    main()
