"""
Đo nghiệm thu F1 (mục A của ghi chú): đặt hạn mức giải trí 3 phút, dùng liên tục, máy phải bị khóa đúng hạn.

Chạy agent THẬT (vòng tick, bộ đếm, cảnh báo, ân hạn) theo THỜI GIAN THẬT, nhưng an toàn trên máy phát triển:
  - cửa sổ trước là một "ứng dụng giải trí" giả (không đọc cửa sổ thật; agent không chạy --enforce nên không tắt
    tiến trình nào);
  - hàm khóa máy được thay bằng hàm chỉ ghi lại thời điểm (máy KHÔNG bị khóa);
  - dữ liệu ở thư mục tạm, không đồng bộ máy chủ, không mở cổng DNS.

Ghi các mốc: bắt đầu dùng -> cảnh báo -> hết hạn mức (bắt đầu ân hạn 60 giây, báo trẻ) -> lệnh khóa.
Khóa máy thật (LockWorkStation) vẫn phải kiểm trên máy ảo với `--enforce`.

Chạy:  python tools/acceptance/f1_quota_timing.py [--minutes 3]
Kết quả ghi vào tools/acceptance/results/f1_quota_<ngày giờ>.md (mất khoảng hạn mức + 1 phút).
"""

import argparse
import os
import socket
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "agent"))
sys.path.insert(0, AGENT_DIR)


class _FakeTracker:
    """Cửa sổ trước luôn là một ứng dụng giải trí giả; không đụng cửa sổ thật của máy."""

    def __init__(self, window, classifier):
        self.window = window
        self.classifier = classifier

    def is_user_idle(self) -> bool:
        return False

    def get_foreground_window_info(self):
        return self.window


def main() -> int:
    parser = argparse.ArgumentParser(description="Đo F1: hạn mức N phút khóa đúng hạn")
    parser.add_argument("--minutes", type=int, default=3)
    args = parser.parse_args()

    import logging

    logging.basicConfig(level=logging.CRITICAL)
    from process_monitor.classifier import AppClassifier
    from process_monitor.models import AppCategory, WindowInfo
    from service import OGKAgentOrchestrator

    marks = []
    t0 = None

    def mark(label: str) -> None:
        elapsed = time.monotonic() - t0 if t0 is not None else 0.0
        marks.append((elapsed, label))
        print(f"   {elapsed:7.2f} s  {label}", flush=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ["OGK_AGENT_DATA_DIR"] = tmp
        # pid giả khác 0 (pid 0 bị coi là cửa sổ không hợp lệ). Agent không chạy --enforce nên không tắt tiến trình nào.
        window = WindowInfo(hwnd=1, pid=4242, process_name="robloxplayerbeta.exe", category=AppCategory.ENTERTAINMENT)
        locks = []
        agent = OGKAgentOrchestrator(
            db_path=os.path.join(tmp, "f1.db"),
            tracker=_FakeTracker(window, AppClassifier()),
            enable_websocket=False,
            lock_fn=lambda: (locks.append(time.monotonic()), mark("LỆNH KHÓA MÁY (hàm khóa được gọi)"), True)[-1],
        )
        mgr = agent.screen_time_manager
        mgr.policy.weekday_limit_minutes = args.minutes
        mgr.policy.weekend_limit_minutes = args.minutes
        mgr.policy.daily_entertainment_limit_minutes = args.minutes
        mgr.policy.curfew_enabled = False
        mgr.policy.weekly_schedule = None
        grace = mgr.policy.grace_period_seconds

        orig_warning, orig_action = mgr.on_warning, mgr.on_action

        def on_warning(minutes, kind):
            mark(f"cảnh báo {kind}: còn {minutes} phút")
            if orig_warning:
                orig_warning(minutes, kind)

        def on_action(action, subject, reason):
            label = {"ENFORCE": f"HẾT HẠN MỨC: báo trẻ, bắt đầu ân hạn {grace} giây", "LOCKED": "sự kiện LOCKED"}.get(action, action)
            mark(f"{label} ({reason})")
            if orig_action:
                orig_action(action, subject, reason)

        mgr.on_warning, mgr.on_action = on_warning, on_action

        print(f"Hạn mức {args.minutes} phút, ân hạn {grace} giây, chu kỳ tick {agent.tick_interval} giây")
        t0 = time.monotonic()
        mark("bắt đầu dùng ứng dụng giải trí liên tục")
        agent.start(start_dns_socket=False, start_background_heartbeat=False)
        deadline = args.minutes * 60 + grace + 30
        try:
            while not locks and time.monotonic() - t0 < deadline:
                time.sleep(0.2)
            time.sleep(agent.tick_interval * 2)  # để kịp ghi sự kiện LOCKED
        finally:
            agent.stop()

    expected_lock = args.minutes * 60 + grace
    lock_at = locks[0] - t0 if locks else None
    exhaust = next((s for s, label in marks if label.startswith("HẾT HẠN MỨC")), None)
    ok = lock_at is not None and abs(lock_at - expected_lock) <= agent.tick_interval * 2
    lines = [
        "# Kết quả đo nghiệm thu F1: hạn mức khóa đúng hạn",
        "",
        f"- Thời điểm: {time.strftime('%d/%m/%Y %H:%M:%S')}",
        f"- Máy: {socket.gethostname()}",
        f"- Hạn mức giải trí: {args.minutes} phút; ân hạn để lưu bài: {grace} giây; chu kỳ tick: {agent.tick_interval} giây",
        "- Cách đo: agent thật chạy theo thời gian thật; cửa sổ trước là ứng dụng giải trí giả; hàm khóa máy được thay bằng",
        "  hàm ghi thời điểm (không khóa máy thật). Bấm giờ từ lúc BẮT ĐẦU DÙNG.",
        "",
        "| Mốc (tính từ lúc bắt đầu dùng) | Thời điểm |",
        "|---|---|",
    ] + [f"| {label} | {s:.2f} s |" for s, label in marks] + [
        "",
        "| Tiêu chí | Kết quả | Đánh giá |",
        "|---|---|---|",
        f"| Hết hạn mức sau {args.minutes * 60} s | {exhaust:.2f} s |" + (" ĐẠT |" if exhaust is not None and abs(exhaust - args.minutes * 60) <= agent.tick_interval * 2 else " KHÔNG ĐẠT |")
        if exhaust is not None else "| Hết hạn mức | không thấy | KHÔNG ĐẠT |",
        f"| Khóa sau hạn mức + ân hạn = {expected_lock} s (sai số tối đa 2 chu kỳ tick) | "
        + (f"{lock_at:.2f} s | " if lock_at is not None else "không khóa | ")
        + ("ĐẠT |" if ok else "KHÔNG ĐẠT |"),
        "",
        "Đối chiếu số cũ \"1 phút 1,63 giây\": nếu bấm giờ từ lúc HẾT hạn mức thì khoảng cách hết hạn mức -> khóa ở lần đo",
        f"này là {(lock_at - exhaust):.2f} s." if lock_at is not None and exhaust is not None else "này: không đo được.",
    ]
    out_dir = os.path.join(HERE, "results")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"f1_quota_{time.strftime('%Y%m%d_%H%M%S')}.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[-8:]))
    print(f"\nĐã ghi: {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
