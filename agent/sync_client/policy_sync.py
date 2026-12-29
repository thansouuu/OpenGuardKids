"""
Module: sync_client/policy_sync.py
Mục đích: Xác thực toàn vẹn chính sách HMAC-SHA256, chống hạ cấp phiên bản và áp dụng chính sách (F1, F2, F4).
"""

import hmac
from typing import Any, Dict, Optional

from sync_client.errors import PolicyIntegrityError
from dns_proxy.rules import PolicyRuleEngine
from process_monitor.models import ScreenTimePolicy


class PolicyMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # 3. XÁC THỰC TOÀN VẸN CHÍNH SÁCH HMAC-SHA256 & ÁP DỤNG (MỤC F1, F2, F4)
    # --------------------------------------------------------------------------
    @classmethod
    def extract_signable_policy_dict(cls, policy_bundle: Dict[str, Any]) -> Dict[str, Any]:
        """Trích xuất đúng các trường cấu hình dùng để ký HMAC-SHA256 (khớp 100% với Server `policy.py`)."""
        if all(k in policy_bundle for k in cls.SIGNABLE_POLICY_KEYS):
            signable = {k: policy_bundle[k] for k in cls.SIGNABLE_POLICY_KEYS}
            for k in cls.OPTIONAL_SIGNABLE_POLICY_KEYS:
                # block_reasons rỗng/None không nằm trong phần ký của máy chủ
                if k in policy_bundle and not (k == "block_reasons" and not policy_bundle[k]):
                    signable[k] = policy_bundle[k]
            return signable
        # Hỗ trợ cả gói rút gọn trong unit test
        return {
            k: v
            for k, v in policy_bundle.items()
            if k not in ("hmac_signature", "updated_at", "is_offline_expired", "last_synced_ts", "expiry_mode_applied")
        }

    def verify_and_apply_policy_bundle(
        self,
        policy_bundle: Dict[str, Any],
        hmac_secret: Optional[str] = None,
    ) -> bool:
        """
        Kiểm tra chữ ký HMAC-SHA256 và số phiên bản của gói chính sách nhận từ Server (Mục F4 BẮT BUỘC):
        - Từ chối ngay (ném PolicyIntegrityError) nếu chữ ký HMAC không khớp.
        - Từ chối nếu version nhỏ hơn version hiện tại (chống tấn công hạ cấp / rollback).
        - Nếu hợp lệ: Lưu vào SQLite `cached_policy` và cập nhật đồng thời cho DNSProxy + ScreenTimeManager.
        """
        creds = self.cache.load_device_credentials()
        secret = hmac_secret or (creds["hmac_secret"] if creds else "")
        signature = str(policy_bundle.get("hmac_signature", ""))
        if not secret or not signature:
            raise PolicyIntegrityError("Thiếu khóa bí mật HMAC hoặc chữ ký hmac_signature trên gói chính sách.")

        signable = self.extract_signable_policy_dict(policy_bundle)
        expected_sig = PolicyRuleEngine.compute_policy_hmac(signable, secret)
        if not hmac.compare_digest(expected_sig, signature):
            raise PolicyIntegrityError("Chữ ký HMAC-SHA256 không khớp! Gói chính sách đã bị sửa đổi trái phép.")

        new_version = int(signable.get("version", 0))
        if new_version < self.rule_engine.policy_version:
            raise PolicyIntegrityError(
                f"Từ chối chính sách phiên bản cũ (nhận v{new_version} < hiện tại v{self.rule_engine.policy_version})."
            )

        # Lưu bản sao vào SQLite cục bộ
        self.cache.save_cached_policy(signable, signature)
        self._apply_verified_policy_to_engines(signable)
        return True

    def _apply_verified_policy_to_engines(self, signable_policy: Dict[str, Any]) -> None:
        """Đồng bộ thông số chính sách vào cả DNSRuleEngine (F2) và ScreenTimeManager (F1)."""
        version = int(signable_policy.get("version", 1))
        policy_id = str(signable_policy.get("policy_id", f"policy_v{version}"))

        # 1. Cập nhật DNS Rule Engine
        self.rule_engine.policy_version = version
        self.rule_engine.policy_id = policy_id
        if "safesearch_enabled" in signable_policy:
            self.rule_engine.safesearch_enabled = bool(signable_policy["safesearch_enabled"])
        if "active_categories" in signable_policy:
            self.rule_engine.apply_active_categories(signable_policy["active_categories"])
        if "custom_blacklist" in signable_policy:
            self.rule_engine.custom_blacklist = list(signable_policy["custom_blacklist"])
        if "custom_whitelist" in signable_policy:
            self.rule_engine.custom_whitelist = list(signable_policy["custom_whitelist"])
        # Lý do phụ huynh tự viết (máy chủ chỉ gửi khi có, nên thiếu nghĩa là đã xóa hết)
        self.rule_engine.block_reasons = signable_policy.get("block_reasons") or {}

        # 2. Cập nhật ScreenTimeManager & AppClassifier (SHA-256 app_rules)
        if self.screen_time_manager is not None:
            pol: ScreenTimePolicy = self.screen_time_manager.policy
            pol.policy_id = policy_id
            pol.policy_version = version

            def _lock_hours():
                return (pol.curfew_enabled, pol.curfew_start_hour, pol.curfew_start_minute,
                        pol.curfew_end_hour, pol.curfew_end_minute, str(pol.weekly_schedule))

            lock_hours_before = _lock_hours()

            if "weekday_limit_minutes" in signable_policy and signable_policy["weekday_limit_minutes"] is not None:
                pol.weekday_limit_minutes = int(signable_policy["weekday_limit_minutes"])
                pol.daily_entertainment_limit_minutes = int(signable_policy["weekday_limit_minutes"])
            if "weekend_limit_minutes" in signable_policy and signable_policy["weekend_limit_minutes"] is not None:
                pol.weekend_limit_minutes = int(signable_policy["weekend_limit_minutes"])
            if "curfew_enabled" in signable_policy:
                pol.curfew_enabled = bool(signable_policy["curfew_enabled"])
            # NC-4: nhắc nghỉ giải lao (0 = tắt)
            for key in ("break_reminder_minutes", "break_length_minutes"):
                value = signable_policy.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                    setattr(pol, key, int(value))

            # Ngân sách theo nhóm ứng dụng (AG-23): {"STUDY": None, "GAMES": 45}; bỏ qua giá trị không hợp lệ
            if isinstance(signable_policy.get("app_budgets"), dict):
                budgets: Dict[str, Optional[int]] = {}
                for key, value in signable_policy["app_budgets"].items():
                    if value is None:
                        budgets[str(key).upper()] = None
                    elif isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                        budgets[str(key).upper()] = int(value)
                pol.app_budgets = budgets

            if "curfew_start" in signable_policy and isinstance(signable_policy["curfew_start"], str):
                parts = signable_policy["curfew_start"].split(":")
                if len(parts) == 2:
                    pol.curfew_start_hour, pol.curfew_start_minute = int(parts[0]), int(parts[1])
            if "curfew_end" in signable_policy and isinstance(signable_policy["curfew_end"], str):
                parts = signable_policy["curfew_end"].split(":")
                if len(parts) == 2:
                    pol.curfew_end_hour, pol.curfew_end_minute = int(parts[0]), int(parts[1])

            if "weekly_schedule" in signable_policy and isinstance(signable_policy["weekly_schedule"], list):
                pol.weekly_schedule = signable_policy["weekly_schedule"]
            if _lock_hours() != lock_hours_before:
                self.screen_time_manager.cancel_curfew_override()

            # Cập nhật danh sách kiểm soát ứng dụng kèm mã băm SHA-256 (Mục F2 BẮT BUỘC)
            classifier = getattr(self.screen_time_manager.tracker, "classifier", None)
            if classifier is not None and "app_rules" in signable_policy:
                # THAY THẾ (không chỉ thêm): quy tắc phụ huynh đã xóa hoặc đổi sang "cho phép" phải được mở chặn ngay
                classifier.replace_policy_rules(signable_policy.get("app_rules") or [])

    def fetch_and_apply_latest_policy(self) -> bool:
        """Gọi `GET /api/v1/policy/{child_id}`, xác thực chữ ký HMAC-SHA256 và áp dụng chính sách mới nhất."""
        creds = self.cache.load_device_credentials()
        if not creds:
            return False

        headers = self.get_valid_auth_headers()
        status_code, data = self._request_json(
            "GET",
            f"/api/v1/policy/{creds['child_id']}",
            headers=headers,
        )
        if status_code == 200 and isinstance(data, dict) and "hmac_signature" in data:
            return self.verify_and_apply_policy_bundle(data, hmac_secret=creds["hmac_secret"])
        return False

    def fetch_and_cache_audit_logs(self, limit: int = 30) -> int:
        """
        Tải nhật ký thay đổi luật của phụ huynh (`GET /api/v1/audit/{child_id}`) và lưu bản sao cục bộ để trẻ xem
        được cả khi mất mạng (NT5). Trả về số mục đã lưu (0 nếu lỗi / chưa ghép đôi).
        """
        creds = self.cache.load_device_credentials()
        if not creds:
            return 0
        status_code, data = self._request_json(
            "GET",
            f"/api/v1/audit/{creds['child_id']}?page=1&limit={int(limit)}",
            headers=self.get_valid_auth_headers(),
        )
        if status_code != 200 or not isinstance(data, dict):
            return 0
        items = data.get("items") or []
        if items:
            self.cache.save_audit_logs_snapshot(items)
        return len(items)
