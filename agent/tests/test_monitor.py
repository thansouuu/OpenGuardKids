"""
Module: test_monitor.py
Mục đích: Bộ Unit Test tự động kiểm tra toàn diện logic của Process & Screen-Time Monitor
          theo đúng các tiêu chí nghiệm thu của đặc tả đồ án (F1, F2, F3, NT1, NT2, NT3, NT4).
"""

import os
import sys
import io
import os as _os
_AGENT_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, _AGENT_DIR)
sys.path.insert(0, _os.path.join(_AGENT_DIR, "process_monitor"))
import time
import tempfile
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


def test_app_classifier_and_sha256():
    print("🔹 [Test 1] Kiểm tra bộ phân loại ứng dụng & Nhận diện mã băm SHA-256 (F2)...")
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

    # 4. Tiêu chí nghiệm thu bắt buộc mục F2:
    # "Đổi tên notepad.exe thành game.exe vẫn bị nhận diện đúng" (và ngược lại) nhờ SHA-256
    with tempfile.TemporaryDirectory() as tmpdir:
        fake_renamed_exe = os.path.join(tmpdir, "game.exe")
        with open(fake_renamed_exe, "wb") as f:
            f.write(b"MZ_SIMULATED_NOTEPAD_BINARY_CONTENT_2026")

        # Đăng ký mã băm SHA-256 chuẩn của notepad.exe
        digest = classifier.register_executable_file(
            fake_renamed_exe,
            canonical_name="notepad.exe",
            category=AppCategory.STUDY,
            is_blocked=False,
        )
        assert len(digest) == 64

        # Dù tên tiến trình đang chạy là "game.exe" hay "valorant.exe",
        # đối chiếu SHA-256 trên tệp thực thi vẫn nhận diện đúng là "notepad.exe" (STUDY)!
        assert classifier.resolve_canonical_name("game.exe", exe_path=fake_renamed_exe) == "notepad.exe"
        assert classifier.classify("game.exe", exe_path=fake_renamed_exe) == AppCategory.STUDY

        # Ngược lại: Nếu game bị chặn (valorant.exe) đổi tên thành "notepad.exe", vẫn bị phát hiện chặn!
        disguised_game_exe = os.path.join(tmpdir, "notepad.exe")
        with open(disguised_game_exe, "wb") as f:
            f.write(b"MZ_SIMULATED_VALORANT_GAME_BINARY_2026")
        classifier.register_executable_file(
            disguised_game_exe,
            canonical_name="valorant.exe",
            category=AppCategory.ENTERTAINMENT,
            is_blocked=True,
        )
        is_blocked, canonical, reason = classifier.is_app_blocked("notepad.exe", exe_path=disguised_game_exe)
        assert is_blocked is True
        assert canonical == "valorant.exe"
        assert "SHA-256" in reason

    print("   ✅ Test 1 PASSED: Phân loại chính xác & chống đổi tên .exe bằng SHA-256 (F2)!")


def test_curfew_and_weekly_schedule_7x48():
    print("\n🔹 [Test 2] Kiểm tra Giờ giới nghiêm & Ma trận lịch tuần 7x48 độ phân giải 30 phút (F1)...")
    # Tạo ma trận 7x48 mặc định cho phép (True), riêng Thứ Hai (index 0) khung 14:00-14:30 (slot 28) bị khóa (False)
    schedule_7x48 = [[True for _ in range(48)] for _ in range(7)]
    schedule_7x48[0][28] = False  # Thứ Hai 14:00 - 14:30 khóa

    policy = ScreenTimePolicy(
        weekday_limit_minutes=60,
        weekend_limit_minutes=120,
        curfew_enabled=True,
        curfew_start_hour=22,
        curfew_start_minute=0,
        curfew_end_hour=6,
        curfew_end_minute=0,
        weekly_schedule=schedule_7x48,
    )
    manager = ScreenTimeManager(policy=policy)

    # 23:30 đêm -> Phải là giới nghiêm
    time_night = datetime.datetime(2026, 10, 19, 23, 30)  # Thứ Hai
    assert manager.is_curfew_active(time_night) is True

    # 02:15 sáng -> Phải là giới nghiêm
    time_early = datetime.datetime(2026, 10, 19, 2, 15)
    assert manager.is_curfew_active(time_early) is True

    # 14:15 chiều Thứ Hai (rơi vào slot 28 của ma trận 7x48) -> Phải bị khóa!
    time_monday_slot28 = datetime.datetime(2026, 10, 19, 14, 15)
    assert manager.is_curfew_active(time_monday_slot28) is True

    # 15:00 chiều Thứ Hai (slot 30 = True) -> Được phép sử dụng!
    time_afternoon = datetime.datetime(2026, 10, 19, 15, 0)
    assert manager.is_curfew_active(time_afternoon) is False

    # Kiểm tra hạn mức riêng ngày thường (60p) và cuối tuần (120p) (F1)
    assert manager.get_daily_limit_minutes(datetime.datetime(2026, 10, 19, 12, 0)) == 60   # Thứ Hai
    assert manager.get_daily_limit_minutes(datetime.datetime(2026, 10, 18, 12, 0)) == 120  # Chủ Nhật

    print("   ✅ Test 2 PASSED: Xử lý chính xác giới nghiêm qua đêm, lịch tuần 7x48 và quota ngày thường/cuối tuần!")


def test_screen_time_countdown_warnings_and_grace_period():
    print("\n🔹 [Test 3] Kiểm tra đếm ngược, cảnh báo 10-5-1 phút và ân hạn 60 giây lưu bài (NT1 & F1)...")
    warnings_received = []
    actions_received = []

    def handle_warning(rem_min, reason):
        warnings_received.append((rem_min, reason))

    def handle_action(act, app, reason):
        actions_received.append((act, app, reason))

    policy = ScreenTimePolicy(
        daily_entertainment_limit_minutes=30,
        warning_thresholds=[10, 5, 1],
        grace_period_seconds=60,
        curfew_enabled=False
    )

    mock_tracker = MagicMock(spec=WindowTracker)
    mock_tracker.is_user_idle.return_value = False
    mock_tracker.classifier = AppClassifier()

    manager = ScreenTimeManager(
        policy=policy,
        tracker=mock_tracker,
        on_warning=handle_warning,
        on_action=handle_action,
    )

    game_window = WindowInfo(
        hwnd=1001,
        pid=5555,
        process_name="valorant.exe",
        window_title="",  # NT2: Không lưu tiêu đề cửa sổ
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

    # Chơi thêm 4 phút (đã chơi 30 phút -> Hết giờ!) -> Chạm ngưỡng 1 phút & kích hoạt ân hạn 60 giây!
    manager.tick(elapsed_seconds=4 * 60)
    assert (1, "BUDGET_LOW") in warnings_received
    assert manager._grace_period_active is True
    assert manager.grace_period_remaining_seconds == 60.0

    # Trôi hết 60 giây ân hạn -> phát sinh sự kiện LOCKED chuẩn F3
    manager.tick(elapsed_seconds=60)
    assert manager.grace_period_remaining_seconds == 0.0
    assert any(evt.type == "locked" for evt in manager.telemetry_events)

    print(f"   📢 Đã nhận các cảnh báo NT1: {warnings_received}")
    print("   ✅ Test 3 PASSED: Cảnh báo đúng ngưỡng 10-5-1 phút và ân hạn 60s hoạt động chuẩn xác!")


def test_anti_clock_tampering():
    print("\n🔹 [Test 4] Kiểm tra chống chỉnh lùi đồng hồ hệ thống 3 giờ (Anti-Clock Tampering - F1)...")
    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=60, curfew_enabled=False)
    manager = ScreenTimeManager(policy=policy)

    # Giả lập đã dùng 40 phút (còn 20 phút)
    manager.entertainment_seconds_used = 40 * 60
    rem_before = manager.get_remaining_entertainment_seconds()
    assert rem_before == 20 * 60

    # Giả lập trẻ lùi đồng hồ hệ thống 3 giờ (-10800 giây) trong khi đồng hồ phần cứng chỉ trôi 5 giây
    fake_wall_time = manager._anchor_wall_time - (3 * 3600)
    mono_now = manager._anchor_mono_time + 5.0

    tampered = manager.check_clock_tampering(
        current_wall_time=fake_wall_time,
        current_mono_time=mono_now,
        tolerance_seconds=60.0
    )
    assert tampered is True
    assert manager.clock_tampering_detected is True
    assert len(manager.clock_tampering_events) == 1
    # Quota tuyệt đối không được tăng khi lùi đồng hồ 3 giờ!
    assert manager.get_remaining_entertainment_seconds() == rem_before
    assert any(evt.subject == "clock_tamper_detected" for evt in manager.telemetry_events)

    print("   ✅ Test 4 PASSED: Lùi đồng hồ 3 giờ bị phát hiện ngay, quota không tăng, sự kiện được ghi nhận!")


def test_child_agency_extension_and_nt2_f3():
    print("\n🔹 [Test 5] Kiểm tra xin thêm giờ (NT3) & Tuân thủ lược đồ sự kiện F3/NT2...")
    tracker = WindowTracker()
    # Mặc định ngưỡng Idle phải là 300 giây (5 phút) theo chuẩn F1 và không lưu window_title theo NT2
    assert tracker.idle_threshold_seconds == 300.0
    assert tracker.store_window_title is False

    policy = ScreenTimePolicy(daily_entertainment_limit_minutes=20, curfew_enabled=False)
    manager = ScreenTimeManager(policy=policy, tracker=tracker)

    # Giả lập đã dùng hết 20 phút
    manager.entertainment_seconds_used = 20 * 60
    assert manager.get_remaining_entertainment_seconds() == 0.0

    # Trẻ gửi yêu cầu xin thêm 15 phút
    req = manager.request_extension(minutes=15, reason="Con muốn hoàn thành bài tập nhóm")
    assert req.status == "PENDING"
    assert req.requested_minutes == 15

    # Phụ huynh duyệt cấp thêm 15 phút
    manager.grant_extension(minutes=15)
    assert manager.get_remaining_entertainment_seconds() == 15 * 60.0

    # Kiểm tra mọi bản ghi TelemetryEvent đều tuân thủ tuyệt đối 7 trường của mục F3
    for evt in manager.telemetry_events:
        d = evt.to_dict()
        assert set(d.keys()) == {"ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}

    print("   ✅ Test 5 PASSED: Trẻ xin thêm giờ, ngưỡng Idle 5 phút (F1) và lược đồ sự kiện F3 chuẩn 100%!")


def run_all_tests():
    print("=" * 65)
    print("🧪 BẮT ĐẦU KIỂM THỬ TỰ ĐỘNG: PROCESS & SCREEN-TIME MONITOR")
    print("=" * 65)
    test_app_classifier_and_sha256()
    test_curfew_and_weekly_schedule_7x48()
    test_screen_time_countdown_warnings_and_grace_period()
    test_anti_clock_tampering()
    test_child_agency_extension_and_nt2_f3()
    print("=" * 65)
    print("🎉 TẤT CẢ 5/5 BÀI TEST ĐỀU VƯỢT QUA XUẤT SẮC (ALL TESTS PASSED)!")
    print("=" * 65)


if __name__ == "__main__":
    run_all_tests()
