"""
Module: sync_client/pairing.py
Mục đích: Ghép đôi thiết bị bằng mã 8 ký tự, làm mới token 15 phút, nhận biết thiết bị bị thu hồi (Mục 2.3 và F5).
"""

import logging
import platform
import threading
import time
from typing import Any, Dict, Optional

from sync_client.fingerprint import get_hardware_fingerprint

logger = logging.getLogger("ogk.agent.sync")


class PairingMixin:
    """Nhóm phương thức (xem lớp chính để biết bối cảnh)."""

    # --------------------------------------------------------------------------
    # 2. GHÉP ĐÔI THIẾT BỊ BẰNG MÃ 8 KÝ TỰ & LÀM MỚI TOKEN 15 PHÚT (MỤC 2.3 & F5)
    # --------------------------------------------------------------------------
    def pair_device(self, enrollment_code_8chars: str, device_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Gửi mã ghép đôi 8 ký tự kèm device_fingerprint tới `/api/v1/enroll/pair` (Mục 2.3):
        - Lưu `device_id`, `child_id`, cặp `access_token` (15 phút) + `refresh_token`, và `hmac_secret`
          vào SQLite cục bộ (mã hóa AES-GCM / DPAPI).
        - Xác thực chữ ký HMAC-SHA256 của gói `policy` khởi tạo và áp dụng ngay.
        """
        code_clean = enrollment_code_8chars.strip().upper()
        if len(code_clean) != 8:
            raise ValueError("Mã ghép đôi (Enrollment Code) bắt buộc phải có đúng 8 ký tự (Mục 2.3).")

        dev_name = device_name or platform.node() or "PC-CUA-TRE"
        fingerprint = get_hardware_fingerprint()

        status_code, data = self._request_json(
            "POST",
            "/api/v1/enroll/pair",
            payload={
                "code": code_clean,
                "device_name": dev_name,
                "device_fingerprint": fingerprint,
            },
        )
        if status_code not in (200, 201):
            raise RuntimeError(f"Ghép đôi thiết bị thất bại (HTTP {status_code}): {data}")

        device_id = data["device_id"]
        child_id = int(data["child_id"])
        access_token = data["access_token"]
        refresh_token = data["refresh_token"]
        hmac_secret = data["hmac_secret"]
        expires_in = int(data.get("expires_in", 900))

        self.cache.save_device_credentials(
            device_id=device_id,
            child_id=child_id,
            device_name=dev_name,
            access_token=access_token,
            refresh_token=refresh_token,
            hmac_secret=hmac_secret,
            expires_in=expires_in,
            child_view_token=str(data.get("child_view_token", "")),
        )

        initial_policy = data.get("policy")
        if initial_policy:
            self.verify_and_apply_policy_bundle(initial_policy, hmac_secret=hmac_secret)

        if self.on_paired is not None:
            try:
                self.on_paired(device_id, child_id)
            except Exception:
                logger.exception("on_paired thất bại")

        return data

    def refresh_device_access_token(self) -> Optional[str]:
        """
        Làm mới Access Token (hạn 15 phút) bằng Refresh Token qua `/api/v1/enroll/refresh` (Mục F5).
        """
        creds = self.cache.load_device_credentials()
        if not creds:
            return None

        status_code, data = self._request_json(
            "POST",
            "/api/v1/enroll/refresh",
            payload={
                "device_id": creds["device_id"],
                "refresh_token": creds["refresh_token"],
            },
        )
        if status_code == 200 and "access_token" in data:
            self.cache.save_device_credentials(
                device_id=creds["device_id"],
                child_id=creds["child_id"],
                device_name=creds["device_name"],
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token", creds["refresh_token"]),
                hmac_secret=creds["hmac_secret"],
                expires_in=int(data.get("expires_in", 900)),
                child_view_token=creds.get("child_view_token", ""),
            )
            return data["access_token"]
        if status_code in (403, 404):
            # 403: Phụ huynh đã thu hồi thiết bị. 404: server không còn biết thiết bị này (đã xóa). Cả hai: không thử lại mãi.
            self._mark_revoked()
        return None

    def _mark_revoked(self) -> None:
        """
        Server từ chối thiết bị (đã thu hồi): ngừng heartbeat + WebSocket, báo cho trẻ. Chính sách đã lưu vẫn giữ nguyên
        (thu hồi là quyền của phụ huynh trên server; agent chỉ ngừng đồng bộ). Ghép đôi lại bằng mã mới sẽ gỡ trạng thái này.
        """
        if self.revoked:
            return
        self.revoked = True
        self._running = False
        if self._ws_client is not None:
            # dừng ở luồng riêng: hàm này có thể đang chạy ngay trong luồng WebSocket (không được tự join chính mình)
            threading.Thread(target=self._ws_client.stop, name="ogk-ws-stop", daemon=True).start()
        logger.error("Thiết bị đã bị Phụ huynh thu hồi hoặc không còn trên máy chủ: ngừng đồng bộ.")
        if self.on_revoked is not None:
            try:
                self.on_revoked()
            except Exception:
                logger.exception("on_revoked thất bại")

    def clear_revoked_and_resume(self) -> None:
        """Sau khi ghép đôi lại thành công: bỏ cờ thu hồi và chạy lại đồng bộ."""
        self.revoked = False
        self.start_background_sync()

    def _current_access_token(self) -> str:
        """Access token còn hạn (tự làm mới nếu sắp hết) - dùng cho kết nối WebSocket."""
        header = self.get_valid_auth_headers().get("Authorization", "")
        return header[len("Bearer "):] if header.startswith("Bearer ") else ""

    def get_valid_auth_headers(self) -> Dict[str, str]:
        """Lấy Header Authorization Bearer kèm tự động xoay vòng token nếu sắp hết hạn 15 phút."""
        creds = self.cache.load_device_credentials()
        if not creds:
            return {}
        now_ts = int(time.time())
        token = creds["access_token"]
        if now_ts >= int(creds.get("token_expires_at", 0)) - 30:
            refreshed = self.refresh_device_access_token()
            if refreshed:
                token = refreshed
        return {"Authorization": f"Bearer {token}"}
