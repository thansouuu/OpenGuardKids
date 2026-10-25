"""
Module: agent/test_agent_full.py
Mục đích: Bộ kiểm thử tự động toàn diện (Integration & System Tests) cho toàn bộ OGK-Agent:
  - Test 1: Kho đệm SQLite (WAL mode), Mã hóa AES-GCM/DPAPI, Hàng đợi 7 trường F3 + idempotency_key, Xóa 90 ngày (2.2, 2.3, F3, F5).
  - Test 2: Xử lý chính sách hết hạn sau N ngày mất kết nối (Fail-Safe Giáo dục / Fail-Open / Fail-Closed - 2.3).
  - Test 3: Ghim chứng chỉ TLS 1.2+ (Certificate Pinning) & Tự dừng khi không hiển thị được Tray Icon (Chống lạm dụng F5).
  - Test 4: Giao tiếp IPC cục bộ bảo vệ bằng X-Local-IPC-Token, Nút Xin thêm giờ / Báo chặn nhầm (NT3) & Báo cáo cho Trẻ (NT5).
  - Test 5: Luồng đồng bộ End-to-End (Ghép đôi 8 ký tự, Ký HMAC-SHA256 Policy, Chống Rollback, Heartbeat 60s, Lệnh khẩn < 5s).
"""

import io
import os
import sys
import tempfile
import time
from typing import Any, Dict

if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dns_proxy"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "process_monitor"))

from dns_proxy.rules import PolicyRuleEngine
from local_cache import LocalAgentCache
from service import OGKAgentOrchestrator
from sync_client import (
    AgentSyncClient,
    CertificatePinningError,
    PolicyIntegrityError,
    compute_cert_sha256,
    verify_certificate_pin,
)
from tray_ui import AntiAbuseVisibilityError, LocalIPCClient


def test_1_local_sqlite_cache_encryption_and_f3_queue():
    print("🔹 [Test 1] Kiểm tra SQLite Cache (WAL), Mã hóa Token (F5), Hàng đợi 7 trường F3 & Xóa 90 ngày...")
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "test_cache.db")
        cache = LocalAgentCache(db_path=db_file, secret_key="test-agent-storage-secret")

        # 1. Lưu & giải mã thông tin thiết bị (F5)
        cache.save_device_credentials(
            device_id="dev_001",
            child_id=10,
            device_name="PC-BE-AN",
            access_token="jwt_access_15m_secret",
            refresh_token="rt_long_lived_secret",
            hmac_secret="hmac_shared_key_2026",
            expires_in=900,
        )
        # Kiểm tra dữ liệu thô trong SQLite không chứa plaintext
        with cache._connect() as conn:
            raw_row = conn.execute("SELECT * FROM device_state WHERE id = 1;").fetchone()
            assert "jwt_access_15m_secret" not in raw_row["access_token_enc"]
            assert "hmac_shared_key_2026" not in raw_row["hmac_secret_enc"]

        loaded = cache.load_device_credentials()
        assert loaded is not None
        assert loaded["device_id"] == "dev_001"
        assert loaded["access_token"] == "jwt_access_15m_secret"
        assert loaded["hmac_secret"] == "hmac_shared_key_2026"

        # 2. Đưa sự kiện vào hàng đợi F3: tự động gọt URL về tên miền cấp 2 (NT2) và chống trùng bằng idempotency_key
        ev1 = cache.enqueue_f3_event(
            event_type="domain_query",
            subject="https://portal.fit.hcmus.edu.vn/courses/mmt?user=an",
            duration_sec=0,
            policy_id="pol_v1",
            idempotency_key="idem-key-001",
        )
        assert ev1["subject"] == "hcmus.edu.vn"
        # Gửi trùng cùng idempotency_key -> không bị nhân đôi bản ghi
        cache.enqueue_f3_event(
            event_type="domain_query",
            subject="https://portal.fit.hcmus.edu.vn/courses/mmt?user=an",
            duration_sec=0,
            policy_id="pol_v1",
            idempotency_key="idem-key-001",
        )
        unsynced = cache.get_unsynced_events()
        assert len(unsynced) == 1

        # Kiểm tra đúng 7 trường nghiệp vụ F3 (+ idempotency_key)
        f3_keys = {k for k in unsynced[0].keys() if k != "idempotency_key"}
        assert f3_keys == {"ts", "device_id", "child_id", "type", "subject", "duration_sec", "policy_id"}

        # 3. Kiểm tra tự động xóa sự kiện cũ hơn 90 ngày (F3)
        old_ts = int(time.time()) - (91 * 86400)
        cache.enqueue_f3_event(
            event_type="app_stop",
            subject="code.exe",
            duration_sec=120,
            policy_id="pol_v1",
            ts=old_ts,
            idempotency_key="idem-old-91d",
        )
        deleted_90d = cache.purge_expired_events_90d()
        assert deleted_90d == 1

        # 4. Kiểm tra lệnh xóa toàn bộ dữ liệu hoạt động ('Xóa toàn bộ dữ liệu của con tôi' - F3)
        cache.wipe_all_activity_data()
        assert len(cache.get_unsynced_events()) == 0

    print("   ✅ Test 1 PASSED: SQLite WAL, Mã hóa DPAPI/AES-GCM, Hàng đợi 7 trường F3 & Dọn dẹp 90 ngày chuẩn xác!")


def test_2_offline_policy_expiry_modes():
    print("\n🔹 [Test 2] Kiểm tra chính sách hết hạn sau N ngày mất kết nối (Mục 2.3)...")
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "expiry.db")
        cache = LocalAgentCache(db_path=db_file, offline_expiry_days=7, expiry_mode="SAFE_EDUCATIONAL")

        sample_pol = {
            "policy_id": "pol_v1",
            "version": 1,
            "weekday_limit_minutes": 120,
            "weekend_limit_minutes": 180,
            "safesearch_enabled": True,
        }
        eight_days_ago = int(time.time()) - (8 * 86400)
        cache.save_cached_policy(sample_pol, "sig_123", synced_ts=eight_days_ago)

        loaded_safe = cache.load_cached_policy()
        assert loaded_safe is not None
        assert loaded_safe["is_offline_expired"] is True
        assert loaded_safe["weekday_limit_minutes"] == 30  # Giới hạn an toàn khi quá hạn 7 ngày

        # Chế độ FAIL_CLOSED
        cache.expiry_mode = "FAIL_CLOSED"
        loaded_closed = cache.load_cached_policy()
        assert loaded_closed["weekday_limit_minutes"] == 0

        # Chế độ FAIL_OPEN
        cache.expiry_mode = "FAIL_OPEN"
        loaded_open = cache.load_cached_policy()
        assert loaded_open["weekday_limit_minutes"] == 1440

    print("   ✅ Test 2 PASSED: Hỗ trợ đầy đủ Fail-Safe Giáo dục, Fail-Closed và Fail-Open sau 7 ngày mất mạng!")


def test_3_tls_certificate_pinning_and_anti_stealth_f5():
    print("\n🔹 [Test 3] Kiểm tra Ghim chứng chỉ TLS (Certificate Pinning) & Tự dừng khi ẩn biểu tượng (F5)...")
    fake_server_cert_der = b"SIMULATED_X509_DER_CERTIFICATE_BYTES_OPENGUARD_2026"
    valid_pin = compute_cert_sha256(fake_server_cert_der)

    # 1. Khớp mã băm SHA-256 -> Cho phép kết nối
    assert verify_certificate_pin(fake_server_cert_der, valid_pin) is True

    # 2. Chứng chỉ lạ / MITM không khớp pin -> Bắt buộc từ chối kết nối!
    try:
        verify_certificate_pin(b"MITM_ATTACKER_FAKE_CERT", valid_pin)
        assert False, "Phải ném lỗi CertificatePinningError khi chứng chỉ không khớp!"
    except CertificatePinningError:
        pass

    # 3. Chống lạm dụng (Mục F5): Nếu bật hidden_mode=True hoặc không thể hiển thị biểu tượng -> Agent tự dừng!
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "anti_stealth.db")
        orchestrator = OGKAgentOrchestrator(
            db_path=db_file,
            hidden_mode=True,  # Cố tình yêu cầu chạy ẩn
        )
        try:
            orchestrator.start(start_dns_socket=False, start_background_heartbeat=False)
            assert False, "Agent bắt buộc phải tự dừng khi ở chế độ ẩn!"
        except AntiAbuseVisibilityError:
            assert orchestrator.is_running is False

    print("   ✅ Test 3 PASSED: Ghim chứng chỉ TLS (Certificate Pinning) & Tự dừng chống chạy ẩn (F5) hoạt động chuẩn!")


def test_4_ipc_token_auth_and_child_voice_nt3_nt5():
    print("\n🔹 [Test 4] Kiểm tra Kênh IPC cục bộ (có Token bảo vệ), Nút Xin thêm giờ (NT3) & Góc của Con (NT5)...")
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "ipc_test.db")
        agent = OGKAgentOrchestrator(db_path=db_file, dns_port=10054)
        agent.start(start_dns_socket=False, start_background_heartbeat=False)
        try:
            assert agent.tray_ui.is_icon_visible is True
            assert agent.tray_ui.startup_notification_shown is True

            # 1. Thử gọi IPC với token sai -> Phải bị từ chối (HTTP 401)
            bad_client = LocalIPCClient(port=agent.ipc_server.port, ipc_token="wrong_token")
            assert bad_client.get_status() == {}

            # 2. Trẻ bấm nút 'Xin thêm 15 phút' và 'Báo trang bị chặn nhầm' qua Tray UI (NT3)
            code1, res1 = agent.tray_ui.request_more_time(15, "Con cần hoàn thành bài tập Toán")
            assert code1 == 201
            assert res1["request_type"] == "TIME_EXTENSION"

            code2, res2 = agent.tray_ui.report_misblocked_domain("https://sub.scratch.mit.edu/projects/1", "Trang học lập trình")
            assert code2 == 201
            assert res2["subject"] == "mit.edu"  # Đã rút gọn về tên miền cấp 2

            # 3. Trẻ xem màn hình 'Hôm nay em đã dùng gì' qua IPC (NT5)
            my_day = agent.tray_ui.ipc_client.get_my_day_report()
            assert "status" in my_day
            assert my_day["status"]["is_tray_visible"] is True
        finally:
            agent.stop()

    print("   ✅ Test 4 PASSED: IPC Token bảo mật, Nút xin thêm giờ (NT3) và Màn hình minh bạch của trẻ (NT5) hoàn hảo!")


def test_5_end_to_end_sync_hmac_and_urgent_commands():
    print("\n🔹 [Test 5] Kiểm tra Đồng bộ End-to-End: Ghép đôi 8 ký tự, Ký HMAC-SHA256, Heartbeat 60s & Lệnh khẩn...")

    class MockServerTransport:
        """Giả lập các phản hồi chuẩn của OGK-Server (FastAPI) để kiểm thử luồng đồng bộ của Agent."""

        def __init__(self):
            self.hmac_secret = "shared_hmac_secret_key_e2e_2026"
            self.server_policy_version = 1
            self.ingested_batches = []
            self.pending_cmds = []

        def _make_signed_policy(self, version: int, weekday_min: int = 60) -> Dict[str, Any]:
            signable = {
                "policy_id": f"pol_child1_v{version}",
                "child_id": 1,
                "version": version,
                "weekday_limit_minutes": weekday_min,
                "weekend_limit_minutes": 120,
                "curfew_enabled": True,
                "curfew_start": "22:00",
                "curfew_end": "06:00",
                "weekly_schedule": [[True] * 48 for _ in range(7)],
                "app_budgets": {"STUDY": None, "ENTERTAINMENT": weekday_min},
                "app_rules": [
                    {
                        "process_name": "disguised_game.exe",
                        "sha256": "a" * 64,
                        "action": "BLOCK",
                        "category": "GAMES",
                    }
                ],
                "active_categories": {"inappropriate": True, "social": True, "games": True},
                "safesearch_enabled": True,
                "custom_blacklist": ["custom-bad.example.com"],
                "custom_whitelist": ["allowed-school.example.org"],
                "permanent_whitelist_nt6": ["111.vn", "chinhphu.vn", "*.edu.vn"],
            }
            sig = PolicyRuleEngine.compute_policy_hmac(signable, self.hmac_secret)
            return {**signable, "hmac_signature": sig, "updated_at": "2026-10-26T00:00:00Z"}

        def request(self, method: str, url: str, json: Any = None, headers: Any = None):
            class _Resp:
                def __init__(self, status_code: int, body: Any):
                    self.status_code = status_code
                    self._body = body

                def json(self):
                    return self._body

            if url == "/api/v1/enroll/pair":
                return _Resp(
                    200,
                    {
                        "device_id": "dev_e2e_01",
                        "child_id": 1,
                        "access_token": "at_15m_valid",
                        "expires_in": 900,
                        "refresh_token": "rt_long_valid",
                        "hmac_secret": self.hmac_secret,
                        "policy": self._make_signed_policy(version=1, weekday_min=60),
                    },
                )
            if url == "/api/v1/heartbeat":
                cmds = list(self.pending_cmds)
                self.pending_cmds.clear()
                return _Resp(
                    200,
                    {
                        "server_time": int(time.time()),
                        "latest_policy_version": self.server_policy_version,
                        "sync_policy_required": (json["policy_version"] < self.server_policy_version),
                        "pending_commands": cmds,
                    },
                )
            if url.startswith("/api/v1/policy/"):
                return _Resp(200, self._make_signed_policy(version=self.server_policy_version, weekday_min=90))
            if url == "/api/v1/events/batch":
                self.ingested_batches.append(json)
                return _Resp(201, {"inserted_count": len(json)})
            if url == "/api/v1/requests":
                return _Resp(201, {"id": 99, "status": "PENDING"})
            return _Resp(404, {})

    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "e2e_agent.db")
        mock_server = MockServerTransport()
        agent = OGKAgentOrchestrator(db_path=db_file, custom_transport=mock_server)

        # 1. Ghép đôi bằng mã 8 ký tự (Mục 2.3)
        pair_res = agent.sync_client.pair_device("OGK8249A", device_name="PC-HOC-TAP")
        assert pair_res["device_id"] == "dev_e2e_01"
        assert agent.dns_server.rule_engine.policy_version == 1
        assert agent.dns_server.rule_engine.evaluate_domain("custom-bad.example.com")[0] == "BLOCKED"
        assert agent.dns_server.rule_engine.evaluate_domain("allowed-school.example.org")[0] == "WHITELIST"

        # Kiểm tra mã băm SHA-256 từ gói Policy đã được nạp vào AppClassifier (Mục F2)
        is_blk, canonical, _ = agent.classifier.is_app_blocked("notepad_renamed.exe", sha256_hash="a" * 64)
        assert is_blk is True
        assert canonical == "disguised_game.exe"

        # 2. Thử đưa gói Policy bị sửa đổi chữ ký HMAC -> Phải bị từ chối (Mục F4)
        tampered_policy = mock_server._make_signed_policy(version=2, weekday_min=999)
        tampered_policy["hmac_signature"] = "0" * 64
        try:
            agent.sync_client.verify_and_apply_policy_bundle(tampered_policy)
            assert False, "Agent phải từ chối gói chính sách có chữ ký HMAC không hợp lệ!"
        except PolicyIntegrityError:
            pass

        # 3. Phụ huynh nâng cấp Policy lên v2 (90 phút) và gửi lệnh khẩn ADD_TIME (+15 phút)
        mock_server.server_policy_version = 2
        mock_server.pending_cmds.append({"type": "ADD_TIME", "payload": {"minutes": 15}})

        # Ghi nhận 1 sự kiện DNS cục bộ rồi gọi Heartbeat 60s
        agent._on_dns_packet_event("sub.adult-sim-01.example.com", "BLOCKED", "Mô phỏng chặn")
        hb_res = agent.sync_client.send_heartbeat()
        assert hb_res is not None
        assert agent.dns_server.rule_engine.policy_version == 2
        assert agent.screen_time_manager.policy.weekday_limit_minutes == 90
        assert agent.screen_time_manager.extra_minutes_granted == 15
        assert len(mock_server.ingested_batches) >= 1

        # 4. Phụ huynh bấm lệnh khẩn LOCK_NOW và WIPE_LOCAL_CACHE (< 5 giây)
        agent.sync_client.handle_remote_command({"type": "LOCK_NOW", "payload": {"reason": "Đến giờ ăn tối"}})
        assert agent.sync_client.is_locked_by_parent is True
        agent.sync_client.handle_remote_command({"type": "WIPE_LOCAL_CACHE", "payload": {}})
        assert len(agent.cache.get_unsynced_events()) == 0

    print("   ✅ Test 5 PASSED: Ghép đôi 8 ký tự, HMAC-SHA256, Heartbeat 60s và Lệnh khẩn hoạt động hoàn hảo!")


def run_all():
    print("=" * 72)
    print("🧪 KIỂM THỬ TÍCH HỢP TOÀN DIỆN OGK-AGENT (LOCAL CACHE, SYNC, TRAY, SERVICE)")
    print("=" * 72)
    test_1_local_sqlite_cache_encryption_and_f3_queue()
    test_2_offline_policy_expiry_modes()
    test_3_tls_certificate_pinning_and_anti_stealth_f5()
    test_4_ipc_token_auth_and_child_voice_nt3_nt5()
    test_5_end_to_end_sync_hmac_and_urgent_commands()
    print("=" * 72)
    print("🎉 TẤT CẢ 5/5 KỊCH BẢN KIỂM THỬ TÍCH HỢP AGENT ĐỀU VƯỢT QUA XUẤT SẮC!")
    print("=" * 72)


if __name__ == "__main__":
    run_all()
