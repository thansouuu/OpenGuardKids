"""
Xuất bảng phân loại nộp kèm báo cáo (F2: tối thiểu 200 mục) TỪ CHÍNH danh sách mà agent đang dùng, để bảng nộp không
lệch với mã. Chạy từ thư mục gốc dự án:  python tools/export_classification.py
Kết quả: baocao/Bảng phân loại OpenGuardKids.csv (UTF-8 có BOM để Excel đọc đúng tiếng Việt).

Ghi chú: "chưa phân loại" là nhóm thứ sáu và là nhóm MẶC ĐỊNH cho mọi mục không có trong bảng, nên không có dòng nào.
"""

import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "agent"))

from dns_proxy import rules  # noqa: E402
from process_monitor.classifier import AppClassifier  # noqa: E402

OUTPUT = os.path.join(ROOT, "baocao", "Bảng phân loại OpenGuardKids.csv")

DOMAIN_GROUPS = (
    ("Giáo dục", "", rules.EDUCATION_DOMAINS),
    ("Giải trí", "", rules.ENTERTAINMENT_DOMAINS),
    ("Mạng xã hội", "", rules.SOCIAL_DOMAINS),
    ("Trò chơi", "", rules.GAMES_DOMAINS),
    ("Không phù hợp lứa tuổi", "tên miền mô phỏng", rules.INAPPROPRIATE_SIM_DOMAINS),
    ("Không phù hợp lứa tuổi", "cờ bạc, tên miền mô phỏng", rules.GAMBLING_SIM_DOMAINS),
    ("Điểm cuối DoH (xử lý riêng)", "", rules.DOH_ENDPOINT_DOMAINS),
)


def build_rows():
    """Danh sách (nhóm, loại, mục, ghi chú), đã bỏ trùng. `*.x.com` trùng với `x.com` vì luật đã bao tên miền con."""
    rows, seen = [], set()

    def add(group, kind, entry, note=""):
        value = entry.strip().lower()
        if value.startswith("*."):
            value = value[2:]
        if value and (kind, value) not in seen:
            seen.add((kind, value))
            rows.append((group, kind, value, note))

    for group, note, domains in DOMAIN_GROUPS:
        for domain in domains:
            add(group, "tên miền", domain, note)

    classifier = AppClassifier()
    for name in classifier.default_study_apps:
        add("Giáo dục", "ứng dụng", name)
    for name in classifier.default_entertainment_apps:
        add("Giải trí", "ứng dụng", name, "gồm trò chơi, nền tảng trò chơi, trò chuyện, nghe nhạc")
    return rows


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rows = build_rows()
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("STT", "Nhóm", "Loại", "Tên miền / tiến trình", "Ghi chú"))
        for index, row in enumerate(rows, 1):
            writer.writerow((index,) + row)
    counts = {}
    for group, kind, _value, _note in rows:
        counts[(group, kind)] = counts.get((group, kind), 0) + 1
    for (group, kind), count in counts.items():
        print(f"  {group:30s} {kind:9s} {count}")
    print(f"Tổng {len(rows)} mục -> {OUTPUT}")


if __name__ == "__main__":
    main()
