"""
Module: run_live_monitor.py
Mục đích: Script chạy thử nghiệm trực tiếp trên màn hình Windows của lập trình viên.
Hiển thị thời gian thực (Real-time Console Dashboard):
- Ứng dụng con đang dùng (Process Name & SHA-256 Hash - Tuân thủ F2 & NT2: Không lưu tiêu đề cửa sổ).
- Phân loại (STUDY vs ENTERTAINMENT vs SYSTEM).
- Thời gian nhàn rỗi (User Idle Detection - chuẩn F1: 300s thực tế / 10s chế độ demo nhanh).
- Ngân sách giải trí còn lại, ân hạn 60s và cảnh báo minh bạch (NT1 & F1).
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
    print(f"\n🛑 [{action}]: Ứng dụng '{process_name}' bị can thiệp vì lý do: {reason}!")


def main():
    print("=" * 75)
    print("🚀 OPENGUARD KIDS - GIÁM SÁT TIẾN TRÌNH & SCREEN-TIME (LIVE CONSOLE)")
    print("   Tuân thủ: NT1 (Minh bạch) - NT2 (Không lưu Title) - F1 (Anti-Tamper) - F2 (SHA-256)")
    print("=" * 75)

    # Khởi tạo Policy giả lập: 30 phút ngày thường, 60 phút cuối tuần, cảnh báo 10, 5, 1 phút, ân hạn 60s
    policy = ScreenTimePolicy(
        daily_entertainment_limit_minutes=30,
        weekday_limit_minutes=30,
        weekend_limit_minutes=60,
        curfew_enabled=True,
        curfew_start_hour=22,
        curfew_start_minute=0,
        curfew_end_hour=6,
        curfew_end_minute=0,
        warning_thresholds=[10, 5, 1],
        grace_period_seconds=60,
    )

    classifier = AppClassifier()
    # Chuẩn F1 là 300s (5 phút); ở chế độ demo trực quan có thể truyền --demo-idle để test nhanh 10s
    idle_sec = 10.0 if "--demo-idle" in sys.argv else 300.0
    tracker = WindowTracker(classifier=classifier, idle_threshold_seconds=idle_sec)

    manager = ScreenTimeManager(
        policy=policy,
        tracker=tracker,
        on_warning=on_warning_notification,
        on_action=on_enforce_action,
        # Script demo chạy thật trong phiên người dùng: cho phép thu nhỏ/khóa/kết thúc tiến trình như trước.
        enable_real_actions="--no-lock" not in sys.argv,
    )

    print("👉 Hãy thử chuyển qua lại giữa các cửa sổ (VS Code, Chrome, Game, Notepad)...")
    print(f"👉 Ngưỡng Idle hiện tại: {idle_sec:.0f} giây (mặc định chuẩn F1 là 300s = 5 phút).")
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

            now_str = manager.get_trusted_now().strftime("%H:%M:%S")
            rem_sec = manager.get_remaining_entertainment_seconds()
            rem_min = int(rem_sec // 60)
            rem_rem_sec = int(rem_sec % 60)

            if is_idle:
                print(f"[{now_str}] 💤 [NGƯỜI DÙNG VẮNG MẶT / IDLE ({idle_seconds:.1f}s)]: Tạm dừng đếm giờ!")
            elif window:
                icon = "📚" if window.category == AppCategory.STUDY else ("🎮" if window.category == AppCategory.ENTERTAINMENT else "⚙️")
                sha_short = (window.sha256_hash[:12] + "...") if window.sha256_hash else "N/A"
                print(
                    f"[{now_str}] {icon} [{window.category.value:13}] "
                    f"App: {window.process_name:20} | SHA256: {sha_short:15} | "
                    f"Giải trí còn: {rem_min:02d}m{rem_rem_sec:02d}s"
                )
            else:
                print(f"[{now_str}] 🖥️ Màn hình khóa hoặc không có cửa sổ người dùng kích hoạt.")

    except KeyboardInterrupt:
        print("\n\n" + "=" * 75)
        print("📊 TỔNG KẾT PHIÊN LÀM VIỆC (LOCAL METRICS - CHUẨN NT2 & F3):")
        print(f"   - Thời gian học tập hôm nay : {manager.study_seconds_used:.1f} giây")
        print(f"   - Thời gian giải trí hôm nay: {manager.entertainment_seconds_used:.1f} giây")
        print("   - Thống kê chi tiết từng ứng dụng (NT2 metadata - không lưu tiêu đề cửa sổ):")
        for app, sec in manager.app_usage_seconds.items():
            print(f"     + {app:25}: {sec:.1f} giây")
        print("=" * 75)
        print("✅ Đã dừng bộ giám sát an toàn.")


if __name__ == "__main__":
    main()
