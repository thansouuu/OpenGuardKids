"""
Module: test_monitor.py
Mục đích: Bộ Unit Test tự động kiểm tra toàn diện logic của Process & Screen-Time Monitor.
Không cần can thiệp hệ thống thực tế hay chờ đủ 60 phút (dùng Mock / Simulated Tick).
"""

import sys
import io
import datetime
from unittest.mock import MagicMock

# Đảm bảo in tiếng Việt trên console Windows
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

from models import AppCategory, WindowInfo, ScreenTimePolicy
from classifier import AppClassifier
from tracker import WindowTracker
from manager import ScreenTimeManager


def test_app_classifier():
    print("🔹 [Test 1] Kiểm tra bộ phân loại ứng dụng (AppClassifier)...")
    classifier = AppClassifier()

    # 1. Ứng dụng học tập
    assert classifier.classify("code.exe") == AppCategory.STUDY
    assert classifier.classify("WINWORD.EXE") == AppCategory.STUDY
    assert classifier.classify("zoom.exe") == AppCategory.STUDY

    # 2. Ứng dụng giải trí
    assert classifier.classify("League of Legends.exe") == AppCategory.ENTERTAINMENT
    assert classifier.classify("valorant.exe") == AppCategory.ENTERTAINMENT
    assert classifier.classify("steam.exe") == AppCategory.ENTERTAINMENT

    # 3. Tiến trình hệ thống
    assert classifier.classify("explorer.exe") == AppCategory.SYSTEM
    assert classifier.classify("taskmgr.exe") == AppCategory.SYSTEM

    # 4. Trình duyệt dựa theo tiêu đề (Context-aware)
    assert classifier.classify("chrome.exe", "Google Classroom - Mạng máy tính") == AppCategory.STUDY
    assert classifier.classify("chrome.exe", "YouTube Gaming Livestream") == AppCategory.ENTERTAINMENT
    assert classifier.classify("chrome.exe", "Tin tức buổi sáng") == AppCategory.UNCLASSIFIED

    # 5. Quy tắc tùy biến của phụ huynh (Custom Rules)
    classifier.set_custom_rule("blender.exe", AppCategory.STUDY)
    assert classifier.classify("blender.exe") == AppCategory.STUDY

    print("   ✅ Test 1 PASSED: Phân loại chính xác 100% các nhóm ứng dụng!")


def test_curfew_logic():
    print("\n🔹 [Test 2] Kiểm tra logic Giờ giới nghiêm (Curfew Logic)...")
    policy = ScreenTimePolicy(
        curfew_enabled=True,
        curfew_start_hour=22,
        curfew_start_minute=0,
        curfew_end_hour=6,
        curfew_end_minute=0
    )
    manager = ScreenTimeManager(policy=policy)

    # 23:30 đêm -> Phải là giới nghiêm
    time_night = datetime.datetime(2026, 10, 18, 23, 30)
    assert manager.is_curfew_active(time_night) is True

    # 02:15 sáng -> Phải là giới nghiêm
    time_early = datetime.datetime(2026, 10, 18, 2, 15)
    assert manager.is_curfew_active(time_early) is True

    # 15:00 chiều -> Không phải giới nghiêm
    time_afternoon = datetime.datetime(2026, 10, 18, 15, 0)
    assert manager.is_curfew_active(time_afternoon) is False

    print("   ✅ Test 2 PASSED: Xử lý chính xác khung giờ giới nghiêm vắt qua đêm!")


def test_screen_time_countdown_and_warnings():
    print("\n🔹 [Test 3] Kiểm tra đếm ngược thời gian và cảnh báo minh bạch (NT1)...")
    warnings_received = []

    def handle_warning(rem_min, reason):
        warnings_received.append((rem_min, reason))

    policy = ScreenTimePolicy(
        daily_entertainment_limit_minutes=30,   # Giới hạn 30 phút
        warning_thresholds=[10, 5, 1],
        curfew_enabled=False
    )

    mock_tracker = MagicMock(spec=WindowTracker)
    mock_tracker.is_user_idle.return_value = False

    manager = ScreenTimeManager(policy=policy, tracker=mock_tracker, on_warning=handle_warning)

    # Giả lập con chơi game "valorant.exe" (ENTERTAINMENT)
    game_window = WindowInfo(
        hwnd=1001,
        pid=5555,
        process_name="valorant.exe",
        window_title="Valorant",
        category=AppCategory.ENTERTAINMENT
    )
    mock_tracker.get_foreground_window_info.return_value = game_window

    # Chơi 15 phút (còn lại 15 phút) -> Chưa chạm mốc cảnh báo nào
    manager.tick(elapsed_seconds=15 * 60)
    assert len(warnings_received) == 0
    assert manager.get_remaining_entertainment_seconds() == 15 * 60

    # Chơi thêm 6 phút (đã chơi 21 phút -> Còn 9 phút) -> Chạm ngưỡng 10 phút!
    manager.tick(elapsed_seconds=6 * 60)
    assert len(warnings_received) == 1
    assert warnings_received[-1] == (10, "BUDGET_LOW")

    # Chơi thêm 5 phút (đã chơi 26 phút -> Còn 4 phút) -> Chạm ngưỡng 5 phút!
    manager.tick(elapsed_seconds=5 * 60)
    assert len(warnings_received) == 2
    assert warnings_received[-1] == (5, "BUDGET_LOW")

    print(f"   📢 Đã nhận các cảnh báo NT1: {warnings_received}")
    print("   ✅ Test 3 PASSED: Cảnh báo đúng ngưỡng mà không bị spam!")


def test_child_agency_extension():
    print("\n🔹 [Test 4] Kiểm tra quyền lên tiếng xin thêm giờ của trẻ (NT3)...")
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=20, curfew_enabled=False)
    manager = ScreenTimeManager(policy=policy)

    # Giả lập đã dùng hết 20 phút
    manager.entertainment_seconds_used = 20 * 60
    assert manager.get_remaining_entertainment_seconds() == 0.0

    # Trẻ gửi yêu cầu xin thêm 15 phút
    req = manager.request_extension(minutes=15, reason="Con muốn hoàn thành trận đấu với bạn")
    assert req.status == "PENDING"
    assert req.requested_minutes == 15

    # Phụ huynh duyệt cấp thêm 15 phút
    manager.grant_extension(minutes=15)
    assert manager.get_remaining_entertainment_seconds() == 15 * 60.0

    print("   ✅ Test 4 PASSED: Trẻ xin thêm giờ và cập nhật ngân sách thành công!")


def run_all_tests():
    print("=" * 65)
    print("🧪 BẮT ĐẦU KIỂM THỬ TỰ ĐỘNG: PROCESS & SCREEN-TIME MONITOR")
    print("=" * 65)
    test_app_classifier()
    test_curfew_logic()
    test_screen_time_countdown_and_warnings()
    test_child_agency_extension()
    print("=" * 65)
    print("🎉 TẤT CẢ 4/4 BÀI TEST ĐỀU VƯỢT QUA XUẤT SẮC (ALL TESTS PASSED)!")
    print("=" * 65)


if __name__ == "__main__":
    run_all_tests()
