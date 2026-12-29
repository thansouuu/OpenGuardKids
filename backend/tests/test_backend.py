"""
Module: test_backend.py
Mục đích: Kịch bản kiểm thử tự động toàn bộ các hàm và REST API / WebSocket
          theo tiêu chí nghiệm thu F1-F5, NT1-NT6.
          Tuyệt đối chỉ sử dụng các tên miền mô phỏng trung tính chuẩn RFC 2606
          (adult-sim-01.example.com, unsafe-content-01.test) theo quy định F2.
"""

import os
import secrets
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Sử dụng file SQLite riêng cho môi trường kiểm thử
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_DB_PATH = os.path.join(BACKEND_DIR, "test_ogk_server.db")
os.environ["OGK_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
# BE-09: khóa bí mật bắt buộc qua biến môi trường; dùng khóa ngẫu nhiên riêng cho lần chạy này (không ghi backend/.env)
for _secret_name in ("OGK_JWT_SECRET", "OGK_MASTER_AES_KEY", "OGK_DEFAULT_POLICY_HMAC_SECRET"):
    os.environ.setdefault(_secret_name, secrets.token_urlsafe(48))

sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, os.path.join(BACKEND_DIR, "scripts"))

from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine, init_db
from main import app
from app.workers import purge_expired_events_90d
from app.models import Event
from app.core.rate_limit import limiter as rate_limiter
from app.schemas import sanitize_f3_subject, validate_matrix_7x48
from app.core.security import (
    compute_policy_hmac,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    verify_password,
)


def reset_test_db() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # Mỗi test bắt đầu với bộ đếm giới hạn tần suất sạch (BE-08), vì mọi request kiểm thử dùng chung 1 IP
    rate_limiter.reset()


def test_step1_database_and_schemas():
    """
    KIỂM THỬ BƯỚC 1:
    - Chế độ SQLite WAL & Foreign Keys.
    - Hàm sanitize_f3_subject() cắt gọt URL về tên miền cấp 2 (NT2) hoặc .exe.
    - Hàm validate_matrix_7x48() kiểm tra ma trận lịch tuần 7 ngày x 48 khung 30 phút (F1).
    """
    reset_test_db()
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()
        assert data["sqlite_journal_mode"] == "wal"
        assert data["sqlite_foreign_keys"] == 1

    # Kiểm tra rút gọn tên miền cấp 2 (NT2 & F3)
    assert sanitize_f3_subject("https://portal.fit.hcmus.edu.vn/login?id=123", "domain_query") == "hcmus.edu.vn"
    assert sanitize_f3_subject("http://www.sub.facebook.com/watch?v=999", "blocked_domain") == "facebook.com"
    assert sanitize_f3_subject("https://adult-sim-01.example.com/path/page.html", "blocked_domain") == "example.com"
    assert sanitize_f3_subject(r"C:\Program Files\Riot Games\VALORANT\valorant.exe", "app_start") == "valorant.exe"

    # Kiểm tra ma trận lịch tuần 7x48 (F1)
    valid_matrix = [[True] * 48 for _ in range(7)]
    assert len(validate_matrix_7x48(valid_matrix)) == 7

    try:
        validate_matrix_7x48([[True] * 24 for _ in range(7)])
        assert False, "Phải báo lỗi khi số khung giờ khác 48"
    except ValueError:
        pass


def test_step2_security_and_cryptography():
    """
    KIỂM THỬ BƯỚC 2:
    - Băm mật khẩu Argon2id (hash_password / verify_password).
    - Mã hóa đối xứng xác thực AES-GCM (encrypt_secret / decrypt_secret).
    - Ký chữ ký toàn vẹn HMAC-SHA256 (compute_policy_hmac).
    """
    pw_hash = hash_password("MatKhauPhuHuynh@2026")
    assert pw_hash.startswith("$argon2id$")
    assert verify_password("MatKhauPhuHuynh@2026", pw_hash) is True
    assert verify_password("SaiMatKhau12345", pw_hash) is False

    secret_plain = "hmac_shared_secret_device_01"
    cipher_b64 = encrypt_secret(secret_plain)
    assert cipher_b64 != secret_plain
    assert decrypt_secret(cipher_b64) == secret_plain

    sample_policy = {"policy_id": "pol_child1_v1", "version": 1, "safesearch_enabled": True}
    sig1 = compute_policy_hmac(sample_policy, secret_plain)
    sig2 = compute_policy_hmac(sample_policy, secret_plain)
    assert len(sig1) == 64
    assert sig1 == sig2


def test_step3_auth_lockout_idor_and_device_enrollment():
    """
    KIỂM THỬ BƯỚC 3:
    - Đăng ký Phụ huynh (mật khẩu >= 10 ký tự), chặn mật khẩu ngắn.
    - Đăng nhập sai 5 lần liên tiếp bị khóa tạm 15 phút (HTTP 429 - F5).
    - Chống lỗ hổng IDOR: Phụ huynh B không được xem/sửa hồ sơ con của Phụ huynh A (HTTP 403 - F5).
    - Ghép đôi thiết bị bằng mã 8 ký tự (hạn 10 phút) & làm mới Access Token mỗi 15 phút.
    """
    reset_test_db()
    with TestClient(app) as client:
        # 1. Từ chối mật khẩu < 10 ký tự
        short_pw_res = client.post(
            "/api/v1/auth/register",
            json={"email": "short@example.com", "password": "123456789", "full_name": "Short PW"},
        )
        assert short_pw_res.status_code == 422

        # 2. Đăng ký Phụ huynh A & Phụ huynh B
        reg_a = client.post(
            "/api/v1/auth/register",
            json={"email": "me.mai@example.com", "password": "MatKhauAnToan@2026", "full_name": "Mẹ Mai"},
        )
        assert reg_a.status_code == 201
        child_a_id = reg_a.json()["default_child_id"]

        reg_b = client.post(
            "/api/v1/auth/register",
            json={"email": "bo.nam@example.com", "password": "MatKhauAnToan@2026", "full_name": "Bố Nam"},
        )
        assert reg_b.status_code == 201

        # 3. Kiểm tra khóa 15 phút sau 5 lần nhập sai mật khẩu (F5)
        for attempt in range(4):
            wrong_res = client.post(
                "/api/v1/auth/login",
                json={"email": "bo.nam@example.com", "password": f"SaiMatKhauLan{attempt}"},
            )
            assert wrong_res.status_code == 401

        fifth_wrong = client.post(
            "/api/v1/auth/login",
            json={"email": "bo.nam@example.com", "password": "SaiMatKhauLan5"},
        )
        assert fifth_wrong.status_code == 429

        # Ngay cả khi nhập đúng mật khẩu trong lúc đang bị khóa 15 phút cũng phải trả về 429
        locked_res = client.post(
            "/api/v1/auth/login",
            json={"email": "bo.nam@example.com", "password": "MatKhauAnToan@2026"},
        )
        assert locked_res.status_code == 429

        # 4. Đăng nhập Phụ huynh A thành công
        login_a = client.post(
            "/api/v1/auth/login",
            json={"email": "me.mai@example.com", "password": "MatKhauAnToan@2026"},
        )
        assert login_a.status_code == 200
        token_a = login_a.json()["access_token"]
        csrf_a = login_a.json()["csrf_token"]
        headers_a = {"Authorization": f"Bearer {token_a}", "X-CSRF-Token": csrf_a}

        # 5. Kiểm tra chống IDOR: Đăng ký Phụ huynh C và thử truy cập con của Phụ huynh A
        client.post(
            "/api/v1/auth/register",
            json={"email": "phu.huynh.c@example.com", "password": "MatKhauAnToan@2026", "full_name": "Phụ huynh C"},
        )
        login_c = client.post(
            "/api/v1/auth/login",
            json={"email": "phu.huynh.c@example.com", "password": "MatKhauAnToan@2026"},
        )
        token_c = login_c.json()["access_token"]
        headers_c = {"Authorization": f"Bearer {token_c}"}

        idor_res = client.get(f"/api/v1/policy/{child_a_id}", headers=headers_c)
        assert idor_res.status_code == 403

        # 6. Phụ huynh A tạo mã ghép đôi 8 ký tự (hạn 10 phút)
        code_res = client.post(
            "/api/v1/enroll/generate-code",
            json={"child_id": child_a_id, "consent_confirmed": True},
            headers=headers_a,
        )
        assert code_res.status_code == 201
        enroll_code = code_res.json()["code"]
        assert len(enroll_code) == 8

        # 7. Agent ghép đôi bằng mã 8 ký tự
        pair_res = client.post(
            "/api/v1/enroll/pair",
            json={
                "code": enroll_code,
                "device_name": "PC-PHONG-HOC-BE-AN",
                "device_fingerprint": "hw-sha256-987654321",
            },
        )
        assert pair_res.status_code == 200
        pair_data = pair_res.json()
        assert pair_data["child_id"] == child_a_id
        assert "hmac_secret" in pair_data
        assert "refresh_token" in pair_data
        assert pair_data["policy"]["version"] == 1

        # 8. Làm mới Access Token của thiết bị bằng Refresh Token (15p)
        refresh_res = client.post(
            "/api/v1/enroll/refresh",
            json={
                "device_id": pair_data["device_id"],
                "refresh_token": pair_data["refresh_token"],
            },
        )
        assert refresh_res.status_code == 200
        assert refresh_res.json()["expires_in"] == 900


def test_step4_and_step5_full_workflow_policy_telemetry_websocket_reports():
    """
    KIỂM THỬ BƯỚC 4 & BƯỚC 5:
    - Lấy/Cập nhật Policy, tăng version += 1, ký HMAC-SHA256 khớp với Agent, ghi Audit Log.
    - Kết nối WebSocket `/ws/device/{device_id}` nhận lệnh khẩn (< 5 giây).
    - Gửi nhịp tim Heartbeat 60s & Lô sự kiện 7 trường F3 (chống trùng bằng idempotency_key).
    - Trẻ gửi yêu cầu xin thêm giờ / mở web bị chặn nhầm (NT3) & Phụ huynh duyệt.
    - Xem báo cáo tổng hợp Top 10 ứng dụng/tên miền & Audit Log bằng cả quyền Phụ huynh và Child-View (NT5).
    - Xóa toàn bộ dữ liệu của trẻ (`DELETE /api/v1/children/{child_id}/data`) và dọn dẹp 90 ngày (`purge_expired_events_90d`).
    """
    reset_test_db()
    with TestClient(app) as client:
        # 1. Đăng ký & Đăng nhập Phụ huynh
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "parent.flow@example.com", "password": "MatKhauAnToan@2026", "full_name": "Mẹ Mai"},
        ).json()
        child_id = reg["default_child_id"]
        child_view_token = reg["child_view_token"]

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "parent.flow@example.com", "password": "MatKhauAnToan@2026"},
        ).json()
        headers_parent = {
            "Authorization": f"Bearer {login['access_token']}",
            "X-CSRF-Token": login["csrf_token"],
        }

        # 2. Tạo mã ghép đôi & Ghép đôi Agent
        code = client.post(
            "/api/v1/enroll/generate-code",
            json={"child_id": child_id, "consent_confirmed": True},
            headers=headers_parent,
        ).json()["code"]

        paired = client.post(
            "/api/v1/enroll/pair",
            json={
                "code": code,
                "device_name": "DESKTOP-BE-AN",
                "device_fingerprint": "fp-desktop-001",
            },
        ).json()
        device_id = paired["device_id"]
        hmac_secret = paired["hmac_secret"]
        # Access Token của thiết bị: bắt buộc cho heartbeat, lô sự kiện, yêu cầu của trẻ (BE-01)
        headers_device = {"Authorization": f"Bearer {paired['access_token']}"}

        # 3. Mở kết nối WebSocket của Agent và kiểm tra lệnh khẩn cấp < 5s (F4)
        with client.websocket_connect(f"/ws/device/{device_id}", headers=headers_device) as ws:
            urgent_res = client.post(
                f"/api/v1/commands/{child_id}/urgent",
                json={"type": "LOCK_NOW", "payload": {"reason": "Đến giờ đi ngủ"}},
                headers=headers_parent,
            )
            assert urgent_res.status_code == 200
            ws_msg = ws.receive_json()
            assert ws_msg["type"] == "LOCK_NOW"
            assert ws_msg["payload"]["reason"] == "Đến giờ đi ngủ"

            # 4. Phụ huynh cập nhật Policy -> version tăng lên 2, ký HMAC mới, bắn qua WebSocket
            upd_res = client.put(
                f"/api/v1/policy/{child_id}",
                json={
                    "weekday_limit_minutes": 75,
                    "weekend_limit_minutes": 150,
                    "custom_blacklist": ["adult-sim-01.example.com", "unsafe-content-01.test"],
                },
                headers=headers_parent,
            )
            assert upd_res.status_code == 200
            new_policy = upd_res.json()
            assert new_policy["version"] == 2
            assert new_policy["weekday_limit_minutes"] == 75

            # Kiểm tra chữ ký HMAC-SHA256 khớp với thuật toán của Agent
            signable_copy = {
                k: v for k, v in new_policy.items() if k not in ("hmac_signature", "updated_at")
            }
            assert compute_policy_hmac(signable_copy, hmac_secret) == new_policy["hmac_signature"]

            sync_ws_msg = ws.receive_json()
            assert sync_ws_msg["type"] == "SYNC_POLICY"
            assert sync_ws_msg["payload"]["policy_version"] == 2

        # 5. Agent gửi Heartbeat 60s (với policy_version cũ = 1 -> Server báo sync_policy_required = True)
        hb_res = client.post(
            "/api/v1/heartbeat",
            json={
                "device_id": device_id,
                "policy_version": 1,
                "entertainment_used_sec": 1800,
                "study_used_sec": 3600,
            },
            headers=headers_device,
        )
        assert hb_res.status_code == 200
        assert hb_res.json()["latest_policy_version"] == 2
        assert hb_res.json()["sync_policy_required"] is True

        # 6. Agent gửi lô sự kiện chuẩn 7 trường F3 (kiểm tra tự động gọt URL và chống trùng idempotency_key)
        now_ts = int(time.time())
        batch_payload = [
            {
                "idempotency_key": "idem-uuid-001",
                "ts": now_ts - 120,
                "device_id": device_id,
                "child_id": child_id,
                "type": "app_stop",
                "subject": r"C:\Users\BeAn\AppData\Local\Programs\Microsoft VS Code\code.exe",
                "duration_sec": 1800,
                "policy_id": "pol_child1_v2",
            },
            {
                "idempotency_key": "idem-uuid-002",
                "ts": now_ts - 60,
                "device_id": device_id,
                "child_id": child_id,
                "type": "domain_query",
                "subject": "https://portal.fit.hcmus.edu.vn/courses/mmt?tab=1",
                "duration_sec": 0,
                "policy_id": "pol_child1_v2",
            },
            {
                "idempotency_key": "idem-uuid-003",
                "ts": now_ts - 30,
                "device_id": device_id,
                "child_id": child_id,
                "type": "blocked_domain",
                "subject": "https://sub.adult-sim-01.example.com/restricted/index.html",
                "duration_sec": 0,
                "policy_id": "pol_child1_v2",
            },
            # Bản ghi có cùng idempotency_key 'idem-uuid-002' trong cùng lô -> phải bị bỏ qua
            {
                "idempotency_key": "idem-uuid-002",
                "ts": now_ts - 60,
                "device_id": device_id,
                "child_id": child_id,
                "type": "domain_query",
                "subject": "https://portal.fit.hcmus.edu.vn/courses/mmt?tab=1",
                "duration_sec": 0,
                "policy_id": "pol_child1_v2",
            },
        ]
        batch_res = client.post("/api/v1/events/batch", json=batch_payload, headers=headers_device)
        assert batch_res.status_code == 201
        batch_data = batch_res.json()
        assert batch_data["inserted_count"] == 3
        assert batch_data["skipped_duplicates_count"] == 1
        assert batch_data["events"][0]["subject"] == "code.exe"
        assert batch_data["events"][1]["subject"] == "hcmus.edu.vn"
        assert batch_data["events"][2]["subject"] == "example.com"

        # Gửi lại đúng lô đó lần 2 (mô phỏng Agent retry sau khi mất mạng) -> inserted_count == 0
        retry_res = client.post("/api/v1/events/batch", json=batch_payload, headers=headers_device)
        assert retry_res.status_code == 201
        assert retry_res.json()["inserted_count"] == 0
        assert retry_res.json()["skipped_duplicates_count"] == 4

        # 7. Kiểm tra từ chối sự kiện có chứa trường cấm (window_title / full_url) theo NT2 & F3
        forbidden_field_res = client.post(
            "/api/v1/events/batch",
            json=[
                {
                    "idempotency_key": "idem-bad-001",
                    "ts": now_ts,
                    "device_id": device_id,
                    "child_id": child_id,
                    "type": "app_start",
                    "subject": "chrome.exe",
                    "duration_sec": 10,
                    "policy_id": "pol_child1_v2",
                    "window_title": "Bí mật riêng tư của trẻ",
                }
            ],
            headers=headers_device,
        )
        assert forbidden_field_res.status_code == 422

        # 8. Trẻ gửi yêu cầu xin thêm 15 phút (NT3) & Phụ huynh duyệt
        req_create = client.post(
            "/api/v1/requests",
            json={
                "device_id": device_id,
                "child_id": child_id,
                "request_type": "TIME_EXTENSION",
                "subject": "15",
                "reason": "Con xin thêm 15 phút để nộp bài tập Mạng Máy Tính ạ",
            },
            headers=headers_device,
        )
        assert req_create.status_code == 201
        req_id = req_create.json()["id"]

        review_res = client.post(
            f"/api/v1/requests/{req_id}/review",
            json={
                "status": "APPROVED",
                "parent_response_note": "Mẹ đồng ý, con nộp bài xong nhớ nghỉ ngơi nhé!",
                "extra_minutes": 15,
            },
            headers=headers_parent,
        )
        assert review_res.status_code == 200
        assert review_res.json()["request"]["status"] == "APPROVED"

        # 9. Trẻ tự xem Báo cáo hoạt động & Nhật ký Audit bằng child_view_token (NT5 Minh bạch 2 chiều)
        child_headers = {"X-Child-View-Token": child_view_token}
        report_res = client.get(f"/api/v1/reports/{child_id}/summary?period=day", headers=child_headers)
        assert report_res.status_code == 200
        summary = report_res.json()
        assert summary["total_duration_sec"] == 1800
        assert summary["top_10_apps"][0]["subject"] == "code.exe"
        assert summary["blocked_summary"]["blocked_domains_count"] == 1
        # Đảm bảo mọi sự kiện trả về trong báo cáo chỉ có đúng 7 trường chuẩn F3
        for ev in summary["recent_events_f3"]:
            assert set(ev.keys()) == {
                "ts",
                "device_id",
                "child_id",
                "type",
                "subject",
                "duration_sec",
                "policy_id",
            }

        audit_res = client.get(f"/api/v1/audit/{child_id}", headers=child_headers)
        assert audit_res.status_code == 200
        assert audit_res.json()["total"] >= 3  # URGENT_LOCK_NOW, UPDATE_POLICY, APPROVE_REQUEST

        # 10. Kiểm tra tác vụ tự động xóa dữ liệu cũ hơn 90 ngày (purge_expired_events_90d - F3)
        db = SessionLocal()
        try:
            expired_ts = int(time.time()) - (91 * 86400)
            db.add(
                Event(
                    idempotency_key="idem-expired-91d",
                    ts=expired_ts,
                    device_id=device_id,
                    child_id=child_id,
                    type="domain_query",
                    subject="hcmus.edu.vn",
                    duration_sec=0,
                    policy_id="pol_child1_v1",
                )
            )
            db.commit()
            purged = purge_expired_events_90d(db)
            assert purged == 1
        finally:
            db.close()

        # 11. Kiểm tra nút 'Xóa toàn bộ dữ liệu của con tôi' (DELETE /api/v1/children/{child_id}/data - F3)
        wipe_res = client.delete(f"/api/v1/children/{child_id}/data", headers=headers_parent)
        assert wipe_res.status_code == 200
        assert wipe_res.json()["deleted_events_count"] >= 3
        assert wipe_res.json()["deleted_requests_count"] == 1


def _register_and_pair_device(client: TestClient, email: str) -> dict:
    """Tạo 1 Phụ huynh + ghép đôi 1 thiết bị, trả về token & id để dùng trong các test hồi quy bảo mật."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "MatKhauAnToan@2026", "full_name": "Phụ huynh Test"},
    ).json()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "MatKhauAnToan@2026"},
    ).json()
    headers_parent = {
        "Authorization": f"Bearer {login['access_token']}",
        "X-CSRF-Token": login["csrf_token"],
    }
    code = client.post(
        "/api/v1/enroll/generate-code",
        json={"child_id": reg["default_child_id"], "consent_confirmed": True},
        headers=headers_parent,
    ).json()["code"]
    paired = client.post(
        "/api/v1/enroll/pair",
        json={"code": code, "device_name": "PC-TEST", "device_fingerprint": f"fp-{email}"},
    ).json()
    return {
        "child_id": reg["default_child_id"],
        "device_id": paired["device_id"],
        "headers_parent": headers_parent,
        "headers_device": {"Authorization": f"Bearer {paired['access_token']}"},
        "access_token": paired["access_token"],
    }


def test_be01_device_endpoints_require_device_token():
    """
    HỒI QUY BE-01: `/heartbeat`, `/events/batch`, `POST /requests` bắt buộc Access Token của thiết bị.
    Trước khi sửa, chỉ cần biết `device_id` là ghi đè được quota, bơm sự kiện giả, giả danh trẻ xin giờ.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be01.a@example.com")
        b = _register_and_pair_device(client, "be01.b@example.com")
        now_ts = int(time.time())

        heartbeat = {"device_id": a["device_id"], "policy_version": 1, "entertainment_used_sec": 0}
        event = {
            "idempotency_key": "be01-evt-001",
            "ts": now_ts,
            "device_id": a["device_id"],
            "child_id": a["child_id"],
            "type": "app_stop",
            "subject": "code.exe",
            "duration_sec": 60,
            "policy_id": "pol_test",
        }
        unlock_req = {
            "device_id": a["device_id"],
            "child_id": a["child_id"],
            "request_type": "TIME_EXTENSION",
            "subject": "15",
            "reason": "Yêu cầu giả danh trẻ",
        }

        # 1. Không có token -> 401 (trước đây là 200/201)
        assert client.post("/api/v1/heartbeat", json=heartbeat).status_code == 401
        assert client.post("/api/v1/events/batch", json=[event]).status_code == 401
        assert client.post("/api/v1/requests", json=unlock_req).status_code == 401

        # 2. Token rác hoặc token Phụ huynh không dùng thay token thiết bị được
        bad = {"Authorization": "Bearer not-a-real-token"}
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=bad).status_code == 401
        parent_as_device = {"Authorization": a["headers_parent"]["Authorization"]}
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=parent_as_device).status_code == 403

        # 3. Thiết bị B không được gửi heartbeat / yêu cầu thay cho thiết bị A
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=b["headers_device"]).status_code == 403
        assert client.post("/api/v1/requests", json=unlock_req, headers=b["headers_device"]).status_code == 403

        # 4. Đúng token của A -> thành công như cũ
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=a["headers_device"]).status_code == 200
        assert client.post("/api/v1/requests", json=unlock_req, headers=a["headers_device"]).status_code == 201

        # 5. Thiết bị đã bị Phụ huynh thu hồi -> 403 dù token còn hạn
        revoke = client.post(f"/api/v1/enroll/revoke/{a['device_id']}", headers=a["headers_parent"])
        assert revoke.status_code == 200
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=a["headers_device"]).status_code == 403
        assert client.post("/api/v1/requests", json=unlock_req, headers=a["headers_device"]).status_code == 403


def test_be02_websocket_requires_device_token():
    """
    HỒI QUY BE-02: WebSocket `/ws/device/{id}` bắt buộc `?token=<access_token>` của đúng thiết bị đó.
    Trước khi sửa, ai biết `device_id` cũng nghe được `SYNC_POLICY` (kèm hmac_signature) và chiếm
    kết nối của agent thật khiến lệnh "Khóa máy ngay" không tới máy con.
    """
    from starlette.websockets import WebSocketDisconnect

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be02.a@example.com")
        b = _register_and_pair_device(client, "be02.b@example.com")
        ws_url = f"/ws/device/{a['device_id']}"

        def assert_rejected(url: str) -> None:
            # Bị từ chối trước accept() thì websocket_connect() ném WebSocketDisconnect ngay khi bắt tay
            try:
                with client.websocket_connect(url):
                    pass
            except WebSocketDisconnect:
                return
            assert False, f"WebSocket phải bị từ chối: {url}"

        # 1. Không token, token rác, token của thiết bị khác -> bị từ chối trước khi accept()
        assert_rejected(ws_url)
        assert_rejected(f"{ws_url}?token=not-a-real-token")
        assert_rejected(f"{ws_url}?token={b['access_token']}")

        # Header sai (token thiết bị khác) cũng bị từ chối
        try:
            with client.websocket_connect(ws_url, headers=b["headers_device"]):
                pass
            assert False, "WebSocket với token của thiết bị khác phải bị từ chối"
        except WebSocketDisconnect:
            pass

        def lock_now() -> None:
            res = client.post(
                f"/api/v1/commands/{a['child_id']}/urgent",
                json={"type": "LOCK_NOW", "payload": {"reason": "Đến giờ ngủ"}},
                headers=a["headers_parent"],
            )
            assert res.status_code == 200

        # 2a. Đúng token qua header Authorization (cách agent dùng, không lộ token vào log URL)
        with client.websocket_connect(ws_url, headers=a["headers_device"]) as ws:
            lock_now()
            assert ws.receive_json()["type"] == "LOCK_NOW"

        # 2b. Dự phòng ?token= cho trình duyệt vẫn hoạt động
        with client.websocket_connect(f"{ws_url}?token={a['access_token']}") as ws:
            lock_now()
            assert ws.receive_json()["type"] == "LOCK_NOW"

        # 3. Thu hồi thiết bị khi đang kết nối -> server chủ động đóng kết nối cũ
        with client.websocket_connect(ws_url, headers=a["headers_device"]) as ws:
            revoke = client.post(f"/api/v1/enroll/revoke/{a['device_id']}", headers=a["headers_parent"])
            assert revoke.status_code == 200
            assert revoke.json()["ws_closed"] is True
            try:
                ws.receive_json()
                assert False, "Kết nối của thiết bị bị thu hồi phải bị đóng"
            except WebSocketDisconnect as exc:
                assert exc.code == 1008

        # 4. Thiết bị đã bị thu hồi -> không kết nối lại được dù token còn hạn
        assert_rejected(f"{ws_url}?token={a['access_token']}")


def test_be03_events_batch_bound_to_token_device_and_size():
    """
    HỒI QUY BE-03: `/events/batch` chỉ ghi được sự kiện của chính thiết bị trong token.
    Trước khi sửa: (a) ghi được vào hồ sơ trẻ của phụ huynh khác, (b) device_id lạ -> HTTP 500,
    (c) thiết bị đã thu hồi vẫn ghi được, (d) nhận lô 5000 sự kiện không giới hạn.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be03.a@example.com")
        b = _register_and_pair_device(client, "be03.b@example.com")
        now_ts = int(time.time())

        def make_event(key: str, device_id: str, child_id: int) -> dict:
            return {
                "idempotency_key": key,
                "ts": now_ts,
                "device_id": device_id,
                "child_id": child_id,
                "type": "app_stop",
                "subject": "valorant.exe",
                "duration_sec": 3600,
                "policy_id": "pol_test",
            }

        post_batch = lambda events, headers: client.post("/api/v1/events/batch", json=events, headers=headers)

        # (a) Thiết bị A cố ghi sự kiện vào hồ sơ trẻ của phụ huynh B -> 403, không ghi gì
        res = post_batch([make_event("be03-a1", a["device_id"], b["child_id"])], a["headers_device"])
        assert res.status_code == 403
        # Một sự kiện sai lẫn trong lô hợp lệ cũng làm hỏng cả lô (không ghi một phần)
        mixed = [
            make_event("be03-a2", a["device_id"], a["child_id"]),
            make_event("be03-a3", b["device_id"], b["child_id"]),
        ]
        assert post_batch(mixed, a["headers_device"]).status_code == 403
        report_b = client.get(f"/api/v1/reports/{b['child_id']}/summary", headers=b["headers_parent"]).json()
        assert report_b["total_duration_sec"] == 0

        # (b) device_id không tồn tại -> 403 rõ ràng thay vì HTTP 500
        assert post_batch([make_event("be03-a4", "dev_khong_ton_tai", a["child_id"])], a["headers_device"]).status_code == 403

        # (d) Lô quá 500 sự kiện -> 422; đúng 500 vẫn nhận
        too_big = [make_event(f"be03-big-{i}", a["device_id"], a["child_id"]) for i in range(501)]
        assert post_batch(too_big, a["headers_device"]).status_code == 422
        max_ok = too_big[:500]
        ok = post_batch(max_ok, a["headers_device"])
        assert ok.status_code == 201
        assert ok.json()["inserted_count"] == 500

        # (c) Thiết bị đã bị thu hồi -> 403
        client.post(f"/api/v1/enroll/revoke/{a['device_id']}", headers=a["headers_parent"])
        assert post_batch([make_event("be03-a5", a["device_id"], a["child_id"])], a["headers_device"]).status_code == 403


def test_be04_urgent_add_time_minutes_validated():
    """
    HỒI QUY BE-04: lệnh khẩn ADD_TIME với `minutes` sai kiểu / âm / quá lớn phải trả 422 thay vì HTTP 500
    hoặc bị chấp nhận.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be04.a@example.com")
        url = f"/api/v1/commands/{a['child_id']}/urgent"

        def add_time(payload: dict) -> int:
            return client.post(url, json={"type": "ADD_TIME", "payload": payload}, headers=a["headers_parent"]).status_code

        for bad in ("abc", -5, 0, 241, 99999, 1.5, True, None):
            assert add_time({"minutes": bad}) == 422, bad
        assert client.post(
            url,
            json={"type": "LOCK_NOW", "payload": {"reason": "x" * 201}},
            headers=a["headers_parent"],
        ).status_code == 422

        assert add_time({"minutes": 30}) == 200
        assert add_time({}) == 200  # mặc định 15 phút


def test_be05_unlock_request_reviewed_only_once():
    """
    HỒI QUY BE-05: yêu cầu của trẻ chỉ được duyệt / từ chối 1 lần. Trước khi sửa, duyệt lại lần 2 vẫn trả 200
    và cộng giờ thêm lần nữa.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be05.a@example.com")
        created = client.post(
            "/api/v1/requests",
            json={
                "device_id": a["device_id"],
                "child_id": a["child_id"],
                "request_type": "TIME_EXTENSION",
                "subject": "30",
                "reason": "Con xin thêm 30 phút làm bài",
            },
            headers=a["headers_device"],
        )
        req_id = created.json()["id"]
        review_url = f"/api/v1/requests/{req_id}/review"
        approve = {"status": "APPROVED", "parent_response_note": "Đồng ý", "extra_minutes": 30}

        first = client.post(review_url, json=approve, headers=a["headers_parent"])
        assert first.status_code == 200
        assert first.json()["request"]["status"] == "APPROVED"

        # Duyệt lại hoặc đổi ý từ chối sau khi đã xử lý -> 409, không đổi trạng thái
        assert client.post(review_url, json=approve, headers=a["headers_parent"]).status_code == 409
        reject = {"status": "REJECTED", "parent_response_note": "Thôi"}
        assert client.post(review_url, json=reject, headers=a["headers_parent"]).status_code == 409

        # Chỉ có đúng 1 lần cộng giờ (sự kiện override_granted) được ghi nhận
        db = SessionLocal()
        try:
            granted = db.query(Event).filter(Event.type == "override_granted").count()
        finally:
            db.close()
        assert granted == 1

        summary = client.get(f"/api/v1/reports/{a['child_id']}/summary", headers=a["headers_parent"]).json()
        reviewed = next(r for r in summary["unlock_requests"] if r["id"] == req_id)
        assert reviewed["status"] == "APPROVED"
        assert reviewed["parent_response_note"] == "Đồng ý"


def test_be12_policy_domain_lists_validated():
    """
    HỒI QUY BE-12: `custom_whitelist=["*"]` từng được nhận (agent khớp mọi tên miền -> mở toàn bộ web),
    `custom_blacklist=["111.vn"]` chặn được tên miền miễn trừ NT6, và tên miền trẻ xin mở đi thẳng vào whitelist.
    """
    from app.models import UnlockRequest

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be12.a@example.com")
        policy_url = f"/api/v1/policy/{a['child_id']}"
        put = lambda body: client.put(policy_url, json=body, headers=a["headers_parent"])

        # Whitelist: ký tự đại diện mở rộng / tên miền sai định dạng -> 422
        for bad in (["*"], ["*.com"], ["com"], ["a*b.example.com"], ["?.example.com"], ["http://x.com/path"]):
            assert put({"custom_whitelist": bad}).status_code == 422, bad
        # Blacklist: không được chạm vào miễn trừ NT6 (kể cả tên miền con hoặc tên miền cha)
        for bad in (["111.vn"], ["hcmus.edu.vn"], ["*.edu.vn"], ["gov.vn"]):
            assert put({"custom_blacklist": bad}).status_code == 422, bad
        # Tối đa 500 tên miền mỗi danh sách
        too_many = [f"site{i}.example.com" for i in range(501)]
        assert put({"custom_blacklist": too_many}).status_code == 422

        # Hợp lệ -> 200, được chuẩn hóa chữ thường và bỏ trùng
        ok = put({"custom_blacklist": ["Adult-Sim-01.Example.com", "adult-sim-01.example.com"], "custom_whitelist": ["*.mit.edu"]})
        assert ok.status_code == 200
        assert ok.json()["custom_blacklist"] == ["adult-sim-01.example.com"]
        assert ok.json()["custom_whitelist"] == ["*.mit.edu"]

        # Trẻ xin mở tên miền có ký tự đại diện -> 422 ngay khi tạo yêu cầu
        unblock = {
            "device_id": a["device_id"],
            "child_id": a["child_id"],
            "request_type": "UNBLOCK_DOMAIN",
            "subject": "*",
            "reason": "Xin mở hết",
        }
        assert client.post("/api/v1/requests", json=unblock, headers=a["headers_device"]).status_code == 422

        # Yêu cầu cũ (tạo trước bản sửa) chứa "*" -> duyệt bị chặn 422, whitelist không đổi, vẫn PENDING
        db = SessionLocal()
        try:
            legacy = UnlockRequest(
                device_id=a["device_id"],
                child_id=a["child_id"],
                request_type="UNBLOCK_DOMAIN",
                subject="*",
                reason="Yêu cầu cũ",
                status="PENDING",
            )
            db.add(legacy)
            db.commit()
            legacy_id = legacy.id
        finally:
            db.close()
        approve = client.post(
            f"/api/v1/requests/{legacy_id}/review",
            json={"status": "APPROVED", "parent_response_note": "ok"},
            headers=a["headers_parent"],
        )
        assert approve.status_code == 422
        policy_now = client.get(policy_url, headers=a["headers_parent"]).json()
        assert "*" not in policy_now["custom_whitelist"]
        # Từ chối yêu cầu xấu vẫn được phép
        reject = client.post(
            f"/api/v1/requests/{legacy_id}/review",
            json={"status": "REJECTED", "parent_response_note": "Không hợp lệ"},
            headers=a["headers_parent"],
        )
        assert reject.status_code == 200


def test_be09_secrets_not_hardcoded():
    """
    HỒI QUY BE-09: khóa JWT / AES / HMAC từng ghi cứng trong mã, nên ai có mã nguồn cũng giả mạo được
    Access Token thiết bị và vượt qua toàn bộ BE-01..BE-03. Nay khóa chỉ đến từ biến môi trường / backend/.env.
    """
    import tempfile
    from pathlib import Path

    import jwt as pyjwt

    from app.core import config

    # 1. Token thiết bị ký bằng khóa mặc định cũ (công khai trong mã) bị từ chối
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be09.a@example.com")
        now = int(time.time())
        forged = pyjwt.encode(
            {"sub": a["device_id"], "child_id": a["child_id"], "role": "device", "type": "device_access", "iat": now, "exp": now + 600},
            "ogk-dev-jwt-secret-key-2026-hcmus-mmt-secure-32b",
            algorithm="HS256",
        )
        res = client.post(
            "/api/v1/heartbeat",
            json={"device_id": a["device_id"], "policy_version": 1, "entertainment_used_sec": 0},
            headers={"Authorization": f"Bearer {forged}"},
        )
        assert res.status_code == 401

    # 2. Không còn khóa mặc định nào trong mã nguồn backend
    backend_dir = Path(BACKEND_DIR)
    old_defaults = (
        "ogk-dev-jwt-secret-key-2026",
        "ogk-master-aes-256-gcm-key-hcmus-2026",
        "ogk-policy-hmac-shared-secret-2026",
    )
    for source in [*backend_dir.glob("*.py"), *backend_dir.glob("app/**/*.py"), *backend_dir.glob("scripts/*.py")]:
        if source.name == Path(__file__).name:
            continue
        text = source.read_text(encoding="utf-8")
        for old in old_defaults:
            assert old not in text, f"{source.name} vẫn chứa khóa mặc định {old}"

    # 3. Thiếu khóa -> dừng khởi động; OGK_ENV=lab -> tự sinh khóa và lưu vào .env tạm
    saved_env = {k: os.environ.get(k) for k in (*config.REQUIRED_SECRETS, "OGK_ENV")}
    saved_env_file = config.ENV_FILE
    with tempfile.TemporaryDirectory() as tmp:
        config.ENV_FILE = Path(tmp) / ".env"
        try:
            for key in saved_env:
                os.environ.pop(key, None)
            try:
                config.load_secrets()
                assert False, "Thiếu khóa bí mật thì phải dừng khởi động"
            except RuntimeError:
                pass

            os.environ["OGK_JWT_SECRET"] = "ngan-qua"
            os.environ["OGK_ENV"] = "lab"
            try:
                config.load_secrets()
                assert False, "Khóa ngắn hơn 32 ký tự phải bị từ chối"
            except RuntimeError:
                pass
            os.environ.pop("OGK_JWT_SECRET")

            generated = config.load_secrets()
            assert all(len(v) >= config.MIN_SECRET_LENGTH for v in generated.values())
            saved_text = config.ENV_FILE.read_text(encoding="utf-8")
            assert all(f"{k}={v}" in saved_text for k, v in generated.items())
        finally:
            config.ENV_FILE = saved_env_file
            for key, value in saved_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def test_be07_csrf_required_for_cookie_writes():
    """
    HỒI QUY BE-07: CSRF trước đây chỉ kiểm tra khi client tự gửi header. `POST /auth/children` bằng Cookie phiên,
    không có `X-CSRF-Token` vẫn trả 201 -> trang web lạ có thể lợi dụng Cookie để ghi thay Phụ huynh.
    """
    reset_test_db()
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "be07@example.com", "password": "MatKhauAnToan@2026", "full_name": "Phụ huynh BE07"},
        )
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "be07@example.com", "password": "MatKhauAnToan@2026"},
        ).json()
        # Gửi Cookie thô qua header: client kiểm thử không tự gửi Cookie `Secure` qua http (xem BE-06)
        cookie = {"Cookie": f"ogk_session={login['access_token']}"}
        new_child = {"child_name": "Bé Bình", "birth_year": 2014, "age_group": "12-15"}
        client.cookies.clear()

        # Ghi bằng Cookie: thiếu hoặc sai CSRF -> 403; đúng CSRF -> 201
        assert client.post("/api/v1/auth/children", json=new_child, headers=cookie).status_code == 403
        wrong = {**cookie, "X-CSRF-Token": "sai-ma-csrf"}
        assert client.post("/api/v1/auth/children", json=new_child, headers=wrong).status_code == 403
        right = {**cookie, "X-CSRF-Token": login["csrf_token"]}
        assert client.post("/api/v1/auth/children", json=new_child, headers=right).status_code == 201

        # Đọc bằng Cookie không cần CSRF
        assert client.get("/api/v1/auth/me", headers=cookie).status_code == 200

        # Bearer header không bị CSRF nên không bắt buộc X-CSRF-Token
        bearer = {"Authorization": f"Bearer {login['access_token']}"}
        assert client.post("/api/v1/auth/children", json=new_child, headers=bearer).status_code == 201


def test_be11_login_does_not_reveal_registered_emails():
    """
    HỒI QUY BE-11: trước đây email không tồn tại và sai mật khẩu trả thông báo khác nhau ("còn N lần thử"),
    trả về nhanh hơn (không chạy Argon2) và không bao giờ bị khóa 429 -> dò được email nào đã đăng ký.
    """
    reset_test_db()
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "that@example.com", "password": "MatKhauAnToan@2026", "full_name": "Có thật"},
        )

        def attempts(email: str) -> list:
            out = []
            for i in range(6):
                start = time.perf_counter()
                res = client.post("/api/v1/auth/login", json={"email": email, "password": f"SaiMatKhau{i}xx"})
                out.append((res.status_code, res.json()["detail"], time.perf_counter() - start))
            return out

        real = attempts("that@example.com")
        fake = attempts("khong-ton-tai@example.com")

        # Cùng chuỗi mã trạng thái & thông báo: 4 lần 401 rồi khóa 429
        assert [(c, d) for c, d, _ in real] == [(c, d) for c, d, _ in fake]
        assert [c for c, _, _ in real] == [401, 401, 401, 401, 429, 429]

        # Email không tồn tại vẫn chạy Argon2 nên không nhanh hơn rõ rệt (trước đây nhanh hơn ~60ms/lần)
        real_ms = sum(t for _, _, t in real[:4]) / 4 * 1000
        fake_ms = sum(t for _, _, t in fake[:4]) / 4 * 1000
        assert fake_ms > real_ms * 0.5, (real_ms, fake_ms)


def test_be14_device_id_is_long_and_unique():
    """
    HỒI QUY BE-14: `device_id` từng là `dev_` + 8 ký tự hex (32 bit) -> dễ đoán và có thể trùng (HTTP 500).
    """
    import re
    from unittest import mock

    from app.api import enroll

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be14.a@example.com")
        assert re.fullmatch(r"dev_[A-Za-z0-9_-]{16}", a["device_id"]), a["device_id"]

        # Mã sinh ra lần đầu trùng thiết bị đã có -> tự sinh mã khác thay vì lỗi 500
        fresh = "Z" * 16
        device_id_values = iter([a["device_id"][4:], fresh])
        real_token_urlsafe = enroll.secrets.token_urlsafe

        def fake_token_urlsafe(nbytes=None):
            # Chỉ thay lời gọi sinh device_id (12 byte); refresh token, CSRF... vẫn ngẫu nhiên thật
            return next(device_id_values) if nbytes == 12 else real_token_urlsafe(nbytes)

        with mock.patch.object(enroll.secrets, "token_urlsafe", side_effect=fake_token_urlsafe):
            code = client.post(
                "/api/v1/enroll/generate-code",
                json={"child_id": a["child_id"], "consent_confirmed": True},
                headers=a["headers_parent"],
            ).json()["code"]
            pair = client.post(
                "/api/v1/enroll/pair",
                json={"code": code, "device_name": "PC-2", "device_fingerprint": "fp-be14-2"},
            )
        assert pair.status_code == 200
        assert pair.json()["device_id"] == f"dev_{fresh}"


def test_be08_rate_limits_and_strong_pairing_codes():
    """
    HỒI QUY BE-08: trước đây 120 lần dò mã `/enroll/pair` trong 0,4 giây đều trả 404 và 60 lần đăng nhập sai
    đều trả 401 (không có 429). Mã ghép đôi có tiền tố cố định `OGK` chỉ còn 36^5 khả năng.
    """
    from app.core import rate_limit

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be08.a@example.com")  # dùng 1 lần /pair
        rate_limiter.reset()

        # 1. Dò mã ghép đôi: 10 lần/phút/IP, lần thứ 11 -> 429 kèm Retry-After
        guess = {"code": "AAAAAAAA", "device_name": "PC", "device_fingerprint": "fp-guess"}
        pair_limit, _ = rate_limit.PAIR_LIMIT
        codes = [client.post("/api/v1/enroll/pair", json=guess).status_code for _ in range(pair_limit + 1)]
        assert codes[:pair_limit] == [404] * pair_limit
        blocked = client.post("/api/v1/enroll/pair", json=guess)
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) > 0

        # 2. Đăng nhập dồn dập từ 1 IP (nhiều tài khoản khác nhau) -> 429 sau 20 lần/phút
        login_limit, _ = rate_limit.LOGIN_LIMIT
        statuses = [
            client.post("/api/v1/auth/login", json={"email": f"x{i}@example.com", "password": "SaiMatKhau123"}).status_code
            for i in range(login_limit + 1)
        ]
        assert statuses[-1] == 429 and 429 not in statuses[:login_limit]

        # 3. Phản hồi 429 vẫn có header CORS để web phụ huynh đọc được lỗi
        cors = client.post(
            "/api/v1/auth/login",
            json={"email": "y@example.com", "password": "SaiMatKhau123"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert cors.status_code == 429
        assert cors.headers.get("access-control-allow-origin") == "http://localhost:5173"

        # 4. Mã ghép đôi 8 ký tự hoàn toàn ngẫu nhiên, không còn tiền tố cố định
        rate_limiter.reset()
        new_codes = [
            client.post(
                "/api/v1/enroll/generate-code",
                json={"child_id": a["child_id"], "consent_confirmed": True},
                headers=a["headers_parent"],
            ).json()["code"]
            for _ in range(8)
        ]
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        assert all(len(c) == 8 and set(c) <= allowed for c in new_codes), new_codes
        assert len({c[:3] for c in new_codes}) > 1, new_codes

        # 5. Lưới an toàn toàn API (giảm ngưỡng tạm thời để kiểm thử nhanh)
        rate_limiter.reset()
        saved = rate_limit.GLOBAL_API_LIMIT
        from app import middleware as main_module

        main_module.GLOBAL_API_LIMIT = (3, 60)
        try:
            health = [client.get("/api/v1/health").status_code for _ in range(4)]
        finally:
            main_module.GLOBAL_API_LIMIT = saved
        assert health == [200, 200, 200, 429]


def test_be10_server_runs_over_tls12_with_pinnable_cert():
    """
    HỒI QUY BE-10: server chỉ chạy HTTP (F5 yêu cầu TLS 1.2+), agent không ghim chứng chỉ được.
    Kiểm tra trên server uvicorn THẬT (không phải TestClient): HTTPS hoạt động, fingerprint khớp với
    `gen_cert.py` (định dạng agent ghim), và client chỉ hỗ trợ TLS 1.1 bị từ chối.
    """
    import hashlib
    import json
    import socket
    import ssl
    import subprocess
    import tempfile
    import urllib.request
    from pathlib import Path

    import gen_cert

    backend_dir = Path(BACKEND_DIR)
    # Windows: tiến trình server có thể còn giữ tls.db lúc dọn thư mục tạm
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        fingerprint = gen_cert.generate_self_signed_cert(Path(tmp), ["localhost", "127.0.0.1"])
        cert_file, key_file = Path(tmp) / "cert.pem", Path(tmp) / "key.pem"

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]

        env = {**os.environ, "OGK_DATABASE_URL": f"sqlite:///{Path(tmp) / 'tls.db'}"}
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--app-dir", str(backend_dir),
             "--host", "127.0.0.1", "--port", str(port),
             "--ssl-certfile", str(cert_file), "--ssl-keyfile", str(key_file)],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            trusted = ssl.create_default_context(cafile=str(cert_file))
            url = f"https://127.0.0.1:{port}/api/v1/health"
            health = None
            for _ in range(100):
                try:
                    with urllib.request.urlopen(url, context=trusted, timeout=2) as res:
                        health = json.loads(res.read())
                    break
                except (urllib.error.URLError, ConnectionError, OSError):
                    time.sleep(0.1)
            assert health is not None, "Server HTTPS không khởi động được"
            assert health["tls"] is True

            # Chứng chỉ server trình ra khớp fingerprint mà agent sẽ ghim (OGK_PINNED_CERT_SHA256)
            with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
                with trusted.wrap_socket(raw, server_hostname="127.0.0.1") as tls:
                    assert tls.version() in ("TLSv1.2", "TLSv1.3")
                    presented = hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()
            assert presented == fingerprint

            # Client chỉ hỗ trợ tối đa TLS 1.1 phải bị từ chối bắt tay
            legacy = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            legacy.check_hostname = False
            legacy.verify_mode = ssl.CERT_NONE
            import warnings

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", DeprecationWarning)  # cố ý dùng TLS cũ để kiểm tra bị từ chối
                    legacy.minimum_version = ssl.TLSVersion.TLSv1
                    legacy.maximum_version = ssl.TLSVersion.TLSv1_1
            except ValueError:
                legacy = None  # OpenSSL của máy đã bỏ hẳn TLS < 1.2 phía client
            if legacy is not None:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
                        with legacy.wrap_socket(raw, server_hostname="127.0.0.1"):
                            pass
                    assert False, "TLS 1.1 phải bị từ chối"
                except (ssl.SSLError, ConnectionError, OSError):
                    pass
        finally:
            server.terminate()
            server.wait(timeout=10)


def test_be06_session_cookie_secure_matches_transport():
    """
    HỒI QUY BE-06: Cookie phiên luôn có `Secure` trong khi server chạy HTTP -> trình duyệt không bao giờ gửi lại
    Cookie, đăng nhập bằng Cookie trả 401. Nay `Secure` bật theo HTTPS (hoặc OGK_COOKIE_SECURE=1).
    """
    reset_test_db()
    creds = {"email": "be06@example.com", "password": "MatKhauAnToan@2026"}

    # HTTP (phát triển): Cookie không có Secure nên client tự gửi lại -> /auth/me thành công chỉ bằng Cookie
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json={**creds, "full_name": "Phụ huynh BE06"})
        login = client.post("/api/v1/auth/login", json=creds)
        assert "secure" not in login.headers["set-cookie"].lower()
        assert client.get("/api/v1/auth/me").status_code == 200

    # HTTPS: Cookie bắt buộc có Secure
    with TestClient(app, base_url="https://testserver") as client:
        login = client.post("/api/v1/auth/login", json=creds)
        assert "secure" in login.headers["set-cookie"].lower()
        assert client.get("/api/v1/auth/me").status_code == 200

    # Sau proxy giải mã TLS (server thấy http): ép Secure bằng biến môi trường
    os.environ["OGK_COOKIE_SECURE"] = "1"
    try:
        with TestClient(app) as client:
            login = client.post("/api/v1/auth/login", json=creds)
            assert "secure" in login.headers["set-cookie"].lower()
    finally:
        os.environ.pop("OGK_COOKIE_SECURE", None)


def test_be13_totp_is_enforced():
    """
    HỒI QUY BE-13: TOTP từng không có tác dụng: `totp_code` không được kiểm tra và khóa sinh bằng `token_hex`
    nên app Authenticator không dùng được.
    """
    import base64

    from app.core.security import totp_now

    reset_test_db()
    with TestClient(app) as client:
        creds = {"email": "be13@example.com", "password": "MatKhauAnToan@2026"}
        reg = client.post(
            "/api/v1/auth/register", json={**creds, "full_name": "Phụ huynh BE13", "enable_totp": True}
        ).json()
        secret = reg["totp_secret"]
        base64.b32decode(secret + "=" * (-len(secret) % 8))  # Base32 hợp lệ
        assert reg["totp_uri"].startswith("otpauth://totp/OpenGuardKids%3Abe13%40example.com?secret=")

        login = lambda extra=None: client.post("/api/v1/auth/login", json={**creds, **(extra or {})})

        # Đúng mật khẩu nhưng thiếu / sai mã TOTP -> 401
        assert login().status_code == 401
        assert login({"totp_code": "000000" if totp_now(secret) != "000000" else "111111"}).status_code == 401

        # Đúng mã -> 200; dùng lại đúng mã đó lần nữa -> 401 (chống phát lại)
        code = totp_now(secret)
        assert login({"totp_code": code}).status_code == 200
        assert login({"totp_code": code}).status_code == 401

        # Dò mã 6 số cũng bị khóa 15 phút sau 5 lần sai
        reset_test_db()
        client.post("/api/v1/auth/register", json={**creds, "full_name": "Phụ huynh BE13", "enable_totp": True})
        statuses = [login({"totp_code": f"{i:06d}"}).status_code for i in range(5)]
        assert statuses[-1] == 429

        # Tài khoản không bật TOTP vẫn đăng nhập bình thường
        client.post(
            "/api/v1/auth/register",
            json={"email": "no2fa@example.com", "password": "MatKhauAnToan@2026", "full_name": "Không 2FA"},
        )
        assert client.post(
            "/api/v1/auth/login", json={"email": "no2fa@example.com", "password": "MatKhauAnToan@2026"}
        ).status_code == 200


def test_totp_setup_enable_disable_for_existing_account():
    """TOTP 2 lớp cho tài khoản ĐÃ đăng ký (F5, điểm cộng): thiết lập -> xác nhận mã -> bật; tắt cần mật khẩu + mã."""
    import app.api.auth as auth_router
    from app.core.security import totp_now

    reset_test_db()
    with TestClient(app) as client:
        creds = {"email": "totp-later@example.com", "password": "MatKhauAnToan@2026"}
        client.post("/api/v1/auth/register", json={**creds, "full_name": "Bật TOTP sau"})
        login = client.post("/api/v1/auth/login", json=creds).json()
        headers = {"Authorization": f"Bearer {login['access_token']}", "X-CSRF-Token": login["csrf_token"]}
        assert client.get("/api/v1/auth/me", headers=headers).json()["totp_enabled"] is False

        # Chưa thiết lập mà bật -> 400
        assert client.post("/api/v1/auth/totp/enable", json={"code": "123456"}, headers=headers).status_code == 400

        setup = client.post("/api/v1/auth/totp/setup", headers=headers)
        assert setup.status_code == 200
        secret = setup.json()["totp_secret"]
        assert setup.json()["totp_uri"].startswith("otpauth://totp/")
        # Thiết lập CHƯA làm tài khoản bị yêu cầu mã: vẫn đăng nhập được bằng mật khẩu
        assert client.post("/api/v1/auth/login", json=creds).status_code == 200

        # Mã sai -> 401 và chưa bật; mã đúng -> bật
        wrong = "000000" if totp_now(secret) != "000000" else "111111"
        assert client.post("/api/v1/auth/totp/enable", json={"code": wrong}, headers=headers).status_code == 401
        assert client.post("/api/v1/auth/totp/enable", json={"code": totp_now(secret)}, headers=headers).status_code == 200
        assert client.get("/api/v1/auth/me", headers=headers).json()["totp_enabled"] is True
        assert client.post("/api/v1/auth/totp/setup", headers=headers).status_code == 409, "Không thiết lập lại khi đã bật"

        # Từ giờ đăng nhập bắt buộc có mã; mã vừa dùng để xác nhận không dùng lại được (chống phát lại)
        assert client.post("/api/v1/auth/login", json=creds).status_code == 401
        next_code = totp_now(secret, at=time.time() + 30)
        assert client.post("/api/v1/auth/login", json={**creds, "totp_code": next_code}).status_code == 200

        # Tắt TOTP: sai mật khẩu -> 401; đúng mật khẩu + mã -> tắt
        auth_router._LAST_TOTP_STEP.clear()  # mô phỏng thời gian trôi qua
        bad = client.post("/api/v1/auth/totp/disable", json={"password": "SaiMatKhau@2026x", "code": totp_now(secret)}, headers=headers)
        assert bad.status_code == 401
        ok = client.post("/api/v1/auth/totp/disable", json={"password": creds["password"], "code": totp_now(secret)}, headers=headers)
        assert ok.status_code == 200
        assert client.get("/api/v1/auth/me", headers=headers).json()["totp_enabled"] is False
        assert client.post("/api/v1/auth/login", json=creds).status_code == 200



def test_be15_policy_primary_key_is_stable():
    """
    HỒI QUY BE-15: khóa chính `policies.id` bị đổi tên (`pol_childX_vN`) mỗi lần cập nhật chính sách.
    Nay khóa chính cố định, `policy_id` trong API / HMAC / sự kiện là nhãn theo phiên bản tính từ cột `version`.
    """
    from app.models import Policy

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "be15@example.com")
        policy_url = f"/api/v1/policy/{a['child_id']}"

        def stored_ids() -> list:
            db = SessionLocal()
            try:
                return [row.id for row in db.query(Policy).filter(Policy.child_id == a["child_id"]).all()]
            finally:
                db.close()

        before = stored_ids()
        assert before == [f"pol_child{a['child_id']}"]

        for limit in (70, 80):
            res = client.put(policy_url, json={"weekday_limit_minutes": limit}, headers=a["headers_parent"])
            assert res.status_code == 200
        latest = res.json()
        assert latest["version"] == 3
        assert latest["policy_id"] == f"pol_child{a['child_id']}_v3"
        assert stored_ids() == before  # khóa chính không đổi sau 2 lần cập nhật

        # Sự kiện do server ghi dùng nhãn phiên bản đang áp dụng
        client.post(
            "/api/v1/requests",
            json={
                "device_id": a["device_id"],
                "child_id": a["child_id"],
                "request_type": "TIME_EXTENSION",
                "subject": "15",
                "reason": "Xin thêm giờ",
            },
            headers=a["headers_device"],
        )
        db = SessionLocal()
        try:
            ev = db.query(Event).filter(Event.type == "unlock_request").one()
        finally:
            db.close()
        assert ev.policy_id == f"pol_child{a['child_id']}_v3"


def test_be16_in_memory_state_is_bounded():
    """
    HỒI QUY BE-16: `pending_commands` không giới hạn (máy con offline lâu -> phình RAM) và phiên hết hạn trong
    `ACTIVE_SESSIONS` không bao giờ bị xóa.
    """
    import asyncio

    from app.core import security
    from app.services.ws_manager import MAX_PENDING_COMMANDS_PER_DEVICE, DeviceWebSocketManager

    reset_test_db()  # hàng chờ lệnh nằm trong CSDL (D3)
    manager = DeviceWebSocketManager()

    async def queue_many() -> None:
        for i in range(MAX_PENDING_COMMANDS_PER_DEVICE + 25):
            await manager.send_urgent_to_device("dev_offline", "ADD_TIME", {"minutes": 1, "n": i})

    asyncio.run(queue_many())
    queued = manager.pop_pending_commands("dev_offline")
    assert len(queued) == MAX_PENDING_COMMANDS_PER_DEVICE
    assert queued[-1]["payload"]["n"] == MAX_PENDING_COMMANDS_PER_DEVICE + 24  # giữ lệnh mới nhất

    # Phiên đã hết hạn bị dọn khi tạo phiên mới
    security.ACTIVE_SESSIONS["jti-het-han"] = {"user_id": 1, "role": "parent", "csrf": "x", "exp": int(time.time()) - 1}
    security.create_session_token(1)
    assert "jti-het-han" not in security.ACTIVE_SESSIONS


def test_d3_urgent_commands_survive_server_restart():
    """
    D3: lệnh khẩn gửi lúc máy con mất WebSocket từng chỉ nằm trong RAM, máy chủ khởi động lại là mất (khóa máy,
    cộng giờ). Nay nằm trong CSDL: máy chủ mới (manager mới) vẫn giao đúng thứ tự, mỗi lệnh đúng một lần.
    """
    import asyncio

    from app.models import PendingCommand
    from app.services.ws_manager import PENDING_COMMAND_TTL_SECONDS, DeviceWebSocketManager

    reset_test_db()
    before_restart = DeviceWebSocketManager()

    async def queue() -> None:
        await before_restart.send_urgent_to_device("dev_d3", "LOCK_NOW", {"reason": "Đi ngủ"})
        await before_restart.send_urgent_to_device("dev_d3", "ADD_TIME", {"minutes": 15})
        await before_restart.send_urgent_to_device("dev_khac", "UNLOCK", {})

    asyncio.run(queue())
    after_restart = DeviceWebSocketManager()  # tiến trình máy chủ mới, RAM trống
    got = after_restart.pop_pending_commands("dev_d3")
    assert [(c["type"], c["payload"]) for c in got] == [("LOCK_NOW", {"reason": "Đi ngủ"}), ("ADD_TIME", {"minutes": 15})]
    assert all(c["command_id"].startswith("cmd_") and c["issued_at"] > 0 for c in got)
    assert after_restart.pop_pending_commands("dev_d3") == [], "Mỗi lệnh chỉ giao một lần"

    # Lệnh quá hạn (lâu hơn 7 ngày) bị bỏ, không khóa máy vì một lệnh cũ
    with SessionLocal() as db:
        db.add(PendingCommand(device_id="dev_d3", command_id="cmd_old", command_type="LOCK_NOW", payload_json="{}",
                              issued_at=int(time.time()) - PENDING_COMMAND_TTL_SECONDS - 60))
        db.commit()
    assert after_restart.pop_pending_commands("dev_d3") == []

    # Thu hồi thiết bị thì bỏ lệnh đang chờ của thiết bị đó, không đụng thiết bị khác
    asyncio.run(after_restart.close_device("dev_khac"))
    assert after_restart.pop_pending_commands("dev_khac") == []
    with SessionLocal() as db:
        assert db.query(PendingCommand).count() == 0


def test_be17_paths_run_defaults_and_retention_logging():
    """
    HỒI QUY BE-17: CSDL ở đường dẫn tương đối (`./ogk_server.db` theo thư mục đang đứng), `python main.py` mở
    `0.0.0.0` + `reload=True`, và tác vụ dọn 90 ngày nuốt lỗi bằng `except: pass`.
    """
    import logging
    from pathlib import Path
    from unittest import mock

    from app.core import database
    import app.main as main_module
    from app import workers

    # 1. Đường dẫn CSDL mặc định là tuyệt đối, nằm trong backend/
    assert os.path.isabs(database.DEFAULT_DB_PATH)
    assert Path(database.DEFAULT_DB_PATH).parent == Path(BACKEND_DIR)

    # 2. Mặc định chỉ nghe localhost, không auto-reload; mở LAN phải chủ động đặt OGK_HOST
    saved = {k: os.environ.pop(k, None) for k in ("OGK_HOST", "OGK_RELOAD")}
    try:
        options = main_module.server_run_options()
        assert options["host"] == "127.0.0.1" and options["reload"] is False
        os.environ["OGK_HOST"] = "0.0.0.0"
        assert main_module.server_run_options()["host"] == "0.0.0.0"
    finally:
        for key, value in saved.items():
            os.environ.pop(key, None)
            if value is not None:
                os.environ[key] = value

    # 3. Lỗi khi dọn dữ liệu 90 ngày được ghi log thay vì bị nuốt
    records = []

    class Collect(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = Collect(level=logging.ERROR)
    workers.logger.addHandler(handler)
    try:
        with mock.patch.object(workers, "purge_expired_events_90d", side_effect=RuntimeError("database is locked")):
            assert workers.run_retention_once() is False
    finally:
        workers.logger.removeHandler(handler)
    assert records and records[0].exc_info is not None


def test_ws_reconnect_keeps_new_connection():
    """
    HỒI QUY (ngoài danh sách README): agent kết nối lại WebSocket thì kết nối cũ đóng sau và gỡ luôn kết nối mới,
    khiến lệnh khẩn không tới ngay mà phải chờ heartbeat.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "ws-reconnect@example.com")
        ws_url = f"/ws/device/{a['device_id']}"
        old_ctx = client.websocket_connect(ws_url, headers=a["headers_device"])
        old_ctx.__enter__()  # A: kết nối cũ
        with client.websocket_connect(ws_url, headers=a["headers_device"]) as new_ws:  # B: agent kết nối lại
            old_ctx.__exit__(None, None, None)  # A đóng SAU khi B đã thay thế
            time.sleep(0.3)  # chờ server xử lý xong việc đóng A
            res = client.post(
                f"/api/v1/commands/{a['child_id']}/urgent",
                json={"type": "LOCK_NOW", "payload": {"reason": "test"}},
                headers=a["headers_parent"],
            )
            # B vẫn là kết nối đang dùng: lệnh tới ngay qua WebSocket, không rơi vào hàng đợi heartbeat
            assert res.json()["deliveries"][0]["delivered_via_ws"] is True
            assert new_ws.receive_json()["type"] == "LOCK_NOW"


def test_policy_rejects_unknown_fields_and_saves_app_rules():
    """
    HỒI QUY FE-02/FE-06: `PUT /policy` từng nhận trường sai tên (`daily_limit_weekday_min`) với 200 và tăng version
    mà không đổi gì. Quy tắc ứng dụng phải lưu được khi chưa có mã băm thật (agent khớp theo tên).
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "policy-strict@example.com")
        url = f"/api/v1/policy/{a['child_id']}"
        put = lambda body: client.put(url, json=body, headers=a["headers_parent"])
        version = client.get(url, headers=a["headers_parent"]).json()["version"]

        assert put({"daily_limit_weekday_min": 111}).status_code == 422
        assert client.get(url, headers=a["headers_parent"]).json()["version"] == version

        # Lịch 7x48 và 2 hạn mức lưu được, gửi xuống agent nguyên vẹn
        schedule = [[slot >= 16 for slot in range(48)] for _ in range(7)]
        saved = put({"weekday_limit_minutes": 75, "weekend_limit_minutes": 150, "weekly_schedule": schedule}).json()
        assert saved["weekday_limit_minutes"] == 75 and saved["weekend_limit_minutes"] == 150
        assert saved["weekly_schedule"] == schedule

        # Quy tắc app: không có hash vẫn hợp lệ; hash sai định dạng hoặc nhóm lạ -> 422
        rule = {"process_name": "Roblox.EXE", "action": "BLOCK", "category": "GAMES", "app_name": "Roblox", "reason": "Giờ học"}
        res = put({"app_rules": [rule]})
        assert res.status_code == 200
        stored = res.json()["app_rules"][0]
        assert stored["process_name"] == "roblox.exe" and stored["sha256"] == "" and stored["reason"] == "Giờ học"
        assert put({"app_rules": [{**rule, "sha256": "abc"}]}).status_code == 422
        assert put({"app_rules": [{**rule, "category": "GAME"}]}).status_code == 422
        assert put({"app_rules": [{**rule, "sha256": "a" * 64}]}).status_code == 200

        # Chính sách mặc định không còn mã băm giả
        b = _register_and_pair_device(client, "policy-default@example.com")
        defaults = client.get(f"/api/v1/policy/{b['child_id']}", headers=b["headers_parent"]).json()["app_rules"]
        assert defaults and all(r["sha256"] == "" for r in defaults)


def test_me_returns_csrf_for_cookie_only_session():
    """HỒI QUY FE-04: web chỉ giữ Cookie HttpOnly; tải lại trang lấy lại CSRF token qua /auth/me rồi ghi được."""
    reset_test_db()
    with TestClient(app) as client:
        creds = {"email": "fe04@example.com", "password": "MatKhauAnToan@2026"}
        client.post("/api/v1/auth/register", json={**creds, "full_name": "Phụ huynh FE04"})
        login = client.post("/api/v1/auth/login", json=creds).json()

        me = client.get("/api/v1/auth/me")  # chỉ dùng Cookie, không có Authorization
        assert me.status_code == 200
        assert me.json()["csrf_token"] == login["csrf_token"]

        new_child = {"child_name": "Bé Bình", "birth_year": 2014, "age_group": "12-15"}
        assert client.post("/api/v1/auth/children", json=new_child).status_code == 403
        assert client.post(
            "/api/v1/auth/children", json=new_child, headers={"X-CSRF-Token": me.json()["csrf_token"]}
        ).status_code == 201



def _sent_mails():
    """Thay mailer.send_mail trong các mô-đun dùng nó, trả về danh sách thư đã 'gửi' (không ghi ra outbox)."""
    from unittest import mock

    from app.services import mailer
    from app.services import notify

    sent = []
    fake = lambda to, subject, body, html=None: sent.append((to, subject, body)) or True
    # notify.py nhập thẳng tên `send_mail`; auth.py gọi qua `mailer.send_mail` nên vá thuộc tính của mô-đun mailer
    return sent, [mock.patch.object(notify, "send_mail", fake), mock.patch.object(mailer, "send_mail", fake)]


def test_nc1_nc4_policy_fields_signed():
    """NC-1, NC-4: 4 trường chính sách mới có mặc định, kiểm khoảng và nằm trong chữ ký HMAC."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "nc1@example.com")
        url = f"/api/v1/policy/{a['child_id']}"
        pol = client.get(url, headers=a["headers_parent"]).json()
        assert (pol["offline_weekday_limit_minutes"], pol["offline_weekend_limit_minutes"]) == (30, 45)
        assert (pol["break_reminder_minutes"], pol["break_length_minutes"]) == (0, 5)

        for bad in ({"offline_weekday_limit_minutes": -1}, {"break_reminder_minutes": 181}, {"break_length_minutes": 0}):
            assert client.put(url, json=bad, headers=a["headers_parent"]).status_code == 422, bad
        new = client.put(
            url,
            json={"offline_weekday_limit_minutes": 10, "break_reminder_minutes": 45, "break_length_minutes": 5},
            headers=a["headers_parent"],
        ).json()
        assert new["offline_weekday_limit_minutes"] == 10 and new["break_reminder_minutes"] == 45

        # Chữ ký tính trên cả trường mới: sửa tay 1 trường thì chữ ký không còn khớp
        paired_secret = client.post(
            "/api/v1/enroll/pair", json={"code": "XXXXXXXX", "device_name": "x", "device_fingerprint": "fp-x"}
        )  # chỉ để chắc endpoint còn sống; khóa thật lấy từ DB bên dưới
        assert paired_secret.status_code in (400, 404)
        from app.api.policy import get_child_hmac_secret

        db = SessionLocal()
        try:
            secret = get_child_hmac_secret(db, a["child_id"])
        finally:
            db.close()
        signable = {k: v for k, v in new.items() if k not in ("hmac_signature", "updated_at")}
        assert compute_policy_hmac(signable, secret) == new["hmac_signature"]
        tampered = {**signable, "offline_weekday_limit_minutes": 999}
        assert compute_policy_hmac(tampered, secret) != new["hmac_signature"]


def test_series_export_suggestions():
    """Mục 1.2 (chuỗi theo ngày/giờ), NC-3 (CSV), NC-8 (gợi ý chính sách)."""
    import datetime as dt

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "series@example.com")
        b = _register_and_pair_device(client, "series-other@example.com")
        cid = a["child_id"]

        assert client.get(f"/api/v1/reports/{cid}/suggestions", headers=a["headers_parent"]).json() == {"items": []}

        noon = dt.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        events = []
        for days_ago in range(4):  # 4 ngày, mỗi ngày 90 phút > hạn mức mặc định 60
            ts = int((noon - dt.timedelta(days=days_ago)).timestamp())
            events.append({
                "idempotency_key": f"series-{days_ago}", "ts": ts, "device_id": a["device_id"], "child_id": cid,
                "type": "app_stop", "subject": "valorant.exe", "duration_sec": 90 * 60, "policy_id": "p",
            })
        events.append({
            "idempotency_key": "series-url", "ts": int(noon.timestamp()), "device_id": a["device_id"], "child_id": cid,
            "type": "domain_query", "subject": "https://www.example.com/secret/path?q=1", "duration_sec": 0, "policy_id": "p",
        })
        assert client.post("/api/v1/events/batch", json=events, headers=a["headers_device"]).status_code == 201

        summary = client.get(f"/api/v1/reports/{cid}/summary?period=week", headers=a["headers_parent"]).json()
        assert len(summary["daily_series"]) == 7 and len(summary["hourly_series"]) == 24
        assert summary["daily_series"][-1] == {"date": noon.date().isoformat(), "minutes": 90.0}
        assert summary["hourly_series"][12]["minutes"] == 90.0

        csv_res = client.get(f"/api/v1/reports/{cid}/export?period=week&format=csv", headers=a["headers_parent"])
        assert csv_res.status_code == 200 and csv_res.headers["content-type"].startswith("text/csv")
        text = csv_res.content.decode("utf-8")
        assert text.startswith("﻿muc,ten,gia_tri,don_vi")
        assert "valorant.exe" in text and "example.com" in text and "http" not in text and "/secret" not in text
        assert client.get(f"/api/v1/reports/{cid}/export", headers=b["headers_parent"]).status_code == 403
        assert client.get(f"/api/v1/reports/{cid}/export?format=pdf", headers=a["headers_parent"]).status_code == 422

        ids = {s["id"] for s in client.get(f"/api/v1/reports/{cid}/suggestions", headers=a["headers_parent"]).json()["items"]}
        assert "enable_break_reminder" in ids
        assert client.get(f"/api/v1/reports/{cid}/suggestions", headers=b["headers_parent"]).status_code == 403


def test_nc6_focus_commands():
    """NC-6: FOCUS_START / FOCUS_STOP kiểm kiểu, tới thiết bị qua WebSocket, child-view không gọi được."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "focus@example.com")
        url = f"/api/v1/commands/{a['child_id']}/urgent"
        for bad in ({"minutes": 4}, {"minutes": 241}, {"minutes": "30"}, {"minutes": 30, "reason": "x" * 121}):
            assert client.post(url, json={"type": "FOCUS_START", "payload": bad}, headers=a["headers_parent"]).status_code == 422

        child_view = client.get("/api/v1/auth/me", headers=a["headers_parent"]).json()["children"][0]["child_view_token"]
        client.cookies.clear()
        assert client.post(
            url, json={"type": "FOCUS_START", "payload": {"minutes": 30}}, headers={"X-Child-View-Token": child_view}
        ).status_code == 401

        with client.websocket_connect(f"/ws/device/{a['device_id']}", headers=a["headers_device"]) as ws:
            assert client.post(
                url, json={"type": "FOCUS_START", "payload": {"minutes": 30, "reason": "Làm bài"}}, headers=a["headers_parent"]
            ).status_code == 200
            msg = ws.receive_json()
            assert msg["type"] == "FOCUS_START" and msg["payload"] == {"minutes": 30, "reason": "Làm bài"}
            client.post(url, json={"type": "FOCUS_STOP", "payload": {"x": 1}}, headers=a["headers_parent"])
            assert ws.receive_json()["type"] == "FOCUS_STOP"


def test_nc4_reminders():
    """NC-4: nhắc nhở của phụ huynh, thiết bị chỉ thấy của đúng trẻ, chống IDOR, đẩy SYNC_REMINDERS."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "rem-a@example.com")
        b = _register_and_pair_device(client, "rem-b@example.com")
        url = f"/api/v1/reminders/{a['child_id']}"
        for bad in ({"title": "", "due_in_minutes": 5}, {"title": "x" * 61, "due_in_minutes": 5},
                    {"title": "Toán", "due_in_minutes": 0}, {"title": "Toán", "due_in_minutes": 5, "remind_before_minutes": [0]}):
            assert client.post(url, json=bad, headers=a["headers_parent"]).status_code == 422, bad
        assert client.post(url, json={"title": "Toán", "due_in_minutes": 5}, headers=b["headers_parent"]).status_code == 403

        with client.websocket_connect(f"/ws/device/{a['device_id']}", headers=a["headers_device"]) as ws:
            created = client.post(
                url, json={"title": "<b>Làm bài Toán</b>", "due_in_minutes": 12}, headers=a["headers_parent"]
            )
            assert created.status_code == 201
            assert ws.receive_json()["type"] == "SYNC_REMINDERS"
        rid = created.json()["id"]
        assert created.json()["remind_before_minutes"] == [10, 5, 1]

        items = client.get("/api/v1/device/reminders", headers=a["headers_device"]).json()["items"]
        assert [i["id"] for i in items] == [rid] and items[0]["due_ts"] > int(time.time())
        assert client.get("/api/v1/device/reminders", headers=b["headers_device"]).json()["items"] == []
        assert client.get(url, headers=b["headers_parent"]).status_code == 403
        assert client.delete(f"{url}/{rid}", headers=b["headers_parent"]).status_code == 403
        assert client.delete(f"/api/v1/reminders/{b['child_id']}/{rid}", headers=b["headers_parent"]).status_code == 404

        assert client.delete(f"{url}/{rid}", headers=a["headers_parent"]).status_code == 200
        assert client.get(url, headers=a["headers_parent"]).json()["items"] == []
        client.post(f"/api/v1/enroll/revoke/{a['device_id']}", headers=a["headers_parent"])
        assert client.get("/api/v1/device/reminders", headers=a["headers_device"]).status_code == 403


def test_nc7_tasks_lifecycle():
    """NC-7: giao, báo xong, duyệt một lần, thưởng đúng số phút qua ADD_TIME kèm task_id."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "task-a@example.com")
        b = _register_and_pair_device(client, "task-b@example.com")
        base = f"/api/v1/tasks/{a['child_id']}"
        assert client.post(base, json={"title": "Dọn phòng", "reward_minutes": 121}, headers=a["headers_parent"]).status_code == 422
        task = client.post(base, json={"title": "Dọn phòng", "reward_minutes": 15}, headers=a["headers_parent"]).json()
        tid = task["id"]

        # Duyệt khi trẻ chưa báo xong -> 409; thiết bị của trẻ khác không claim được
        assert client.post(f"{base}/{tid}/review", json={"status": "APPROVED"}, headers=a["headers_parent"]).status_code == 409
        assert client.post(f"/api/v1/device/tasks/{tid}/claim", json={}, headers=b["headers_device"]).status_code == 404
        assert [t["id"] for t in client.get("/api/v1/device/tasks", headers=a["headers_device"]).json()["items"]] == [tid]

        claim = client.post(f"/api/v1/device/tasks/{tid}/claim", json={"note": "Con xong rồi"}, headers=a["headers_device"])
        assert claim.status_code == 200 and claim.json()["status"] == "CLAIMED"
        assert client.post(f"/api/v1/device/tasks/{tid}/claim", json={}, headers=a["headers_device"]).status_code == 409
        assert client.post(f"{base}/{tid}/review", json={"status": "APPROVED"}, headers=b["headers_parent"]).status_code == 403

        with client.websocket_connect(f"/ws/device/{a['device_id']}", headers=a["headers_device"]) as ws:
            ok = client.post(f"{base}/{tid}/review", json={"status": "APPROVED", "note": "Giỏi lắm"}, headers=a["headers_parent"])
            assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
            msg = ws.receive_json()
            while msg["type"] == "SYNC_TASKS":  # lệnh SYNC_TASKS lúc tạo nhiệm vụ còn trong hàng đợi, được gửi bù khi nối WS
                msg = ws.receive_json()
            assert msg["type"] == "ADD_TIME" and msg["payload"] == {"minutes": 15, "task_id": tid, "parent_note": "Giỏi lắm"}
        assert client.post(f"{base}/{tid}/review", json={"status": "APPROVED"}, headers=a["headers_parent"]).status_code == 409

        db = SessionLocal()
        try:
            granted = db.query(Event).filter(Event.type == "override_granted", Event.child_id == a["child_id"]).all()
        finally:
            db.close()
        assert [e.duration_sec for e in granted] == [15 * 60]

        # Từ chối kèm lời nhắn
        t2 = client.post(base, json={"title": "Rửa bát", "reward_minutes": 10}, headers=a["headers_parent"]).json()["id"]
        client.post(f"/api/v1/device/tasks/{t2}/claim", json={}, headers=a["headers_device"])
        rej = client.post(f"{base}/{t2}/review", json={"status": "REJECTED", "note": "Chưa sạch"}, headers=a["headers_parent"])
        assert rej.json()["status"] == "REJECTED" and rej.json()["parent_note"] == "Chưa sạch"
        assert client.delete(f"{base}/{t2}", headers=b["headers_parent"]).status_code == 403
        assert client.delete(f"{base}/{t2}", headers=a["headers_parent"]).status_code == 200

        # "Xóa toàn bộ dữ liệu của con tôi" xóa luôn nhiệm vụ và nhắc nhở
        client.post(f"/api/v1/reminders/{a['child_id']}", json={"title": "Toán", "due_in_minutes": 30}, headers=a["headers_parent"])
        assert client.delete(f"/api/v1/children/{a['child_id']}/data", headers=a["headers_parent"]).status_code == 200
        assert client.get(base, headers=a["headers_parent"]).json()["items"] == []
        assert client.get(f"/api/v1/reminders/{a['child_id']}", headers=a["headers_parent"]).json()["items"] == []


def test_nc5_notifications():
    """NC-5: mỗi loại sinh đúng một thông báo, chống lặp 1 giờ, chỉ chủ nhân đọc được, đánh dấu đã đọc."""
    from contextlib import ExitStack

    from app import workers as main_module
    from app.models import Device

    reset_test_db()
    sent, patches = _sent_mails()
    with ExitStack() as stack, TestClient(app) as client:
        for p in patches:
            stack.enter_context(p)
        a = _register_and_pair_device(client, "notif-a@example.com")
        b = _register_and_pair_device(client, "notif-b@example.com")
        req = {"device_id": a["device_id"], "child_id": a["child_id"], "request_type": "TIME_EXTENSION", "subject": "15", "reason": "Con xin thêm"}
        for _ in range(2):  # lần 2 trong cùng giờ bị gộp
            client.post("/api/v1/requests", json=req, headers=a["headers_device"])

        tid = client.post(f"/api/v1/tasks/{a['child_id']}", json={"title": "Đọc sách", "reward_minutes": 10}, headers=a["headers_parent"]).json()["id"]
        client.post(f"/api/v1/device/tasks/{tid}/claim", json={}, headers=a["headers_device"])

        now_ts = int(time.time())
        special = [
            {"idempotency_key": f"nt-{s}", "ts": now_ts, "device_id": a["device_id"], "child_id": a["child_id"],
             "type": "quota_warning", "subject": s, "duration_sec": 0, "policy_id": "p"}
            for s in ("clock_tamper_detected", "agent_stopping", "offline_expired", "bypass_vpn", "bypass_proxy", "bypass_dns")
        ]
        assert client.post("/api/v1/events/batch", json=special, headers=a["headers_device"]).status_code == 201

        db = SessionLocal()
        try:
            dev = db.query(Device).filter(Device.id == a["device_id"]).first()
            dev.is_online = True
            dev.last_heartbeat_at = dev.last_heartbeat_at.replace(year=2020)
            db.commit()
        finally:
            db.close()
        assert main_module.run_offline_scan_once() == 1
        assert main_module.run_offline_scan_once() == 0  # đã đánh dấu ngoại tuyến

        res = client.get("/api/v1/notifications", headers=a["headers_parent"]).json()
        kinds = sorted(n["kind"] for n in res["items"])
        assert kinds == sorted(["CHILD_REQUEST", "TASK_CLAIMED", "CLOCK_TAMPER", "AGENT_STOPPED", "POLICY_EXPIRED", "DEVICE_OFFLINE", "BYPASS_VPN", "BYPASS_PROXY", "BYPASS_DNS"])
        assert res["unread_count"] == 9 and len(sent) == 9

        assert client.get("/api/v1/notifications", headers=b["headers_parent"]).json()["items"] == []
        first = res["items"][0]["id"]
        assert client.post(f"/api/v1/notifications/{first}/read", headers=b["headers_parent"]).status_code == 404
        assert client.post(f"/api/v1/notifications/{first}/read", headers=a["headers_parent"]).status_code == 200
        assert client.get("/api/v1/notifications?unread=1", headers=a["headers_parent"]).json()["unread_count"] == 8
        assert client.post("/api/v1/notifications/read-all", headers=a["headers_parent"]).json()["marked"] == 8
        assert client.get("/api/v1/notifications?unread=1", headers=a["headers_parent"]).json()["items"] == []


def test_qa1_same_kind_twice_in_one_batch_makes_one_notification():
    """QA vòng 1: phiên CSDL tắt autoflush nên trước đây hai sự kiện cùng loại trong MỘT lô sinh hai thông báo, hai thư."""
    from contextlib import ExitStack

    reset_test_db()
    sent, patches = _sent_mails()
    with ExitStack() as stack, TestClient(app) as client:
        for p in patches:
            stack.enter_context(p)
        a = _register_and_pair_device(client, "notif-batch@example.com")
        now_ts = int(time.time())
        batch = [
            {"idempotency_key": f"dup-tamper-{i}", "ts": now_ts + i, "device_id": a["device_id"], "child_id": a["child_id"],
             "type": "quota_warning", "subject": "clock_tamper_detected", "duration_sec": 0, "policy_id": "p"}
            for i in range(2)
        ]
        res = client.post("/api/v1/events/batch", json=batch, headers=a["headers_device"])
        assert res.status_code == 201 and res.json()["inserted_count"] == 2, "Cả hai sự kiện vẫn được lưu"
        items = client.get("/api/v1/notifications", headers=a["headers_parent"]).json()["items"]
        assert [n["kind"] for n in items] == ["CLOCK_TAMPER"]
        assert len(sent) == 1


def test_qa1_nt6_blocks_rejected_and_default_blacklist_is_empty():
    """
    QA vòng 1: (Q10) server dùng đúng danh sách NT6 của agent, nên từ chối ngay luật chặn mà agent sẽ bỏ qua;
    (Q11) danh sách chặn riêng mặc định rỗng, để tắt nhóm "không phù hợp lứa tuổi" có tác dụng thật.
    """
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "nt6-sync@example.com")
        policy = client.get(f"/api/v1/policy/{a['child_id']}", headers=a["headers_parent"]).json()
        assert policy["custom_blacklist"] == []
        for domain in ("vietjack.com", "m.loigiaihay.com", "time.windows.com"):
            res = client.put(f"/api/v1/policy/{a['child_id']}", json={"custom_blacklist": [domain]}, headers=a["headers_parent"])
            assert res.status_code == 422, domain
        ok = client.put(f"/api/v1/policy/{a['child_id']}", json={"custom_blacklist": ["xbox.microsoft.com"]},
                        headers=a["headers_parent"])
        assert ok.status_code == 200 and ok.json()["custom_blacklist"] == ["xbox.microsoft.com"]


def test_device_requests_and_proxy_headers():
    """Mục 1.1: thiết bị lấy được kết quả duyệt khi lỡ WebSocket; mục 1.3: không tin X-Forwarded-For."""
    import app.main as main_module

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "devreq-a@example.com")
        b = _register_and_pair_device(client, "devreq-b@example.com")
        rid = client.post("/api/v1/requests", json={
            "device_id": a["device_id"], "child_id": a["child_id"], "request_type": "TIME_EXTENSION",
            "subject": "15", "reason": "Con xin thêm"}, headers=a["headers_device"]).json()["id"]
        client.post(f"/api/v1/requests/{rid}/review", json={"status": "REJECTED", "parent_response_note": "Mai nhé"},
                    headers=a["headers_parent"])
        items = client.get("/api/v1/device/requests", headers=a["headers_device"]).json()["items"]
        assert items[0]["id"] == rid and items[0]["status"] == "REJECTED" and items[0]["parent_note"] == "Mai nhé"
        assert client.get("/api/v1/device/requests", headers=b["headers_device"]).json()["items"] == []
        assert client.get("/api/v1/device/requests").status_code == 401
    assert main_module.server_run_options()["proxy_headers"] is False


def _extract_reset_token(mail_path) -> str:
    import re

    body = mail_path.read_text(encoding="utf-8")
    found = re.search(r"/\?reset=([A-Za-z0-9_\-]+)", body)
    assert found, "Thư phải chứa liên kết đặt lại mật khẩu"
    return found.group(1)


def test_nc11a_forgot_password_email_link_and_reset():
    """
    Quên mật khẩu (NC-11a): gửi liên kết về email, không lộ email có tồn tại, token chỉ lưu băm / sống 30 phút / dùng một lần,
    đặt lại xong hủy mọi phiên cũ + mở khóa tạm.
    """
    import datetime
    import hashlib
    import tempfile
    from pathlib import Path

    from app.services import mailer
    from app.models import PasswordReset

    os.environ.pop("OGK_SMTP_HOST", None)  # chế độ lab: thư ghi vào outbox, không gửi đi đâu
    reset_test_db()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        mailer.OUTBOX_DIR = Path(tmp)
        with TestClient(app) as client:
            creds = {"email": "quen-mk@example.com", "password": "MatKhauCu@2026ok"}
            assert client.post("/api/v1/auth/register", json={**creds, "full_name": "Phụ huynh quên MK"}).status_code == 201
            old_login = client.post("/api/v1/auth/login", json=creds).json()
            old_headers = {"Authorization": f"Bearer {old_login['access_token']}"}
            assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 200

            # 1. Email có và không có tài khoản: CÙNG phản hồi; chỉ email thật mới có thư
            real = client.post("/api/v1/auth/password/forgot", json={"email": " Quen-MK@Example.com "})
            fake = client.post("/api/v1/auth/password/forgot", json={"email": "khong-ton-tai@example.com"})
            assert real.status_code == fake.status_code == 202 and real.json() == fake.json()
            assert client.post("/api/v1/auth/password/forgot", json={"email": "khong-phai-email"}).status_code == 422
            assert mailer.latest_outbox_file("khong-ton-tai@example.com") is None, "Email lạ không được nhận thư"
            mail = mailer.latest_outbox_file("quen-mk@example.com")
            assert mail is not None
            token = _extract_reset_token(mail)
            assert mailer.public_web_url() in mail.read_text(encoding="utf-8")

            # 2. Chỉ lưu băm, không lưu token gốc
            with SessionLocal() as db:
                rows = db.query(PasswordReset).all()
                assert len(rows) == 1 and rows[0].token_hash == hashlib.sha256(token.encode()).hexdigest()
                assert token != rows[0].token_hash and rows[0].used_at is None
                assert (rows[0].expires_at - rows[0].created_at) <= datetime.timedelta(minutes=30, seconds=5)

            # 3. Yêu cầu lại ngay (trong 60 giây) không tạo thêm token / thư
            client.post("/api/v1/auth/password/forgot", json={"email": "quen-mk@example.com"})
            with SessionLocal() as db:
                assert db.query(PasswordReset).count() == 1

            # 4. Kiểm tra token trước khi hiện form
            ok = client.get("/api/v1/auth/password/reset/check", params={"token": token})
            assert ok.status_code == 200 and ok.json() == {"valid": True, "requires_totp": False}
            assert client.get("/api/v1/auth/password/reset/check", params={"token": "x" * 40}).status_code == 400

            # 5. Mật khẩu yếu / token sai bị từ chối, token vẫn dùng được sau đó
            assert client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "ngan"}).status_code == 422
            assert client.post("/api/v1/auth/password/reset", json={"token": "y" * 43, "new_password": "MatKhauMoi@2026ok"}).status_code == 400

            # 6. Tài khoản đang bị khóa tạm vì nhập sai -> đặt lại xong đăng nhập được ngay
            for _ in range(5):
                client.post("/api/v1/auth/login", json={**creds, "password": "sai-mat-khau-1234"})
            assert client.post("/api/v1/auth/login", json=creds).status_code == 429
            rate_limiter.reset()

            done = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "MatKhauMoi@2026ok"})
            assert done.status_code == 200, done.text
            assert done.json()["sessions_revoked"] >= 1
            assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401, "Phiên cũ phải bị hủy"
            assert client.post("/api/v1/auth/login", json=creds).status_code == 401, "Mật khẩu cũ không còn dùng được"
            assert client.post("/api/v1/auth/login", json={**creds, "password": "MatKhauMoi@2026ok"}).status_code == 200

            # 7. Token dùng một lần
            again = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "MatKhauKhac@2026ok"})
            assert again.status_code == 400
            assert client.get("/api/v1/auth/password/reset/check", params={"token": token}).status_code == 400

            def age_all_tokens():
                with SessionLocal() as db:  # tua lại thời gian: bỏ qua giãn cách 60 giây
                    for r in db.query(PasswordReset).all():
                        r.created_at = r.created_at - datetime.timedelta(minutes=5)
                    db.commit()

            # 8. Token hết hạn
            age_all_tokens()
            client.post("/api/v1/auth/password/forgot", json={"email": "quen-mk@example.com"})
            token2 = _extract_reset_token(mailer.latest_outbox_file("quen-mk@example.com"))
            assert token2 != token
            with SessionLocal() as db:
                row = db.query(PasswordReset).filter(PasswordReset.token_hash == hashlib.sha256(token2.encode()).hexdigest()).one()
                row.expires_at = datetime.datetime.utcnow() - datetime.timedelta(seconds=1)
                db.commit()
            assert client.post("/api/v1/auth/password/reset", json={"token": token2, "new_password": "MatKhauKhac@2026ok"}).status_code == 400

            # 9. Yêu cầu mới thì token cũ còn sống bị hủy (chỉ token mới nhất dùng được)
            age_all_tokens()
            client.post("/api/v1/auth/password/forgot", json={"email": "quen-mk@example.com"})
            token3 = _extract_reset_token(mailer.latest_outbox_file("quen-mk@example.com"))
            age_all_tokens()
            client.post("/api/v1/auth/password/forgot", json={"email": "quen-mk@example.com"})
            token4 = _extract_reset_token(mailer.latest_outbox_file("quen-mk@example.com"))
            assert token4 != token3
            assert client.post("/api/v1/auth/password/reset", json={"token": token3, "new_password": "MatKhauKhac@2026ok"}).status_code == 400
            assert client.post("/api/v1/auth/password/reset", json={"token": token4, "new_password": "MatKhauKhac@2026ok"}).status_code == 200


def test_nc11a_reset_requires_totp_and_is_rate_limited():
    """Tài khoản bật TOTP vẫn phải nhập mã khi đặt lại mật khẩu (không vượt được 2 lớp); sai mã quá 5 lần thì hủy token."""
    import datetime
    import tempfile
    from pathlib import Path

    from app.services import mailer
    import app.api.auth as auth_router
    from app.models import PasswordReset
    from app.core.security import totp_now

    os.environ.pop("OGK_SMTP_HOST", None)
    reset_test_db()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        mailer.OUTBOX_DIR = Path(tmp)
        with TestClient(app) as client:
            creds = {"email": "totp-quen@example.com", "password": "MatKhauCu@2026ok"}
            reg = client.post("/api/v1/auth/register", json={**creds, "full_name": "Có TOTP", "enable_totp": True}).json()
            secret = reg["totp_secret"]
            new_pw = "MatKhauMoi@2026ok"
            wrong = "000000" if totp_now(secret) != "000000" else "111111"

            client.post("/api/v1/auth/password/forgot", json={"email": creds["email"]})
            token = _extract_reset_token(mailer.latest_outbox_file(creds["email"]))
            assert client.get("/api/v1/auth/password/reset/check", params={"token": token}).json()["requires_totp"] is True

            # thiếu mã / sai mã -> 401 và mật khẩu KHÔNG đổi
            r = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pw})
            assert r.status_code == 401 and "TOTP" in r.json()["detail"]
            assert client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pw, "totp_code": wrong}).status_code == 401
            assert client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pw, "totp_code": "12ab56"}).status_code == 422
            rate_limiter.reset()
            auth_router._LAST_TOTP_STEP.clear()
            assert client.post("/api/v1/auth/login", json={**creds, "totp_code": totp_now(secret)}).status_code == 200, "Mật khẩu cũ chưa đổi"

            auth_router._LAST_TOTP_STEP.clear()
            ok = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pw, "totp_code": totp_now(secret)})
            assert ok.status_code == 200, ok.text
            auth_router._LAST_TOTP_STEP.clear()
            assert client.post("/api/v1/auth/login", json={**creds, "password": new_pw, "totp_code": totp_now(secret)}).status_code == 200

            # sai mã quá 5 lần -> token bị hủy, kể cả khi sau đó nhập đúng
            with SessionLocal() as db:
                for r_ in db.query(PasswordReset).all():
                    r_.created_at = r_.created_at - datetime.timedelta(minutes=5)
                db.commit()
            client.post("/api/v1/auth/password/forgot", json={"email": creds["email"]})
            token2 = _extract_reset_token(mailer.latest_outbox_file(creds["email"]))
            statuses = []
            for _ in range(5):
                rate_limiter.reset()
                statuses.append(client.post("/api/v1/auth/password/reset", json={"token": token2, "new_password": new_pw, "totp_code": wrong}).status_code)
            assert statuses == [401, 401, 401, 401, 400], statuses
            rate_limiter.reset()
            auth_router._LAST_TOTP_STEP.clear()
            assert client.post("/api/v1/auth/password/reset", json={"token": token2, "new_password": new_pw, "totp_code": totp_now(secret)}).status_code == 400

            # giới hạn tần suất: quá 5 yêu cầu quên mật khẩu/phút/IP -> 429
            rate_limiter.reset()
            codes = [client.post("/api/v1/auth/password/forgot", json={"email": f"spam{i}@example.com"}).status_code for i in range(7)]
            assert codes[:5] == [202] * 5 and codes[5] == 429, codes


def test_mailer_smtp_failure_is_swallowed_and_never_logs_body():
    """Gửi thư lỗi (SMTP sập) không làm hỏng API và không ghi nội dung thư (có liên kết đặt lại) vào log."""
    import logging

    from app.services import mailer

    class Capture(logging.Handler):
        def __init__(self):
            super().__init__()
            self.lines = []

        def emit(self, record):
            self.lines.append(record.getMessage() + (record.exc_text or ""))

    import tempfile
    from pathlib import Path

    cap = Capture()
    logging.getLogger("ogk.mailer").addHandler(cap)
    os.environ["OGK_SMTP_HOST"] = "127.0.0.1"
    os.environ["OGK_SMTP_PORT"] = "1"      # không có máy chủ nào nghe
    _old_outbox = mailer.OUTBOX_DIR
    _tmp_outbox = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    mailer.OUTBOX_DIR = Path(_tmp_outbox.name)  # thư dự phòng khi SMTP lỗi ghi vào thư mục tạm
    try:
        assert mailer.send_mail("a@example.com", "Chủ đề", "LIEN-KET-BI-MAT-http://x/?reset=abc") == ""
    finally:
        os.environ.pop("OGK_SMTP_HOST", None)
        os.environ.pop("OGK_SMTP_PORT", None)
        logging.getLogger("ogk.mailer").removeHandler(cap)
        mailer.OUTBOX_DIR = _old_outbox
        _tmp_outbox.cleanup()
    assert cap.lines and not any("LIEN-KET-BI-MAT" in line for line in cap.lines)


def _start_fake_smtp(require_auth: bool = False, drop_on_plain: bool = False, good_login=("bot@example.com", "app-password-ok")):
    """Máy chủ SMTP tối giản (chỉ để test): ghi lại tài khoản đăng nhập và thư nhận được."""
    import base64
    import socketserver
    import threading

    received = {"mails": [], "auth": [], "mail_from": []}

    class Handler(socketserver.StreamRequestHandler):
        def send(self, line):
            self.wfile.write((line + "\r\n").encode())

        def handle(self):
            self.send("220 fake-smtp ready")
            authed = not require_auth
            while True:
                raw = self.rfile.readline()
                if not raw:
                    return
                line = raw.decode(errors="replace").strip()
                cmd = line.upper()
                if cmd.startswith("EHLO") or cmd.startswith("HELO"):
                    self.wfile.write(b"250-fake-smtp\r\n250-AUTH PLAIN LOGIN\r\n250 8BITMIME\r\n")
                elif cmd.startswith("AUTH LOGIN"):
                    # AUTH LOGIN [tên-đăng-nhập-base64]: máy chủ hỏi mật khẩu rồi trả 235 hoặc 535 (như Gmail)
                    pieces = line.split()
                    if len(pieces) > 2:
                        user_b64 = pieces[2]
                    else:
                        self.send("334 VXNlcm5hbWU6")
                        user_b64 = self.rfile.readline().decode().strip()
                    self.send("334 UGFzc3dvcmQ6")
                    pass_b64 = self.rfile.readline().decode().strip()
                    login_pair = (base64.b64decode(user_b64).decode(), base64.b64decode(pass_b64).decode())
                    received["auth"].append(login_pair)
                    authed = login_pair == good_login
                    self.send("235 ok" if authed else "535 5.7.8 Username and Password not accepted")
                elif cmd.startswith("AUTH PLAIN") and drop_on_plain:
                    return  # ngắt kết nối thay vì trả 535: hành vi của Gmail khi nhận AUTH PLAIN sai thông tin
                elif cmd.startswith("AUTH PLAIN"):
                    parts = base64.b64decode(line.split()[2]).split(b"\x00")
                    received["auth"].append((parts[1].decode(), parts[2].decode()))
                    authed = parts[1].decode() == "bot@example.com" and parts[2].decode() == "app-password-ok"
                    self.send("235 ok" if authed else "535 5.7.8 bad credentials")
                elif cmd.startswith("MAIL FROM"):
                    if not authed:
                        self.send("530 authentication required")
                    else:
                        received["mail_from"].append(line)
                        self.send("250 ok")
                elif cmd.startswith("RCPT TO"):
                    self.send("250 ok")
                elif cmd == "DATA":
                    self.send("354 end with <CRLF>.<CRLF>")
                    chunks = []
                    while True:
                        data_line = self.rfile.readline()
                        if data_line in (b".\r\n", b""):
                            break
                        chunks.append(data_line)
                    received["mails"].append(b"".join(chunks))
                    self.send("250 queued")
                elif cmd == "QUIT":
                    self.send("221 bye")
                    return
                else:
                    self.send("250 ok")

    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, received


def test_mailer_sends_real_smtp_with_auth_utf8_and_clear_errors():
    """Gửi email THẬT qua giao thức SMTP (máy chủ giả cục bộ): đăng nhập, người gửi/nhận, tiếng Việt UTF-8, lỗi mật khẩu có giải thích."""
    import email
    from email import policy

    from app.services import mailer

    server, got = _start_fake_smtp(require_auth=True)
    port = server.server_address[1]
    saved = {k: os.environ.get(k) for k in ("OGK_SMTP_HOST", "OGK_SMTP_PORT", "OGK_SMTP_SECURITY", "OGK_SMTP_USER",
                                           "OGK_SMTP_PASSWORD", "OGK_SMTP_FROM", "OGK_SMTP_FROM_NAME")}
    try:
        import tempfile
        from pathlib import Path

        _old_outbox = mailer.OUTBOX_DIR
        _tmp_outbox = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        mailer.OUTBOX_DIR = Path(_tmp_outbox.name)
        os.environ.update({"OGK_SMTP_HOST": "127.0.0.1", "OGK_SMTP_PORT": str(port), "OGK_SMTP_SECURITY": "none",
                           "OGK_SMTP_USER": "bot@example.com", "OGK_SMTP_PASSWORD": "app-password-ok",
                           "OGK_SMTP_FROM": "bot@example.com", "OGK_SMTP_FROM_NAME": "OpenGuard Kids"})
        assert mailer.smtp_configured() and mailer.smtp_settings()["security"] == "none"
        assert mailer.send_mail("phuhuynh@example.com", "OpenGuard Kids: đặt lại mật khẩu", "Chào bạn,\nLiên kết: http://localhost:5173/?reset=abc") == "smtp"
        assert got["auth"] == [("bot@example.com", "app-password-ok")]
        msg = email.message_from_bytes(got["mails"][0], policy=policy.default)
        assert msg["To"] == "phuhuynh@example.com" and msg["Subject"] == "OpenGuard Kids: đặt lại mật khẩu"
        assert "OpenGuard Kids" in msg["From"] and "bot@example.com" in msg["From"]
        assert "?reset=abc" in msg.get_content() and "Chào bạn" in msg.get_content()

        # mật khẩu sai -> không ném lỗi ra ngoài, trả "" và giải thích bằng tiếng Việt (không chứa mật khẩu)
        os.environ["OGK_SMTP_PASSWORD"] = "sai-mat-khau-bi-mat"
        assert mailer.send_mail("phuhuynh@example.com", "x", "y") == ""
        assert "Mật khẩu ứng dụng" in mailer.last_error and "sai-mat-khau-bi-mat" not in mailer.last_error
        assert len(got["mails"]) == 1, "Đăng nhập thất bại thì không có thư nào được gửi"

        # cổng 465 mặc định chọn ssl; không có tài khoản thì không đăng nhập
        os.environ.update({"OGK_SMTP_PORT": "465"})
        os.environ.pop("OGK_SMTP_SECURITY")
        assert mailer.smtp_settings()["security"] == "ssl"
    finally:
        mailer.OUTBOX_DIR = _old_outbox
        _tmp_outbox.cleanup()
        server.shutdown()
        server.server_close()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_nc11a_forgot_password_sends_real_smtp_mail_end_to_end():
    """Luồng thật: bấm quên mật khẩu -> thư được gửi qua SMTP (không ghi outbox) -> dùng liên kết trong thư để đặt lại."""
    import email
    import re
    from email import policy

    from app.services import mailer

    server, got = _start_fake_smtp(require_auth=False)
    saved = {k: os.environ.get(k) for k in ("OGK_SMTP_HOST", "OGK_SMTP_PORT", "OGK_SMTP_SECURITY", "OGK_SMTP_USER",
                                           "OGK_SMTP_PASSWORD", "OGK_SMTP_FROM", "OGK_PUBLIC_WEB_URL")}
    try:
        for k in ("OGK_SMTP_USER", "OGK_SMTP_PASSWORD", "OGK_SMTP_FROM"):
            os.environ.pop(k, None)
        os.environ.update({"OGK_SMTP_HOST": "127.0.0.1", "OGK_SMTP_PORT": str(server.server_address[1]),
                           "OGK_SMTP_SECURITY": "none", "OGK_PUBLIC_WEB_URL": "https://ogk-demo.netlify.app/"})
        reset_test_db()
        with TestClient(app) as client:
            creds = {"email": "smtp-flow@example.com", "password": "MatKhauCu@2026ok"}
            assert client.post("/api/v1/auth/register", json={**creds, "full_name": "Qua SMTP"}).status_code == 201
            assert client.post("/api/v1/auth/password/forgot", json={"email": "smtp-flow@example.com"}).status_code == 202
            assert client.post("/api/v1/auth/password/forgot", json={"email": "khong-co@example.com"}).status_code == 202
            assert len(got["mails"]) == 1, "Chỉ email có tài khoản mới nhận thư"
            msg = email.message_from_bytes(got["mails"][0], policy=policy.default)
            assert msg["To"] == "smtp-flow@example.com"
            token = re.search(r"https://ogk-demo\.netlify\.app/\?reset=([A-Za-z0-9_\-]+)", msg.get_body(("plain",)).get_content()).group(1)
            done = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "MatKhauMoi@2026ok"})
            assert done.status_code == 200, done.text
            assert client.post("/api/v1/auth/login", json={**creds, "password": "MatKhauMoi@2026ok"}).status_code == 200
    finally:
        server.shutdown()
        server.server_close()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_cors_extra_origins_come_from_env_and_reject_wildcards():
    """Địa chỉ web triển khai (Netlify) được thêm bằng OGK_CORS_ORIGINS; '*' bị bỏ qua vì đang dùng cookie."""
    import importlib

    os.environ["OGK_CORS_ORIGINS"] = "https://ogk-demo.netlify.app/, *, https://*.evil.com, ftp://x, http://127.0.0.1:4000"
    try:
        import app.main as main_module

        importlib.reload(main_module)
        assert main_module._EXTRA_CORS_ORIGINS == ["https://ogk-demo.netlify.app", "http://127.0.0.1:4000"]
    finally:
        os.environ.pop("OGK_CORS_ORIGINS", None)
        import app.main as main_module

        importlib.reload(main_module)


def test_https_security_headers_hsts_only_over_tls_and_csp_on_api():
    """F5: header bảo mật trên mọi phản hồi; HSTS chỉ khi HTTPS (và không cho `localhost`); CSP + no-store cho /api."""
    reset_test_db()
    with TestClient(app, base_url="http://testserver") as http_client, TestClient(app, base_url="https://testserver") as tls_client:
        plain = http_client.get("/api/v1/health")
        secure = tls_client.get("/api/v1/health")
        for res in (plain, secure):
            assert res.headers["X-Content-Type-Options"] == "nosniff"
            assert res.headers["X-Frame-Options"] == "DENY"
            assert res.headers["Referrer-Policy"] == "no-referrer"
            assert "camera=()" in res.headers["Permissions-Policy"]
            assert "default-src 'none'" in res.headers["Content-Security-Policy"]
            assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]
            assert res.headers["Cache-Control"] == "no-store"
        assert "Strict-Transport-Security" not in plain.headers, "HTTP thường không được gửi HSTS"
        hsts = secure.headers["Strict-Transport-Security"]
        assert hsts.startswith("max-age=31536000") and "includeSubDomains" in hsts

        # lỗi (401) và giới hạn tần suất (429) cũng có header: middleware nằm ngoài cùng
        denied = tls_client.get("/api/v1/auth/me")
        assert denied.status_code == 401 and denied.headers["X-Content-Type-Options"] == "nosniff"
        assert "Strict-Transport-Security" in denied.headers

        # trang không phải API (/docs) không bị CSP quá chặt làm hỏng, nhưng vẫn có header cơ bản
        docs = http_client.get("/docs")
        assert docs.status_code == 200 and "Content-Security-Policy" not in docs.headers
        assert docs.headers["X-Content-Type-Options"] == "nosniff"

    # `localhost` không nhận HSTS (trình duyệt sẽ nhớ theo tên miền, ép mọi cổng localhost sang HTTPS)
    with TestClient(app, base_url="https://localhost") as local_tls:
        assert "Strict-Transport-Security" not in local_tls.get("/api/v1/health").headers


def test_https_can_be_enforced_by_redirect_and_cookie_secure_over_tls():
    """OGK_REQUIRE_HTTPS=1: yêu cầu HTTP bị chuyển hướng 308 sang HTTPS; qua HTTPS cookie phiên có Secure + HttpOnly + SameSite."""
    reset_test_db()
    creds = {"email": "https-cookie@example.com", "password": "MatKhauAnToan@2026"}
    os.environ["OGK_REQUIRE_HTTPS"] = "1"
    try:
        with TestClient(app, base_url="http://testserver") as http_client:
            res = http_client.get("/api/v1/health?x=1", follow_redirects=False)
            assert res.status_code == 308
            assert res.headers["Location"] == "https://testserver:8443/api/v1/health?x=1"
            assert http_client.post("/api/v1/auth/register", json={**creds, "full_name": "A"}, follow_redirects=False).status_code == 308

        with TestClient(app, base_url="https://testserver") as tls_client:
            assert tls_client.get("/api/v1/health").status_code == 200
            assert tls_client.post("/api/v1/auth/register", json={**creds, "full_name": "Cookie TLS"}).status_code == 201
            login = tls_client.post("/api/v1/auth/login", json=creds)
            assert login.status_code == 200
            cookie = login.headers["set-cookie"].lower()
            assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    finally:
        os.environ.pop("OGK_REQUIRE_HTTPS", None)


def test_mail_demo_local_https_link_html_part_fallback_setup_and_cooldown():
    """Demo local có gửi thư thật: liên kết tự khớp http/https, thư có bản HTML an toàn, SMTP lỗi vẫn có thư dự phòng, nhập khóa an toàn."""
    import email
    import re
    import tempfile
    from email import policy
    from pathlib import Path

    from app.services import mailer

    saved = {k: os.environ.get(k) for k in ("OGK_SMTP_HOST", "OGK_SMTP_PORT", "OGK_SMTP_SECURITY", "OGK_SMTP_USER", "OGK_SMTP_PASSWORD",
                                           "OGK_SMTP_FROM", "OGK_PUBLIC_WEB_URL", "OGK_RESET_COOLDOWN_SECONDS", "OGK_MAIL_FALLBACK_OUTBOX")}
    server, got = _start_fake_smtp(require_auth=False)
    try:
        # 1. Địa chỉ trong liên kết: tự khớp giao thức; OGK_PUBLIC_WEB_URL (nếu đặt) luôn thắng
        os.environ.pop("OGK_PUBLIC_WEB_URL", None)
        assert mailer.public_web_url("http") == "http://localhost:5173"
        assert mailer.public_web_url("https") == "https://localhost:5173"
        os.environ["OGK_PUBLIC_WEB_URL"] = "https://demo.example.org/"
        assert mailer.public_web_url("http") == "https://demo.example.org"
        os.environ.pop("OGK_PUBLIC_WEB_URL")

        # 2. Gửi thật qua SMTP giả: có cả bản chữ và bản HTML; tên người dùng chứa HTML bị thoát; chạy HTTPS thì liên kết là https
        for k in ("OGK_SMTP_USER", "OGK_SMTP_PASSWORD", "OGK_SMTP_FROM"):
            os.environ.pop(k, None)
        os.environ.update({"OGK_SMTP_HOST": "127.0.0.1", "OGK_SMTP_PORT": str(server.server_address[1]),
                           "OGK_SMTP_SECURITY": "none", "OGK_RESET_COOLDOWN_SECONDS": "0"})
        reset_test_db()
        with TestClient(app, base_url="https://testserver") as client:
            creds = {"email": "demo-local@example.com", "password": "MatKhauCu@2026ok"}
            evil_name = '<script>alert(1)</script> Mẹ "An"'
            assert client.post("/api/v1/auth/register", json={**creds, "full_name": evil_name}).status_code == 201
            assert client.post("/api/v1/auth/password/forgot", json={"email": creds["email"]}).status_code == 202
            # cooldown = 0 (demo): bấm gửi lại ngay vẫn ra thư mới, khác token
            assert client.post("/api/v1/auth/password/forgot", json={"email": creds["email"]}).status_code == 202
        assert len(got["mails"]) == 2
        msg = email.message_from_bytes(got["mails"][1], policy=policy.default)
        assert msg.is_multipart() and {p.get_content_type() for p in msg.iter_parts()} == {"text/plain", "text/html"}
        plain = msg.get_body(preferencelist=("plain",)).get_content()
        page = msg.get_body(preferencelist=("html",)).get_content()
        assert re.search(r"https://localhost:5173/\?reset=[A-Za-z0-9_\-]{20,}", plain), "Chạy HTTPS thì liên kết phải là https"
        assert "<script>" not in page and "&lt;script&gt;" in page, "Tên người dùng phải được thoát ký tự trong bản HTML"
        assert 'href="https://localhost:5173/?reset=' in page and "Đặt lại mật khẩu" in page
        t1 = re.search(r"reset=([A-Za-z0-9_\-]+)", email.message_from_bytes(got["mails"][0], policy=policy.default).get_body(("plain",)).get_content()).group(1)
        t2 = re.search(r"reset=([A-Za-z0-9_\-]+)", plain).group(1)
        assert t1 != t2

        # 3. SMTP lỗi: API không hỏng, thư vẫn được lưu dự phòng để demo không đứng; tắt dự phòng được
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            old_dir = mailer.OUTBOX_DIR
            mailer.OUTBOX_DIR = Path(tmp)
            try:
                os.environ["OGK_SMTP_PORT"] = "1"
                assert mailer.send_mail("a@example.com", "Chủ đề", "NOI-DUNG-THU http://x/?reset=zzz") == ""
                saved_file = mailer.latest_outbox_file("a@example.com")
                assert saved_file and "NOI-DUNG-THU" in saved_file.read_text(encoding="utf-8")
                assert mailer.last_error
                os.environ["OGK_MAIL_FALLBACK_OUTBOX"] = "0"
                before = len(list(Path(tmp).glob("*.txt")))
                assert mailer.send_mail("b@example.com", "Chủ đề", "x") == ""
                assert len(list(Path(tmp).glob("*.txt"))) == before, "Tắt dự phòng thì không ghi tệp"
            finally:
                mailer.OUTBOX_DIR = old_dir

        # 4. Nhập khóa Gmail an toàn: ghi .env (không nhân đôi khóa), nạp vào môi trường, mật khẩu không bị in ra
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("OGK_ENV=lab\nOGK_JWT_SECRET=giu-nguyen\nOGK_SMTP_USER=cu@gmail.com\n", encoding="utf-8")
            import io
            from contextlib import redirect_stdout

            out = io.StringIO()
            with redirect_stdout(out):
                values = mailer.setup_gmail(input_fn=lambda _p: " me@gmail.com ", getpass_fn=lambda _p: "abcd efgh ijkl mnop", env_path=env_file)
            text = env_file.read_text(encoding="utf-8")
            assert values["OGK_SMTP_PASSWORD"] == "abcdefghijklmnop" and "abcdefghijklmnop" not in out.getvalue()
            assert text.count("OGK_SMTP_USER=") == 1 and "OGK_SMTP_USER=me@gmail.com" in text
            assert "OGK_JWT_SECRET=giu-nguyen" in text and "OGK_SMTP_HOST=smtp.gmail.com" in text
            for bad in (("khong-phai-email", "abcdefghijkl"), ("me@gmail.com", "ngan")):
                try:
                    mailer.setup_gmail(input_fn=lambda _p, b=bad: b[0], getpass_fn=lambda _p, b=bad: b[1], env_path=env_file)
                    raise AssertionError("Phải từ chối đầu vào không hợp lệ")
                except ValueError:
                    pass
    finally:
        server.shutdown()
        server.server_close()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_mailer_retries_auth_login_when_server_drops_plain_like_gmail():
    """Gmail ngắt kết nối khi AUTH PLAIN bị từ chối: mailer thử lại AUTH LOGIN để (1) gửi được nếu đúng, (2) báo đúng lỗi đăng nhập nếu sai."""
    import tempfile
    from pathlib import Path

    from app.services import mailer

    saved = {k: os.environ.get(k) for k in ("OGK_SMTP_HOST", "OGK_SMTP_PORT", "OGK_SMTP_SECURITY", "OGK_SMTP_USER", "OGK_SMTP_PASSWORD", "OGK_SMTP_FROM")}
    old_dir = mailer.OUTBOX_DIR
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    mailer.OUTBOX_DIR = Path(tmp.name)
    server, got = _start_fake_smtp(require_auth=True, drop_on_plain=True, good_login=("bot@example.com", "app-password-ok"))
    try:
        os.environ.update({"OGK_SMTP_HOST": "127.0.0.1", "OGK_SMTP_PORT": str(server.server_address[1]), "OGK_SMTP_SECURITY": "none",
                           "OGK_SMTP_USER": "bot@example.com", "OGK_SMTP_FROM": "bot@example.com"})
        # đúng mật khẩu: PLAIN bị ngắt nhưng LOGIN thành công -> thư được gửi
        os.environ["OGK_SMTP_PASSWORD"] = "app-password-ok"
        assert mailer.send_mail("x@example.com", "Chủ đề", "Nội dung") == "smtp"
        assert len(got["mails"]) == 1 and ("bot@example.com", "app-password-ok") in got["auth"]
        # sai mật khẩu: báo ĐÚNG là từ chối đăng nhập (không phải "ngắt kết nối/không hỗ trợ bảo mật"), không gửi thư
        os.environ["OGK_SMTP_PASSWORD"] = "mat-khau-sai"
        assert mailer.send_mail("x@example.com", "Chủ đề", "Nội dung") == ""
        assert "Mật khẩu ứng dụng" in mailer.last_error and "TÀI KHOẢN GỬI" in mailer.last_error
        assert "không hỗ trợ" not in mailer.last_error and "mat-khau-sai" not in mailer.last_error
        assert len(got["mails"]) == 1
    finally:
        server.shutdown()
        server.server_close()
        mailer.OUTBOX_DIR = old_dir
        tmp.cleanup()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_notification_mail_is_sent_in_background_and_never_blocks_requests():
    """Thư thông báo cho phụ huynh gửi nền: SMTP chậm / lỗi không được làm treo yêu cầu HTTP của máy trẻ (agent chờ tối đa 8 giây)."""
    import threading
    import time as time_module
    from unittest import mock

    from app.services import mailer
    from app.services import notify

    assert notify.send_mail is mailer.send_mail_background, "notify.py phải gửi thư nền"
    done = threading.Event()
    seen = []

    def slow_smtp(to, subject, body, html=None):
        time_module.sleep(1.0)  # mô phỏng SMTP chậm / sai cấu hình
        seen.append((to, subject))
        done.set()
        return "smtp"

    with mock.patch.object(mailer, "send_mail", slow_smtp):
        started = time_module.monotonic()
        mailer.send_mail_background("phu-huynh@example.com", "Thông báo", "nội dung")
        assert time_module.monotonic() - started < 0.3, "send_mail_background phải trả về ngay"
        assert done.wait(5.0) and seen == [("phu-huynh@example.com", "Thông báo")]

    def boom(*args, **kwargs):
        done.set()
        raise RuntimeError("SMTP sập")

    done.clear()
    with mock.patch.object(mailer, "send_mail", boom):
        mailer.send_mail_background("a@example.com", "x", "y")  # lỗi trong luồng nền không lan ra ngoài
        assert done.wait(5.0)


def test_tester_bug_reject_and_unblock_approval_do_not_need_extra_minutes():
    """Lỗi tester: từ chối yêu cầu báo "Input should be greater than or equal to 1" (web gửi extra_minutes=0)."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "reject-bug@example.com")

        def make_request(kind: str, subject: str) -> int:
            res = client.post(
                "/api/v1/requests",
                json={"device_id": a["device_id"], "child_id": a["child_id"], "request_type": kind, "subject": subject, "reason": "Con cần ạ"},
                headers=a["headers_device"],
            )
            assert res.status_code == 201, res.text
            return res.json()["id"]

        review = lambda rid, body: client.post(f"/api/v1/requests/{rid}/review", json=body, headers=a["headers_parent"])

        # Từ chối: có / không có extra_minutes (kể cả 0 do web cũ gửi) đều phải thành công
        r1 = review(make_request("TIME_EXTENSION", "15"), {"status": "REJECTED", "parent_response_note": "Mai nhé con"})
        assert r1.status_code == 200 and r1.json()["request"]["status"] == "REJECTED", r1.text
        r2 = review(make_request("TIME_EXTENSION", "15"), {"status": "REJECTED", "parent_response_note": "Mai nhé", "extra_minutes": 0})
        assert r2.status_code == 200, r2.text

        # Duyệt yêu cầu MỞ WEB không dùng số phút: extra_minutes=0 vẫn duyệt được và tên miền vào whitelist
        r3 = review(make_request("UNBLOCK_DOMAIN", "khanacademy.org"), {"status": "APPROVED", "parent_response_note": "Ok", "extra_minutes": 0})
        assert r3.status_code == 200 and r3.json()["request"]["status"] == "APPROVED", r3.text
        assert "khanacademy.org" in client.get(f"/api/v1/policy/{a['child_id']}", headers=a["headers_parent"]).json()["custom_whitelist"]

        # Duyệt xin THÊM GIỜ thì bắt buộc số phút 1..240
        rid = make_request("TIME_EXTENSION", "20")
        bad = review(rid, {"status": "APPROVED", "parent_response_note": "Ok", "extra_minutes": 0})
        assert bad.status_code == 422 and "1 đến 240" in bad.json()["detail"], bad.text
        assert review(rid, {"status": "APPROVED", "parent_response_note": "Ok", "extra_minutes": 241}).status_code == 422
        ok = review(rid, {"status": "APPROVED", "parent_response_note": "Ok", "extra_minutes": 20})
        assert ok.status_code == 200 and ok.json()["request"]["status"] == "APPROVED", ok.text


def test_tester_bug_extra_minutes_today_counts_each_grant_once():
    """Lỗi tester: web không tăng "giờ được dùng" dù đã cho thêm giờ. Backend phải trả số phút cho thêm TRONG HÔM NAY, mỗi lần một."""
    import time as time_module

    from app.core.database import SessionLocal as Session_
    from app.models import Event

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "extra-today@example.com")
        cid = a["child_id"]
        summary = lambda: client.get(f"/api/v1/reports/{cid}/summary?period=day", headers=a["headers_parent"]).json()
        assert summary()["extra_minutes_today"] == 0

        # 1. Lệnh khẩn +15 phút
        assert client.post(f"/api/v1/commands/{cid}/urgent", json={"type": "ADD_TIME", "payload": {"minutes": 15}}, headers=a["headers_parent"]).status_code == 200
        assert summary()["extra_minutes_today"] == 15

        # 2. Duyệt yêu cầu xin thêm 10 phút
        rid = client.post("/api/v1/requests", json={"device_id": a["device_id"], "child_id": cid, "request_type": "TIME_EXTENSION", "subject": "10", "reason": "Làm bài"}, headers=a["headers_device"]).json()["id"]
        assert client.post(f"/api/v1/requests/{rid}/review", json={"status": "APPROVED", "parent_response_note": "Ok", "extra_minutes": 10}, headers=a["headers_parent"]).status_code == 200
        assert summary()["extra_minutes_today"] == 25

        # 3. Agent cũng báo sự kiện override_granted riêng (khóa UUID) khi nhận lệnh: KHÔNG được cộng lần hai
        now = int(time_module.time())
        batch = [{"idempotency_key": secrets.token_hex(16), "ts": now, "device_id": a["device_id"], "child_id": cid,
                  "type": "override_granted", "subject": "+15m", "duration_sec": 900, "policy_id": "policy_v1"}]
        assert client.post("/api/v1/events/batch", json=batch, headers=a["headers_device"]).status_code in (200, 201)
        assert summary()["extra_minutes_today"] == 25, "Sự kiện do agent báo không được tính trùng"

        # 4. Cho thêm từ hôm qua không tính vào hôm nay
        with Session_() as db:
            db.add(Event(idempotency_key="urgent_addtime_old", ts=now - 2 * 86400, device_id=a["device_id"], child_id=cid,
                         type="override_granted", subject="+60m", duration_sec=3600, policy_id="policy_v1"))
            db.commit()
        assert summary()["extra_minutes_today"] == 25

        # 5. Phụ huynh khác không thấy số của nhà này
        b = _register_and_pair_device(client, "extra-today-other@example.com")
        assert client.get(f"/api/v1/reports/{b['child_id']}/summary?period=day", headers=b["headers_parent"]).json()["extra_minutes_today"] == 0


def test_tester_bug_device_reports_enforcing_mode_to_parent():
    """Agent ở chế độ thử (không --enforce) không khóa máy thật: phụ huynh phải thấy cờ này để không tưởng giới nghiêm hỏng."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "enforcing@example.com")
        devices = lambda: client.get("/api/v1/auth/me", headers=a["headers_parent"]).json()["children"][0]["devices"]
        assert devices()[0]["enforcing"] is False
        base = {"device_id": a["device_id"], "policy_version": 1, "entertainment_used_sec": 0}
        assert client.post("/api/v1/heartbeat", json={**base, "enforcing": True}, headers=a["headers_device"]).status_code == 200
        assert devices()[0]["enforcing"] is True
        assert client.post("/api/v1/heartbeat", json=base, headers=a["headers_device"]).status_code == 200  # agent cũ không gửi cờ
        assert devices()[0]["enforcing"] is False


def test_admin_role_is_least_privilege():
    """F5: vai trò admin chỉ quản trị hệ thống; không đọc được dữ liệu trẻ nhà khác; chỉ gán được bằng set_role."""
    from set_role import set_role

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "role.parent@example.com")
        b = _register_and_pair_device(client, "role.admin@example.com")
        client.cookies.clear()  # chỉ xác thực bằng header, không dùng cookie còn lại từ lần đăng nhập trước
        assert client.get("/api/v1/admin/overview").status_code == 401
        assert client.get("/api/v1/admin/overview", headers=b["headers_parent"]).status_code == 403

        with SessionLocal() as db:
            assert set_role(db, "role.admin@example.com", "admin")
            assert not set_role(db, "khong.ton.tai@example.com", "admin")
            try:
                set_role(db, "role.admin@example.com", "child-view")
                assert False, "child-view không phải vai trò của tài khoản"
            except ValueError:
                pass
        # Đăng nhập lại để token phiên mang vai trò admin: vẫn KHÔNG được đọc dữ liệu trẻ nhà khác
        login = client.post(
            "/api/v1/auth/login", json={"email": "role.admin@example.com", "password": "MatKhauAnToan@2026"}
        ).json()
        admin = {"Authorization": f"Bearer {login['access_token']}", "X-CSRF-Token": login["csrf_token"]}
        client.cookies.clear()
        for path in ("reports/{}/summary", "audit/{}", "policy/{}"):
            res = client.get("/api/v1/" + path.format(a["child_id"]), headers=admin)
            assert res.status_code == 403, (path, res.status_code)

        overview = client.get("/api/v1/admin/overview", headers=admin)
        assert overview.status_code == 200
        assert overview.json()["users_count"] == 2 and overview.json()["devices_count"] == 2
        assert "children" not in overview.json()

        for _ in range(5):
            client.post("/api/v1/auth/login", json={"email": "role.parent@example.com", "password": "sai-mat-khau-123"})
        locked = client.get("/api/v1/admin/overview", headers=admin).json()["locked_accounts"]
        assert [x["email"] for x in locked] == ["role.parent@example.com"]
        user_id = locked[0]["user_id"]
        assert client.post(f"/api/v1/admin/users/{user_id}/unlock", headers=a["headers_parent"]).status_code in (401, 403)
        assert client.post(f"/api/v1/admin/users/{user_id}/unlock", headers=admin).status_code == 200
        assert client.post(
            "/api/v1/auth/login", json={"email": "role.parent@example.com", "password": "MatKhauAnToan@2026"}
        ).status_code == 200

        with SessionLocal() as db:
            set_role(db, "role.admin@example.com", "parent")  # hạ quyền có hiệu lực ngay, không chờ hết phiên
        assert client.get("/api/v1/admin/overview", headers=admin).status_code == 403


def test_report_day_starts_at_midnight_and_child_admin_account_is_notified():
    """NT5: "hôm nay" tính từ 0 giờ (khớp máy trẻ). F5: sự kiện bypass_admin sinh thông báo cho phụ huynh."""
    import datetime

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "report.day@example.com")
        midnight = int(datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        base = {"device_id": a["device_id"], "child_id": a["child_id"], "policy_id": "pol_test"}
        events = [
            dict(base, idempotency_key="day-today", ts=int(time.time()), type="app_stop", subject="code.exe", duration_sec=60),
            dict(base, idempotency_key="day-yesterday", ts=midnight - 60, type="app_stop", subject="game.exe", duration_sec=900),
            dict(base, idempotency_key="admin-signal", ts=int(time.time()), type="quota_warning", subject="bypass_admin", duration_sec=0),
        ]
        assert client.post("/api/v1/events/batch", json=events, headers=a["headers_device"]).status_code in (200, 201)

        url = f"/api/v1/reports/{a['child_id']}/summary"
        day = client.get(url + "?period=day", headers=a["headers_parent"]).json()
        week = client.get(url + "?period=week", headers=a["headers_parent"]).json()
        assert [x["subject"] for x in day["top_10_apps"]] == ["code.exe"]
        assert {x["subject"] for x in week["top_10_apps"]} == {"code.exe", "game.exe"}

        notes = client.get("/api/v1/notifications", headers=a["headers_parent"]).json()
        assert "CHILD_IS_ADMIN" in str(notes), notes


def test_parent_urgent_message_lifecycle():
    """Lời nhắn khẩn: chống IDOR, máy con tải được, xác nhận một lần, trẻ thấy trong nhật ký, xóa theo dữ liệu / 90 ngày."""
    import datetime

    from app.models import ParentMessage

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "msg.a@example.com")
        b = _register_and_pair_device(client, "msg.b@example.com")
        client.cookies.clear()
        url = f"/api/v1/messages/{a['child_id']}"

        assert client.post(url, json={"text": "Xin chào"}).status_code == 401
        assert client.post(url, json={"text": "Xin chào"}, headers=b["headers_parent"]).status_code == 403
        assert client.get(url, headers=b["headers_parent"]).status_code == 403
        for bad in ({"text": "   "}, {"text": "x" * 301}, {"text": "ok", "audio": "1"}):
            assert client.post(url, json=bad, headers=a["headers_parent"]).status_code == 422, bad

        sent = client.post(url, json={"text": "  Xuống ăn\ncơm   nhé con "}, headers=a["headers_parent"])
        assert sent.status_code == 201 and sent.json()["text"] == "Xuống ăn cơm nhé con"
        mid = sent.json()["id"]
        assert client.get(url, headers=a["headers_parent"]).json()["items"][0]["delivered_at"] is None

        assert client.get("/api/v1/device/messages", headers=b["headers_device"]).json()["items"] == []
        items = client.get("/api/v1/device/messages", headers=a["headers_device"]).json()["items"]
        assert [m["id"] for m in items] == [mid] and items[0]["delivered_at"]

        ack = f"/api/v1/device/messages/{mid}/ack"
        assert client.post(ack, json={"reply": "READ"}, headers=b["headers_device"]).status_code == 404
        assert client.post(ack, json={"reply": "tự gõ"}, headers=a["headers_device"]).status_code == 422
        assert client.post(ack, json={"reply": "NEED_TALK"}, headers=a["headers_device"]).status_code == 200
        assert client.post(ack, json={"reply": "READ"}, headers=a["headers_device"]).status_code == 409
        row = client.get(url, headers=a["headers_parent"]).json()["items"][0]
        assert row["read_at"] and row["reply_code"] == "NEED_TALK"
        assert client.get("/api/v1/device/messages", headers=a["headers_device"]).json()["items"] == []
        assert "MESSAGE_REPLY" in str(client.get("/api/v1/notifications", headers=a["headers_parent"]).json())

        audit = client.get(f"/api/v1/audit/{a['child_id']}", headers=a["headers_device"]).json()
        assert "SEND_MESSAGE" in str(audit) and "cơm" not in str(audit), "Nhật ký không được chép nội dung lời nhắn"

        # quá 90 ngày thì tự xóa
        client.post(url, json={"text": "tin cũ"}, headers=a["headers_parent"])
        with SessionLocal() as db:
            old = db.query(ParentMessage).filter(ParentMessage.text == "tin cũ").first()
            old.created_at = datetime.datetime.now() - datetime.timedelta(days=91)
            db.commit()
        purge_expired_events_90d()
        assert [m["id"] for m in client.get(url, headers=a["headers_parent"]).json()["items"]] == [mid]

        # nút "Xóa toàn bộ dữ liệu của con tôi"
        assert client.delete(f"/api/v1/children/{a['child_id']}/data", headers=a["headers_parent"]).status_code == 200
        assert client.get(url, headers=a["headers_parent"]).json()["items"] == []


def test_wipe_survives_server_restart_and_offline_device_cannot_restore_data():
    """F3: máy ngoại tuyến lúc xóa, hàng chờ lệnh trong RAM mất -> dữ liệu cũ vẫn không quay lại máy chủ."""
    from app.services.ws_manager import ws_manager

    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "wipe.restart@example.com")
        base = {"device_id": a["device_id"], "child_id": a["child_id"], "type": "app_stop", "duration_sec": 60,
                "policy_id": "p"}
        heartbeat = {"device_id": a["device_id"], "policy_version": 1}
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=a["headers_device"]).json()["data_wiped_ts"] is None

        old_ts = int(time.time()) - 3600
        assert client.delete(f"/api/v1/children/{a['child_id']}/data", headers=a["headers_parent"]).status_code == 200
        ws_manager.active_connections.clear()  # máy chủ khởi động lại: mất kết nối, hàng chờ lệnh vẫn ở CSDL (D3)

        wiped = client.post("/api/v1/heartbeat", json=heartbeat, headers=a["headers_device"]).json()
        assert [c["type"] for c in wiped["pending_commands"]] == ["WIPE_LOCAL_CACHE"]
        assert abs(wiped["data_wiped_ts"] - time.time()) < 30
        # Kể cả khi lệnh xóa đã bị lấy đi (hoặc mất), dấu thời gian xóa vẫn chặn dữ liệu cũ quay lại
        assert client.post("/api/v1/heartbeat", json=heartbeat, headers=a["headers_device"]).json()["pending_commands"] == []

        events = [dict(base, idempotency_key="wipe-old", ts=old_ts, subject="old.exe"),
                  dict(base, idempotency_key="wipe-new", ts=int(time.time()) + 1, subject="new.exe")]
        res = client.post("/api/v1/events/batch", json=events, headers=a["headers_device"])
        assert res.status_code == 201 and res.json()["inserted_count"] == 1
        url = f"/api/v1/reports/{a['child_id']}/summary?period=week"
        assert [x["subject"] for x in client.get(url, headers=a["headers_parent"]).json()["top_10_apps"]] == ["new.exe"]

        request = {"device_id": a["device_id"], "child_id": a["child_id"], "request_type": "TIME_EXTENSION",
                   "subject": "15", "reason": "yêu cầu cũ"}
        stale = client.post("/api/v1/requests", json=dict(request, created_ts=old_ts), headers=a["headers_device"])
        assert stale.status_code == 200 and stale.json()["status"] == "DISCARDED_AFTER_WIPE"
        fresh = client.post("/api/v1/requests", json=dict(request, created_ts=int(time.time()) + 1),
                            headers=a["headers_device"])
        assert fresh.status_code == 201
        listed = client.get(url, headers=a["headers_parent"]).json()["unlock_requests"]
        assert len(listed) == 1


if __name__ == "__main__":
    print("=" * 72)
    print("CHẠY KIỂM THỬ TỰ ĐỘNG TOÀN BỘ BACKEND (OGK-SERVER) THEO F1-F5 & NT1-NT6")
    print("=" * 72)
    test_step1_database_and_schemas()
    print("[PASS] Bước 1: SQLite WAL Mode, Foreign Keys, Sanitize F3 Subject (NT2), Ma trận 7x48 (F1)")
    test_step2_security_and_cryptography()
    print("[PASS] Bước 2: Mật mã học Argon2id, AES-256-GCM, Chữ ký toàn vẹn HMAC-SHA256 (F4, F5)")
    test_step3_auth_lockout_idor_and_device_enrollment()
    print("[PASS] Bước 3: Xác thực Phụ huynh, Khóa 15p sau 5 lần sai, Chống IDOR, Ghép đôi 8 ký tự (2.3, F5)")
    test_step4_and_step5_full_workflow_policy_telemetry_websocket_reports()
    print("[PASS] Bước 4 & 5: Chính sách HMAC, WebSocket <5s, Lô sự kiện 7 trường chống trùng, NT3, NT5, Xóa 90 ngày (F3)")
    test_be01_device_endpoints_require_device_token()
    print("[PASS] BE-01: heartbeat / lô sự kiện / yêu cầu của trẻ bắt buộc Access Token thiết bị")
    test_be02_websocket_requires_device_token()
    print("[PASS] BE-02: WebSocket /ws/device/{id} bắt buộc ?token= của đúng thiết bị")
    test_be03_events_batch_bound_to_token_device_and_size()
    print("[PASS] BE-03: Lô sự kiện gắn với thiết bị trong token, từ chối thiết bị thu hồi, tối đa 500 sự kiện")
    test_be04_urgent_add_time_minutes_validated()
    print("[PASS] BE-04: ADD_TIME chỉ nhận minutes là số nguyên 1..240")
    test_be05_unlock_request_reviewed_only_once()
    print("[PASS] BE-05: Yêu cầu của trẻ chỉ được duyệt / từ chối 1 lần (409 nếu xử lý lại)")
    test_be12_policy_domain_lists_validated()
    print("[PASS] BE-12: Danh sách tên miền hợp lệ, cấm '*', không chặn miễn trừ NT6, tối đa 500")
    test_be09_secrets_not_hardcoded()
    print("[PASS] BE-09: Khóa bí mật chỉ từ biến môi trường, thiếu thì dừng, token giả bằng khóa cũ bị từ chối")
    test_be07_csrf_required_for_cookie_writes()
    print("[PASS] BE-07: Ghi bằng Cookie phiên bắt buộc X-CSRF-Token khớp")
    test_be11_login_does_not_reveal_registered_emails()
    print("[PASS] BE-11: Đăng nhập không lộ email đã đăng ký (cùng thông báo, thời gian, khóa)")
    test_be14_device_id_is_long_and_unique()
    print("[PASS] BE-14: device_id 96 bit, tự sinh lại khi trùng")
    test_be08_rate_limits_and_strong_pairing_codes()
    print("[PASS] BE-08: Giới hạn tần suất theo IP (pair, login, toàn API) và mã ghép đôi 8 ký tự ngẫu nhiên")
    test_be10_server_runs_over_tls12_with_pinnable_cert()
    print("[PASS] BE-10: Server chạy HTTPS TLS 1.2+, fingerprint ghim được, từ chối TLS 1.1")
    test_be06_session_cookie_secure_matches_transport()
    print("[PASS] BE-06: Cookie phiên có Secure khi HTTPS, đăng nhập bằng Cookie hoạt động")
    test_be13_totp_is_enforced()
    print("[PASS] BE-13: TOTP 2 lớp bắt buộc, khóa Base32 cho Authenticator, chống phát lại & dò mã")
    test_be15_policy_primary_key_is_stable()
    print("[PASS] BE-15: Khóa chính chính sách cố định, policy_id là nhãn theo phiên bản")
    test_be16_in_memory_state_is_bounded()
    print("[PASS] BE-16: Hàng đợi lệnh chờ có giới hạn, phiên hết hạn được dọn khỏi RAM")
    test_be17_paths_run_defaults_and_retention_logging()
    print("[PASS] BE-17: CSDL đường dẫn tuyệt đối, mặc định 127.0.0.1 không reload, lỗi dọn dữ liệu có log")
    test_ws_reconnect_keeps_new_connection()
    print("[PASS] WebSocket: agent kết nối lại không bị kết nối cũ gỡ mất")
    test_policy_rejects_unknown_fields_and_saves_app_rules()
    print("[PASS] Chính sách: từ chối trường lạ, lưu lịch 7x48 & quy tắc app (không dùng hash giả)")
    test_me_returns_csrf_for_cookie_only_session()
    print("[PASS] /auth/me trả CSRF token cho phiên chỉ dùng Cookie")
    test_nc1_nc4_policy_fields_signed()
    print("[PASS] test_nc1_nc4_policy_fields_signed")
    test_series_export_suggestions()
    print("[PASS] test_series_export_suggestions")
    test_nc6_focus_commands()
    print("[PASS] test_nc6_focus_commands")
    test_nc4_reminders()
    print("[PASS] test_nc4_reminders")
    test_nc7_tasks_lifecycle()
    print("[PASS] test_nc7_tasks_lifecycle")
    test_nc5_notifications()
    print("[PASS] test_nc5_notifications")
    test_qa1_same_kind_twice_in_one_batch_makes_one_notification()
    print("[PASS] NC-5: hai sự kiện cùng loại trong một lô chỉ sinh một thông báo, một thư")
    test_qa1_nt6_blocks_rejected_and_default_blacklist_is_empty()
    print("[PASS] NT6: server từ chối luật chặn trùng danh sách miễn chặn của agent; danh sách chặn mặc định rỗng")
    # Hai test dưới đã có từ trước nhưng chưa được gọi khi chạy `python tests/test_backend.py`
    test_d3_urgent_commands_survive_server_restart()
    print("[PASS] D3: lệnh khẩn đang chờ còn nguyên sau khi máy chủ khởi động lại")
    test_totp_setup_enable_disable_for_existing_account()
    print("[PASS] TOTP: bật / tắt xác thực hai lớp cho tài khoản đã có")
    test_device_requests_and_proxy_headers()
    print("[PASS] test_device_requests_and_proxy_headers")
    test_nc11a_forgot_password_email_link_and_reset()
    print("[PASS] NC-11a: Quên mật khẩu qua liên kết email (không lộ email, token băm/30 phút/một lần, hủy phiên cũ)")
    test_nc11a_reset_requires_totp_and_is_rate_limited()
    print("[PASS] NC-11a: Đặt lại mật khẩu vẫn bắt buộc TOTP, sai mã quá 5 lần hủy token, giới hạn tần suất")
    test_mailer_smtp_failure_is_swallowed_and_never_logs_body()
    print("[PASS] Mailer: lỗi SMTP không làm hỏng API, không ghi nội dung thư vào log")
    test_mailer_sends_real_smtp_with_auth_utf8_and_clear_errors()
    print("[PASS] Mailer: gửi SMTP thật (đăng nhập, UTF-8, người gửi/nhận), lỗi mật khẩu được giải thích")
    test_nc11a_forgot_password_sends_real_smtp_mail_end_to_end()
    print("[PASS] NC-11a: quên mật khẩu gửi thư qua SMTP, liên kết dùng địa chỉ web triển khai, đặt lại thành công")
    test_cors_extra_origins_come_from_env_and_reject_wildcards()
    print("[PASS] CORS: thêm địa chỉ web triển khai bằng OGK_CORS_ORIGINS, không nhận ký tự đại diện")
    test_https_security_headers_hsts_only_over_tls_and_csp_on_api()
    print("[PASS] HTTPS: header bảo mật (nosniff, X-Frame, CSP, no-store), HSTS chỉ khi TLS và không cho localhost")
    test_https_can_be_enforced_by_redirect_and_cookie_secure_over_tls()
    print("[PASS] HTTPS: ép HTTPS bằng chuyển hướng 308, cookie phiên Secure+HttpOnly+SameSite qua TLS")
    test_mail_demo_local_https_link_html_part_fallback_setup_and_cooldown()
    print("[PASS] Demo local: liên kết khớp http/https, thư HTML an toàn, SMTP lỗi có thư dự phòng, nhập khóa Gmail an toàn")
    test_mailer_retries_auth_login_when_server_drops_plain_like_gmail()
    print("[PASS] Mailer: Gmail ngắt kết nối khi AUTH PLAIN sai -> thử lại AUTH LOGIN, báo đúng lỗi đăng nhập")
    test_notification_mail_is_sent_in_background_and_never_blocks_requests()
    print("[PASS] Thông báo: thư gửi nền, SMTP chậm/lỗi không làm treo yêu cầu của máy trẻ")
    test_tester_bug_reject_and_unblock_approval_do_not_need_extra_minutes()
    print("[PASS] Lỗi tester: từ chối / duyệt mở web không cần số phút, duyệt xin giờ vẫn bắt buộc 1..240")
    test_tester_bug_extra_minutes_today_counts_each_grant_once()
    print("[PASS] Lỗi tester: báo cáo trả số phút cho thêm hôm nay (lệnh khẩn + duyệt yêu cầu), không tính trùng sự kiện của agent")
    test_tester_bug_device_reports_enforcing_mode_to_parent()
    print("[PASS] Lỗi tester: thiết bị báo chế độ thực thi / chế độ thử cho phụ huynh")
    test_admin_role_is_least_privilege()
    print("[PASS] F5: vai trò admin quyền tối thiểu, không đọc được dữ liệu trẻ nhà khác")
    test_report_day_starts_at_midnight_and_child_admin_account_is_notified()
    print("[PASS] NT5/F5: báo cáo ngày tính từ 0 giờ, cảnh báo tài khoản trẻ có quyền quản trị")
    test_parent_urgent_message_lifecycle()
    print("[PASS] Lời nhắn khẩn: chống IDOR, xác nhận một lần, không lộ nội dung vào nhật ký, xóa 90 ngày / theo yêu cầu")
    test_wipe_survives_server_restart_and_offline_device_cannot_restore_data()
    print("[PASS] F3: xóa dữ liệu vẫn có hiệu lực khi máy ngoại tuyến và máy chủ khởi động lại")
    print("=" * 72)
    print("TẤT CẢ KỊCH BẢN KIỂM THỬ BACKEND ĐỀU THÀNH CÔNG 100%!")


def test_block_reasons_are_signed_and_request_note_is_editable():
    """NT4: lời phụ huynh viết nằm trong chính sách có chữ ký; lời nhắn của yêu cầu đã duyệt sửa được."""
    reset_test_db()
    with TestClient(app) as client:
        a = _register_and_pair_device(client, "reasons@example.com")
        url = f"/api/v1/policy/{a['child_id']}"
        headers = a["headers_parent"]
        assert "block_reasons" not in client.get(url, headers=headers).json()

        new = client.put(url, json={"block_reasons": {"categories": {"games": "Để cuối tuần"}}}, headers=headers).json()
        assert new["block_reasons"] == {"categories": {"games": "Để cuối tuần"}}
        from app.api.policy import get_child_hmac_secret

        db = SessionLocal()
        try:
            secret = get_child_hmac_secret(db, a["child_id"])
        finally:
            db.close()
        signable = {k: v for k, v in new.items() if k not in ("hmac_signature", "updated_at")}
        assert compute_policy_hmac(signable, secret) == new["hmac_signature"]

        cleared = client.put(url, json={"block_reasons": {"categories": {"games": ""}}}, headers=headers).json()
        assert "block_reasons" not in cleared
        assert client.put(url, json={"block_reasons": {"khac": {}}}, headers=headers).status_code == 422
        assert client.patch(
            "/api/v1/requests/999999/note", json={"parent_response_note": "x"}, headers=headers
        ).status_code == 404
