"""
Bộ đo nghiệm thu DNS của OpenGuard Kids (phần F2 trong đề MoTa_Doan_QLyViecSuDungPCCuaTre.docx).

Đo:
  1. Chặn >= 95% trong bộ 50 tên miền mô phỏng (data/blocked_50.txt, gồm 4 tên miền con).
  2. 0 dương tính giả trên 20 tên miền giáo dục (data/education_20.txt, kèm mail/classroom/docs.google.com).
  3. Bảng phân loại >= 200 mục, đủ 6 nhóm.
  4. 5 điểm cuối DoH (data/doh_5.txt) bị chặn.
  5. SafeSearch: www.google.com bị ép về IP SafeSearch, mail.google.com thì không.
  6. HMAC: chính sách bị sửa tay bị từ chối; chống hạ cấp phiên bản.
  7. Độ trễ DNS (trung vị, p95) - chỉ ở chế độ proxy.

Hai chế độ:
  --mode engine  (mặc định) gọi thẳng bộ luật `PolicyRuleEngine` trong tiến trình, không cần mạng và không cần agent.
  --mode proxy   gửi truy vấn UDP tới DNS proxy ĐANG CHẠY (agent thật): --host 127.0.0.1 --port 10053.
                 Tên miền bị chặn khi proxy trả A = 127.0.0.1.

Chỉ dùng tên miền công khai và an toàn (miền example/test/invalid, miền trường học, Google). KHÔNG dùng nội dung người lớn thật.

Chạy:  python tools/acceptance/dns_acceptance.py --mode engine
       python tools/acceptance/dns_acceptance.py --mode proxy --port 10053
Kết quả ghi vào tools/acceptance/results/dns_<mode>_<ngày giờ>.md
"""

import argparse
import copy
import os
import socket
import statistics
import sys
import time
from typing import Callable, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
AGENT_DIR = os.path.join(ROOT, "agent")
sys.path.insert(0, AGENT_DIR)

from dns_proxy import rules  # noqa: E402

BLOCK_IP = "127.0.0.1"
SAFESEARCH_IP = "216.239.38.120"


def load_list(name: str) -> List[str]:
    with open(os.path.join(HERE, "data", name), "r", encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip() and not line.startswith("#")]


# ------------------------------------------------------------------------------
# Hai cách hỏi: bộ luật trong tiến trình hoặc proxy thật
# ------------------------------------------------------------------------------
def make_engine_resolver() -> Callable[[str], Tuple[str, float]]:
    engine = rules.PolicyRuleEngine()

    def resolve(name: str) -> Tuple[str, float]:
        t0 = time.perf_counter()
        action, ip, _reason = engine.evaluate_domain(name)
        dt = (time.perf_counter() - t0) * 1000
        return (ip if action in ("BLOCKED", "SAFESEARCH") and ip else "ALLOW"), dt

    return resolve


def make_proxy_resolver(host: str, port: int) -> Callable[[str], Tuple[str, float]]:
    from dnslib import DNSRecord

    def resolve(name: str) -> Tuple[str, float]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(5)
        try:
            t0 = time.perf_counter()
            sock.sendto(DNSRecord.question(name).pack(), (host, port))
            data, _ = sock.recvfrom(4096)
            dt = (time.perf_counter() - t0) * 1000
        except OSError:
            return "NO_RESPONSE", 5000.0
        finally:
            sock.close()
        reply = DNSRecord.parse(data)
        ips = [str(rr.rdata) for rr in reply.rr if rr.rtype == 1]
        return (ips[0] if ips else "ALLOW"), dt

    return resolve


# ------------------------------------------------------------------------------
# Các phép đo
# ------------------------------------------------------------------------------
def run(resolve: Callable[[str], Tuple[str, float]], mode: str):
    rows: List[Tuple[str, str, str]] = []  # (tiêu chí, kết quả, đạt?)
    detail: List[str] = []
    latencies: List[float] = []

    blocked = load_list("blocked_50.txt")
    hits = []
    for name in blocked:
        ip, dt = resolve(name)
        latencies.append(dt)
        hits.append(ip == BLOCK_IP)
        if ip != BLOCK_IP:
            detail.append(f"- KHÔNG bị chặn: `{name}` -> {ip}")
    rate = 100.0 * sum(hits) / len(blocked)
    rows.append(("F2: chặn >= 95% trong bộ 50 tên miền", f"{sum(hits)}/{len(blocked)} = {rate:.1f}%", "ĐẠT" if rate >= 95 else "KHÔNG ĐẠT"))

    edu = load_list("education_20.txt")
    false_pos = []
    for name in edu:
        ip, dt = resolve(name)
        latencies.append(dt)
        if ip == BLOCK_IP or ip == SAFESEARCH_IP:
            false_pos.append(name)
            detail.append(f"- DƯƠNG TÍNH GIẢ: `{name}` -> {ip}")
    rows.append(("F2: 0 dương tính giả trên 20 tên miền giáo dục", f"{len(false_pos)} dương tính giả / {len(edu)}", "ĐẠT" if not false_pos else "KHÔNG ĐẠT"))

    doh = load_list("doh_5.txt")
    doh_hits = sum(1 for name in doh if resolve(name)[0] == BLOCK_IP)
    rows.append(("F2: 5 điểm cuối DoH bị chặn", f"{doh_hits}/{len(doh)}", "ĐẠT" if doh_hits == len(doh) else "KHÔNG ĐẠT"))

    www_ip, _ = resolve("www.google.com")
    mail_ip, _ = resolve("mail.google.com")
    ss_ok = www_ip == SAFESEARCH_IP and mail_ip != SAFESEARCH_IP and mail_ip != BLOCK_IP
    rows.append(("F2: SafeSearch (www.google.com ép IP riêng, mail.google.com không bị ép)", f"www.google.com -> {www_ip}; mail.google.com -> {mail_ip}", "ĐẠT" if ss_ok else "KHÔNG ĐẠT"))

    # Các phép đo dưới đây luôn chạy trên bộ luật trong tiến trình (không phụ thuộc proxy)
    engine = rules.PolicyRuleEngine()
    classified = engine.get_all_classified_domains()
    groups = {k: len(v.get("domains", [])) for k, v in engine.categories.items()} if hasattr(engine, "categories") else {}
    six = ["education", "entertainment", "social", "games", "inappropriate", "gambling"]
    rows.append(("F2: bảng phân loại >= 200 mục", f"{len(classified)} mục", "ĐẠT" if len(classified) >= 200 else "KHÔNG ĐẠT"))
    present = [g for g in six if groups.get(g, 0) > 0]
    rows.append(("F2: đủ nhóm phân loại (giáo dục, giải trí, mạng xã hội, trò chơi, không phù hợp, cờ bạc)", f"{len(present)}/6 nhóm có mục; chi tiết: {groups}", "ĐẠT" if len(present) == 6 else "KHÔNG ĐẠT"))

    secret = "acceptance-test-secret"
    eng2 = rules.PolicyRuleEngine()
    policy = {
        "version": 5, "policy_id": "acc_v5", "safesearch_enabled": True,
        "active_categories": {"gambling": True}, "custom_blacklist": [], "custom_whitelist": [],
    }
    sig = eng2.compute_policy_hmac(policy, secret)
    ok_valid = eng2.verify_and_update_policy(copy.deepcopy(policy), sig, secret)
    tampered = copy.deepcopy(policy)
    tampered["custom_whitelist"] = ["*"]  # kẻ tấn công thêm "mở toàn bộ web" nhưng giữ chữ ký cũ
    ok_tampered = eng2.verify_and_update_policy(tampered, sig, secret)
    rows.append((
        "F4: chính sách đúng chữ ký được nhận; chính sách bị sửa tay (giữ chữ ký cũ) bị từ chối",
        f"đúng chữ ký -> nhận={ok_valid}; bị sửa -> nhận={ok_tampered}",
        "ĐẠT" if ok_valid and not ok_tampered else "KHÔNG ĐẠT",
    ))
    older = copy.deepcopy(policy)
    older["version"] = 4  # chữ ký HỢP LỆ nhưng phiên bản thấp hơn phiên bản đang dùng (5)
    older_sig = eng2.compute_policy_hmac(older, secret)
    ok_rb = eng2.verify_and_update_policy(older, older_sig, secret)
    rows.append((
        "F4: chống hạ cấp phiên bản (chữ ký hợp lệ nhưng version 4 < 5 đang dùng) bị từ chối",
        f"nhận phiên bản thấp hơn={ok_rb}",
        "ĐẠT" if not ok_rb else "KHÔNG ĐẠT",
    ))

    if mode == "proxy" and latencies:
        ordered = sorted(latencies)
        p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
        rows.append(("Hiệu năng: độ trễ DNS (ms)", f"trung vị {statistics.median(ordered):.1f}; p95 {p95:.1f}; n={len(ordered)}", "GHI NHẬN"))
    return rows, detail


def main() -> int:
    parser = argparse.ArgumentParser(description="Đo nghiệm thu DNS OpenGuard Kids")
    parser.add_argument("--mode", choices=("engine", "proxy"), default="engine")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=10053)
    args = parser.parse_args()

    resolve = make_engine_resolver() if args.mode == "engine" else make_proxy_resolver(args.host, args.port)
    rows, detail = run(resolve, args.mode)

    stamp = time.strftime("%Y%m%d_%H%M%S")
    lines = [
        f"# Kết quả đo nghiệm thu DNS ({args.mode})",
        "",
        f"- Thời điểm: {time.strftime('%d/%m/%Y %H:%M:%S')}",
        f"- Chế độ: `{args.mode}`" + (f" ({args.host}:{args.port})" if args.mode == "proxy" else " (bộ luật trong tiến trình, không qua mạng)"),
        f"- Máy: {socket.gethostname()}",
        "",
        "| Tiêu chí | Kết quả | Đánh giá |",
        "|---|---|---|",
    ]
    for crit, result, verdict in rows:
        lines.append(f"| {crit} | {result} | {verdict} |")
    if detail:
        lines += ["", "## Chi tiết các mục không đạt", ""] + detail
    out_dir = os.path.join(HERE, "results")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"dns_{args.mode}_{stamp}.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    print("\n".join(lines))
    print(f"\nĐã ghi: {out}")
    return 0 if all(v != "KHÔNG ĐẠT" for _, _, v in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
