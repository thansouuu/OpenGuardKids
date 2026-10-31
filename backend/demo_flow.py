"""
Module: demo_flow.py
Mục đích: Kịch bản chạy thử Demo trực quan toàn bộ luồng hoạt động của OGK-Server
          (Phụ huynh <-> OGK-Server <-> Máy của Trẻ) kèm in kết quả từng bước ra màn hình.
Cách chạy:
    cd OpenGuardKids/backend
    python demo_flow.py
"""

import json
import os
import secrets
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEMO_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_ogk.db")
os.environ["OGK_DATABASE_URL"] = f"sqlite:///{DEMO_DB_PATH}"
# BE-09: khóa bí mật bắt buộc qua biến môi trường; dùng khóa ngẫu nhiên riêng cho lần chạy này (không ghi backend/.env)
for _secret_name in ("OGK_JWT_SECRET", "OGK_MASTER_AES_KEY", "OGK_DEFAULT_POLICY_HMAC_SECRET"):
    os.environ.setdefault(_secret_name, secrets.token_urlsafe(48))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from database import Base, engine
from main import app


def print_step(step_num: int, title: str) -> None:
    print(f"\n{'=' * 78}")
    print(f"👉 BƯỚC DEMO {step_num}: {title}")
    print(f"{'=' * 78}")


def run_demo() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestClient(app) as client:
        # Bước 1: Phụ huynh Đăng ký & Đăng nhập
        print_step(1, "PHỤ HUYNH ĐĂNG KÝ TÀI KHOẢN & ĐĂNG NHẬP (Argon2id + Cookie 12h)")
        reg_res = client.post(
            "/api/v1/auth/register",
            json={
                "email": "me.mai@example.com",
                "password": "MatKhauCuaMeMai@2026",
                "full_name": "Nguyễn Thị Mai (Mẹ Bé An)",
            },
        ).json()
        print("✔ Đã tạo tài khoản Phụ huynh & Hồ sơ mặc định:", json.dumps(reg_res, ensure_ascii=False, indent=2))
        child_id = reg_res["default_child_id"]
        child_view_token = reg_res["child_view_token"]

        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "me.mai@example.com", "password": "MatKhauCuaMeMai@2026"},
        ).json()
        headers_parent = {
            "Authorization": f"Bearer {login_res['access_token']}",
            "X-CSRF-Token": login_res["csrf_token"],
        }
        print("✔ Đăng nhập thành công! Nhận CSRF Token:", login_res["csrf_token"])

        # Bước 2: Sinh mã ghép đôi 8 ký tự & Máy của trẻ ghép đôi
        print_step(2, "GHÉP ĐÔI MÁY TÍNH CỦA TRẺ BẰNG MÃ 8 KÝ TỰ (Hạn 10 phút)")
        code_res = client.post(
            "/api/v1/enroll/generate-code",
            json={"child_id": child_id, "consent_confirmed": True},
            headers=headers_parent,
        ).json()
        print(f"✔ Mã ghép đôi 8 ký tự vừa sinh: [{code_res['code']}] (Hết hạn lúc: {code_res['expires_at']})")

        pair_res = client.post(
            "/api/v1/enroll/pair",
            json={
                "code": code_res["code"],
                "device_name": "PC-PHONG-HOC-BE-AN",
                "device_fingerprint": "SHA256-HW-PC-BE-AN-01",
            },
        ).json()
        device_id = pair_res["device_id"]
        # Mọi lời gọi của máy con phải kèm Access Token nhận được khi ghép đôi (BE-01)
        headers_device = {"Authorization": f"Bearer {pair_res['access_token']}"}
        print(
            f"✔ Máy con ghép đôi thành công! device_id={device_id}, "
            f"nhận khóa HMAC={pair_res['hmac_secret'][:16]}... và Policy v{pair_res['policy']['version']}"
        )

        # Bước 3: Kết nối WebSocket thời gian thực, Đổi chính sách & Bắn lệnh khẩn < 5s
        print_step(3, "PHỤ HUYNH ĐỔI CHÍNH SÁCH (KÝ HMAC-SHA256) & BẤM LỆNH KHẨN QUA WEBSOCKET")
        with client.websocket_connect(f"/ws/device/{device_id}", headers=headers_device) as ws:
            upd_policy = client.put(
                f"/api/v1/policy/{child_id}",
                json={
                    "weekday_limit_minutes": 90,
                    "weekend_limit_minutes": 150,
                    "custom_blacklist": ["adult-sim-01.example.com", "unsafe-content-01.test"],
                },
                headers=headers_parent,
            ).json()
            ws_policy_msg = ws.receive_json()
            print(
                f"✔ Đã nâng Policy lên version={upd_policy['version']}, "
                f"chữ ký HMAC={upd_policy['hmac_signature'][:24]}..."
            )
            print(f"⚡ Máy con nhận tức thì qua WebSocket: type={ws_policy_msg['type']}")

            client.post(
                f"/api/v1/commands/{child_id}/urgent",
                json={"type": "LOCK_NOW", "payload": {"reason": "Đã 22:00, đến giờ đi ngủ rồi con nhé!"}},
                headers=headers_parent,
            )
            ws_lock_msg = ws.receive_json()
            print("⚡ Máy con nhận lệnh khẩn (< 5 giây):", json.dumps(ws_lock_msg, ensure_ascii=False))

        # Bước 4: Agent gửi lô sự kiện 7 trường F3 (Tự động cắt URL về tên miền cấp 2 & chống trùng)
        print_step(4, "MÁY CON GỬI LÔ SỰ KIỆN 7 TRƯỜNG F3 (CẮT GỌT URL VỀ TÊN MIỀN CẤP 2 - NT2)")
        now_ts = int(time.time())
        batch_res = client.post(
            "/api/v1/events/batch",
            json=[
                {
                    "idempotency_key": "demo-ev-1",
                    "ts": now_ts - 300,
                    "device_id": device_id,
                    "child_id": child_id,
                    "type": "app_stop",
                    "subject": r"C:\Program Files\Microsoft VS Code\code.exe",
                    "duration_sec": 2400,
                    "policy_id": upd_policy["policy_id"],
                },
                {
                    "idempotency_key": "demo-ev-2",
                    "ts": now_ts - 200,
                    "device_id": device_id,
                    "child_id": child_id,
                    "type": "domain_query",
                    "subject": "https://portal.fit.hcmus.edu.vn/student/courses?id=mmt2026",
                    "duration_sec": 0,
                    "policy_id": upd_policy["policy_id"],
                },
                {
                    "idempotency_key": "demo-ev-3",
                    "ts": now_ts - 100,
                    "device_id": device_id,
                    "child_id": child_id,
                    "type": "blocked_domain",
                    "subject": "https://sub.adult-sim-01.example.com/blocked-page",
                    "duration_sec": 0,
                    "policy_id": upd_policy["policy_id"],
                },
            ],
            headers=headers_device,
        ).json()
        print("✔ Kết quả lưu sự kiện đã chuẩn hóa 7 trường F3:")
        print(json.dumps(batch_res, ensure_ascii=False, indent=2))

        # Bước 5: Trẻ xin thêm 15 phút (NT3), Phụ huynh duyệt & Trẻ tự xem Báo cáo + Nhật ký Audit (NT5)
        print_step(5, "TIẾNG NÓI CỦA TRẺ (NT3) & GÓC MINH BẠCH HAI CHIỀU (NT5)")
        req_created = client.post(
            "/api/v1/requests",
            json={
                "device_id": device_id,
                "child_id": child_id,
                "request_type": "TIME_EXTENSION",
                "subject": "15",
                "reason": "Mẹ ơi cho con xin thêm 15 phút để nộp bài tập nhóm môn Mạng Máy Tính ạ!",
            },
            headers=headers_device,
        ).json()
        print(f"🙋 Trẻ gửi yêu cầu #{req_created['id']}: \"{req_created['reason']}\"")

        review_res = client.post(
            f"/api/v1/requests/{req_created['id']}/review",
            json={
                "status": "APPROVED",
                "parent_response_note": "Mẹ duyệt thêm 15 phút, nộp bài xong con nhớ đi ngủ nhé!",
                "extra_minutes": 15,
            },
            headers=headers_parent,
        ).json()
        print("✅ Phụ huynh đã duyệt:", json.dumps(review_res["request"], ensure_ascii=False, indent=2))

        # Trẻ dùng child_view_token xem báo cáo và Audit Log của chính mình
        child_headers = {"X-Child-View-Token": child_view_token}
        summary = client.get(f"/api/v1/reports/{child_id}/summary?period=day", headers=child_headers).json()
        audit = client.get(f"/api/v1/audit/{child_id}", headers=child_headers).json()

        print("\n📊 BÁO CÁO 'HÔM NAY EM ĐÃ DÙNG GÌ' (Trẻ & Phụ huynh cùng xem - NT5):")
        print(f"  - Tổng thời gian dùng ứng dụng: {summary['total_duration_minutes']} phút")
        print(f"  - Top ứng dụng: {summary['top_10_apps']}")
        print(f"  - Top tên miền: {summary['top_10_domains']}")
        print(f"  - Số lần chặn : {summary['blocked_summary']}")
        print(f"\n📜 NHẬT KÝ THAY ĐỔI QUY TẮC CỦA BỐ MẸ (Audit Log - Tổng {audit['total']} bản ghi):")
        for item in audit["items"]:
            print(f"  - [{item['timestamp']}] {item['actor_name']} (IP {item['ip_address']}) -> {item['action']}")


if __name__ == "__main__":
    run_demo()
