"""
Module: agent/sync_client.py
Mục đích: Giao thức kết nối và đồng bộ hai chiều giữa OGK-Agent (máy của trẻ) và OGK-Server (FastAPI).
Tuân thủ nghiêm ngặt đặc tả đồ án (Mục 2.3, F1, F2, F3, F4, F5, NT3, NT4, NT5):
1. Ghép đôi thiết bị bằng mã 8 ký tự (Enrollment) kèm device_fingerprint (Mục 2.3).
2. Định danh thiết bị bằng Access Token (hạn 15 phút) + Refresh Token tự động làm mới (Mục F5).
3. Kênh truyền TLS 1.2+ kèm Ghim chứng chỉ (Certificate Pinning - SHA-256 fingerprint) từ chối kết nối khi lệch (Mục F5).
4. Nhịp tim (Heartbeat) 60 giây: báo cáo thời lượng đã dùng, đối chiếu policy_version và nhận lệnh chờ (Mục 2.3 & F4).
5. Kiểm tra chữ ký toàn vẹn HMAC-SHA256 và chống hạ cấp phiên bản (Anti-Rollback) trước khi áp dụng Policy (Mục F4).
6. Đồng bộ lô sự kiện 7 trường F3 kèm khóa chống trùng (idempotency_key) sau khi có mạng lại (Mục 2.3 & F3).
7. Lắng nghe WebSocket nhận lệnh khẩn (LOCK_NOW, UNLOCK, ADD_TIME, SYNC_POLICY, WIPE_LOCAL_CACHE) độ trễ < 5 giây (Mục F4).
"""

import hashlib
import hmac
import http.client
import json
import logging
import os
import platform
import socket
import ssl
import sys
import threading
import time
import uuid
from collections import deque
from urllib.parse import urlparse
from typing import Any, Callable, Deque, Dict, List, Optional, Set, Tuple

logger = logging.getLogger("ogk.agent.sync")

_AGENT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _AGENT_ROOT not in sys.path:
    sys.path.insert(0, _AGENT_ROOT)

try:
    from ..local_cache import LocalAgentCache
    from ..dns_proxy.rules import PolicyRuleEngine
    from ..process_monitor.models import AppCategory, ScreenTimePolicy
    from ..process_monitor.manager import ScreenTimeManager
except ImportError:
    from local_cache import LocalAgentCache
    from dns_proxy.rules import PolicyRuleEngine
    from process_monitor.models import AppCategory, ScreenTimePolicy
    from process_monitor.manager import ScreenTimeManager

try:
    from .ws_client import DeviceWebSocketClient
except ImportError:
    from sync_client.ws_client import DeviceWebSocketClient


class CertificatePinningError(ssl.SSLError):
    """Ngoại lệ bắn ra khi chứng chỉ TLS của máy chủ không khớp với mã băm SHA-256 đã ghim (Mục F5)."""


class PolicyIntegrityError(ValueError):
    """Ngoại lệ bắn ra khi gói chính sách bị sửa đổi (sai chữ ký HMAC-SHA256) hoặc bị hạ cấp phiên bản (Mục F4)."""


def get_hardware_fingerprint() -> str:
    """Tạo mã định danh phần cứng duy nhất (device_fingerprint) của máy tính để gửi lúc ghép đôi (Mục 2.3)."""
    raw_info = f"{platform.node()}|{platform.machine()}|{platform.processor()}|{uuid.getnode()}"
    return "fp_" + hashlib.sha256(raw_info.encode("utf-8")).hexdigest()[:32]


def compute_cert_sha256(der_cert_bytes: bytes) -> str:
    """Tính mã băm SHA-256 (hex viết thường) của chứng chỉ X.509 dạng DER."""
    if not der_cert_bytes:
        return ""
    return hashlib.sha256(der_cert_bytes).hexdigest().lower()


def verify_certificate_pin(der_cert_bytes: bytes, expected_sha256_pin: str) -> bool:
    """
    Kiểm tra chứng chỉ máy chủ khớp với mã băm SHA-256 đã ghim (Certificate Pinning - Mục F5 BẮT BUỘC):
    'Kênh truyền: TLS 1.2+ (có thể dùng CA tự ký trong môi trường phòng lab);
     agent ghim chứng chỉ (certificate pinning) và từ chối kết nối khi không khớp.'
    """
    clean_expected = (expected_sha256_pin or "").replace(":", "").strip().lower()
    if not clean_expected:
        return True
    actual = compute_cert_sha256(der_cert_bytes)
    if not actual or not hmac.compare_digest(actual, clean_expected):
        raise CertificatePinningError(
            f"Từ chối kết nối TLS (Certificate Pinning Mismatch): "
            f"Kỳ vọng SHA-256={clean_expected}, nhưng nhận được={actual}."
        )
    return True


def build_tls12_ssl_context(
    ca_file: Optional[str] = None,
    allow_self_signed_lab: bool = False,
    pinned: bool = False,
) -> ssl.SSLContext:
    """
    SSLContext tối thiểu TLS 1.2 (F5). MẶC ĐỊNH BẬT xác thực chứng chỉ (AG-16):
    - có `ca_file` (CA tự ký của phòng lab): xác thực đầy đủ chuỗi + tên máy chủ theo CA đó;
    - `pinned=True` (đã ghim SHA-256): bỏ xác thực chuỗi CA, thay bằng so khớp vân tay chứng chỉ NGAY TRÊN
      kết nối đang dùng (xem PinnedHTTPSConnection / _open_tls_socket) - MITM không có đúng chứng chỉ thì bị từ chối;
    - `allow_self_signed_lab=True` hoặc biến môi trường OGK_ALLOW_INSECURE_LAB=1: tắt xác thực (CHỈ để thử nghiệm);
    - còn lại: dùng kho CA của hệ điều hành.
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    if ca_file and os.path.exists(ca_file):
        ctx.load_verify_locations(cafile=ca_file)
    elif pinned:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    elif allow_self_signed_lab or os.getenv("OGK_ALLOW_INSECURE_LAB", "") == "1":
        logger.warning("TẮT xác thực chứng chỉ TLS (OGK_ALLOW_INSECURE_LAB) - chỉ dùng trong phòng lab!")
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    else:
        ctx.load_default_certs()
    return ctx


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS kiểm tra vân tay chứng chỉ ngay sau bắt tay TLS và TRƯỚC KHI gửi bất kỳ byte yêu cầu nào."""

    def __init__(self, host, port=None, expected_pin: str = "", **kwargs):
        super().__init__(host, port, **kwargs)
        self.expected_pin = expected_pin

    def connect(self):
        super().connect()
        if self.expected_pin:
            try:
                verify_certificate_pin(self.sock.getpeercert(binary_form=True) or b"", self.expected_pin)
            except CertificatePinningError:
                self.close()
                raise


class AgentSyncClient:
    """
    Quản lý toàn bộ giao tiếp giữa OGK-Agent và OGK-Server:
    - Hỗ trợ cả kết nối mạng HTTP/HTTPS thực tế (với TLS 1.2+ & Certificate Pinning)
      lẫn `custom_transport` (như FastAPI TestClient) phục vụ kiểm thử tích hợp tự động.
    """

    SIGNABLE_POLICY_KEYS = [
        "policy_id",
        "child_id",
        "version",
        "weekday_limit_minutes",
        "weekend_limit_minutes",
        "curfew_enabled",
        "curfew_start",
        "curfew_end",
        "weekly_schedule",
        "app_budgets",
        "app_rules",
        "active_categories",
        "safesearch_enabled",
        "custom_blacklist",
        "custom_whitelist",
        "permanent_whitelist_nt6",
    ]
    # Trường chính sách MỚI (NC-1, NC-4). Backend luôn ký chúng khi có; agent đưa vào phần ký NẾU gói chứa chúng,
    # nên chính sách của backend cũ (thiếu trường) vẫn xác thực được và backend mới cũng không làm hỏng chữ ký.
    OPTIONAL_SIGNABLE_POLICY_KEYS = [
        "offline_weekday_limit_minutes",
        "offline_weekend_limit_minutes",
        "break_reminder_minutes",
        "break_length_minutes",
    ]

    def __init__(
        self,
        server_url: str = "http://127.0.0.1:8000",
        cache: Optional[LocalAgentCache] = None,
        rule_engine: Optional[PolicyRuleEngine] = None,
        screen_time_manager: Optional[ScreenTimeManager] = None,
        pinned_cert_sha256: Optional[str] = None,
        heartbeat_interval_sec: int = 60,
        custom_transport: Optional[Any] = None,
        on_urgent_command: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        on_paired: Optional[Callable[[str, int], None]] = None,
        enable_websocket: bool = True,
        pre_flush_hook: Optional[Callable[[], Any]] = None,
        on_heartbeat_ok: Optional[Callable[[], None]] = None,
        ca_file: Optional[str] = None,
    ):
        self.server_url = server_url.rstrip("/")
        self.on_paired = on_paired
        self.pre_flush_hook = pre_flush_hook      # xả hàng đợi ghi nền trước khi đẩy lô lên server
        self.on_heartbeat_ok = on_heartbeat_ok    # được gọi mỗi khi heartbeat thành công
        self.enable_websocket = enable_websocket
        self.cache = cache or LocalAgentCache()
        self.rule_engine = rule_engine or PolicyRuleEngine()
        self.screen_time_manager = screen_time_manager
        self.pinned_cert_sha256 = (
            pinned_cert_sha256 or os.getenv("OGK_PINNED_CERT_SHA256", "").strip()
        )
        self.ca_file = ca_file or os.getenv("OGK_CA_FILE", "").strip() or None
        self.heartbeat_interval_sec = heartbeat_interval_sec
        self.custom_transport = custom_transport
        self.on_urgent_command = on_urgent_command

        self.is_locked_by_parent: bool = False
        self.lock_reason: str = ""
        self._running = False
        self._request_flush_lock = threading.Lock()  # tránh hai luồng cùng gửi một yêu cầu của trẻ
        self._extras_lock = threading.Lock()         # tránh hai luồng cùng đồng bộ nhắc nhở / nhiệm vụ
        self.focus_session: Optional[Any] = None     # NC-6: do orchestrator gán (features.FocusSession)
        self._hb_thread: Optional[threading.Thread] = None

        # Chống xử lý trùng một lệnh khẩn (có thể đến cả qua WebSocket lẫn heartbeat)
        self._seen_command_ids: Set[str] = set()
        self._seen_command_order: Deque[str] = deque(maxlen=200)

        # Kênh lệnh khẩn thời gian thực (< 5 giây). Không dùng với custom_transport (kiểm thử).
        self._ws_client: Optional[DeviceWebSocketClient] = None
        if self.enable_websocket and self.custom_transport is None:
            self._ws_client = DeviceWebSocketClient(
                server_url=self.server_url,
                get_credentials=self.cache.load_device_credentials,
                get_token=self._current_access_token,
                on_message=self.handle_remote_command,
                socket_factory=self._open_tls_socket if self.server_url.lower().startswith("https://") else None,
            )

        # Khôi phục chính sách từ bộ đệm SQLite khi khởi động (Offline-first - Mục 2.3)
        self._restore_cached_policy_on_startup()

    def _restore_cached_policy_on_startup(self) -> None:
        cached = self.cache.load_cached_policy()
        creds = self.cache.load_device_credentials()
        if cached and creds:
            try:
                self._apply_verified_policy_to_engines(cached)
            except Exception:
                pass

    # --------------------------------------------------------------------------
    # 1. TẦNG TRUYỀN TẢI HTTP/HTTPS CÓ KIỂM TRA CERTIFICATE PINNING (MỤC F5)
    # --------------------------------------------------------------------------
    def _open_tls_socket(self, host: str, port: int) -> ssl.SSLSocket:
        """Mở socket TLS đã xác thực (CA/hệ điều hành) và đã so khớp vân tay chứng chỉ - dùng cho WebSocket (wss)."""
        ctx = build_tls12_ssl_context(ca_file=self.ca_file, pinned=bool(self.pinned_cert_sha256))
        raw = socket.create_connection((host, port), timeout=8.0)
        try:
            tls = ctx.wrap_socket(raw, server_hostname=host)
            if self.pinned_cert_sha256:
                verify_certificate_pin(tls.getpeercert(binary_form=True) or b"", self.pinned_cert_sha256)
            return tls
        except Exception:
            raw.close()
            raise

    def _http_roundtrip(self, method: str, url: str, body: Optional[bytes], headers: Dict[str, str]) -> Tuple[int, str]:
        """Một request HTTP/HTTPS. Với HTTPS: TLS >= 1.2, xác thực chứng chỉ và ghim vân tay TRÊN CHÍNH kết nối này."""
        parsed = urlparse(url)
        is_https = parsed.scheme.lower() == "https"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if is_https else 80)
        target = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
        if is_https:
            ctx = build_tls12_ssl_context(ca_file=self.ca_file, pinned=bool(self.pinned_cert_sha256))
            conn: http.client.HTTPConnection = PinnedHTTPSConnection(
                host, port, expected_pin=self.pinned_cert_sha256, timeout=8.0, context=ctx
            )
        else:
            conn = http.client.HTTPConnection(host, port, timeout=8.0)
        try:
            conn.request(method, target, body=body, headers=headers)
            resp = conn.getresponse()
            return resp.status, resp.read().decode("utf-8", errors="ignore")
        finally:
            conn.close()

    def _request_json(
        self,
        method: str,
        path: str,
        payload: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Any]:
        req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if headers:
            req_headers.update(headers)

        # Nếu dùng TestClient trong kiểm thử tích hợp
        if self.custom_transport is not None:
            resp = self.custom_transport.request(
                method=method.upper(),
                url=path,
                json=payload,
                headers=req_headers,
            )
            try:
                return (resp.status_code, resp.json())
            except Exception:
                return (resp.status_code, {})

        url = f"{self.server_url}{path}"
        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
        try:
            status, text = self._http_roundtrip(method.upper(), url, body_bytes, req_headers)
        except CertificatePinningError:
            raise
        except Exception as e:
            return (0, {"detail": str(e)})
        try:
            return (status, json.loads(text) if text else {})
        except ValueError:
            return (status, {"detail": text})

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
        return None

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

    # --------------------------------------------------------------------------
    # 3. XÁC THỰC TOÀN VẸN CHÍNH SÁCH HMAC-SHA256 & ÁP DỤNG (MỤC F1, F2, F4)
    # --------------------------------------------------------------------------
    @classmethod
    def extract_signable_policy_dict(cls, policy_bundle: Dict[str, Any]) -> Dict[str, Any]:
        """Trích xuất đúng các trường cấu hình dùng để ký HMAC-SHA256 (khớp 100% với Server `policy.py`)."""
        if all(k in policy_bundle for k in cls.SIGNABLE_POLICY_KEYS):
            signable = {k: policy_bundle[k] for k in cls.SIGNABLE_POLICY_KEYS}
            for k in cls.OPTIONAL_SIGNABLE_POLICY_KEYS:
                if k in policy_bundle:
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
        if "active_categories" in signable_policy and isinstance(signable_policy["active_categories"], dict):
            self.rule_engine.active_categories.update(signable_policy["active_categories"])
        if "custom_blacklist" in signable_policy:
            self.rule_engine.custom_blacklist = list(signable_policy["custom_blacklist"])
        if "custom_whitelist" in signable_policy:
            self.rule_engine.custom_whitelist = list(signable_policy["custom_whitelist"])

        # 2. Cập nhật ScreenTimeManager & AppClassifier (SHA-256 app_rules)
        if self.screen_time_manager is not None:
            pol: ScreenTimePolicy = self.screen_time_manager.policy
            pol.policy_id = policy_id
            pol.policy_version = version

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

            # Cập nhật danh sách kiểm soát ứng dụng kèm mã băm SHA-256 (Mục F2 BẮT BUỘC)
            classifier = getattr(self.screen_time_manager.tracker, "classifier", None)
            if classifier is not None and "app_rules" in signable_policy:
                for rule in signable_policy.get("app_rules", []):
                    pname = str(rule.get("process_name", "")).lower().strip()
                    sha256_hex = str(rule.get("sha256", "")).lower().strip()
                    action = str(rule.get("action", "BLOCK")).upper()
                    cat_str = str(rule.get("category", "GAMES")).upper()
                    cat_enum = AppCategory.__members__.get(cat_str, AppCategory.ENTERTAINMENT)
                    is_blk = action == "BLOCK"
                    if sha256_hex and len(sha256_hex) == 64:
                        classifier.register_app_hash(sha256_hex, pname or "app.exe", cat_enum, is_blocked=is_blk)
                    if is_blk and pname:
                        classifier.add_blocked_app(pname, sha256_hex or None)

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

    # --------------------------------------------------------------------------
    # 4. NHỊP TIM 60 GIÂY, ĐỒNG BỘ SỰ KIỆN LÔ & LỆNH KHẨN CẤP (MỤC 2.3, F3, F4)
    # --------------------------------------------------------------------------
    def send_heartbeat(self) -> Optional[Dict[str, Any]]:
        """
        Gửi nhịp tim định kỳ mỗi 60 giây lên `/api/v1/heartbeat` (Mục 2.3):
        - Báo cáo thời lượng đã dùng và `policy_version` hiện tại.
        - Nếu `sync_policy_required == True` -> tự động tải và xác thực Policy mới nhất.
        - Thực thi toàn bộ các lệnh chờ trong `pending_commands`.
        - Đồng thời đẩy các sự kiện ngoại tuyến trong hàng đợi SQLite lên Server.
        """
        creds = self.cache.load_device_credentials()
        if not creds:
            return None

        ent_sec = int(self.screen_time_manager.entertainment_seconds_used) if self.screen_time_manager else 0
        study_sec = int(self.screen_time_manager.study_seconds_used) if self.screen_time_manager else 0

        status_code, data = self._request_json(
            "POST",
            "/api/v1/heartbeat",
            payload={
                "device_id": creds["device_id"],
                "policy_version": self.rule_engine.policy_version,
                "entertainment_used_sec": ent_sec,
                "study_used_sec": study_sec,
            },
            headers=self.get_valid_auth_headers(),
        )
        if status_code != 200 or not isinstance(data, dict):
            return None

        # Liên lạc thành công: cập nhật mốc "lần cuối kết nối" và báo cho orchestrator (AG-12)
        self.cache.touch_last_synced()
        if self.on_heartbeat_ok is not None:
            try:
                self.on_heartbeat_ok()
            except Exception:
                logger.exception("on_heartbeat_ok thất bại")

        if data.get("sync_policy_required"):
            self.fetch_and_apply_latest_policy()
            self.fetch_and_cache_audit_logs()

        for cmd in data.get("pending_commands", []):
            self.handle_remote_command(cmd)

        # Đồng bộ hàng đợi sự kiện ngoại tuyến và yêu cầu của trẻ
        self.flush_offline_events()
        self.flush_offline_requests()
        self.sync_extras()
        return data

    def flush_offline_events(self, batch_size: int = 200, max_batches: int = 50) -> int:
        """
        Đồng bộ các sự kiện chuẩn 7 trường F3 từ bộ đệm SQLite lên `/api/v1/events/batch` (Mục 2.3 & F3).
        Đẩy LẶP từng lô (tối đa 500 sự kiện/lô theo hợp đồng giao thức) cho đến khi hết hàng đợi hoặc gặp lỗi,
        để hàng đợi không phình mãi. `idempotency_key` đảm bảo không bao giờ bị đếm trùng.
        """
        if not self.cache.load_device_credentials():
            return 0
        if self.pre_flush_hook is not None:
            try:
                self.pre_flush_hook()
            except Exception:
                logger.exception("pre_flush_hook thất bại")
        batch_size = max(1, min(int(batch_size), 500))
        total_synced = 0
        for _ in range(max_batches):
            unsynced = self.cache.get_unsynced_events(limit=batch_size)
            if not unsynced:
                break
            status_code, _ = self._request_json(
                "POST",
                "/api/v1/events/batch",
                payload=unsynced,
                headers=self.get_valid_auth_headers(),
            )
            if status_code not in (200, 201):
                break
            keys = [item["idempotency_key"] for item in unsynced]
            total_synced += self.cache.mark_events_synced(keys)
        return total_synced

    def submit_child_unlock_request(
        self, request_type: str, subject: str, reason: str, background: bool = False
    ) -> Dict[str, Any]:
        """
        Trẻ bấm nút 'Xin thêm giờ' (`TIME_EXTENSION`) hoặc 'Con nghĩ trang này bị chặn nhầm' (`UNBLOCK_DOMAIN`) (NT3).
        Luôn ghi hàng đợi cục bộ TRƯỚC. Nếu có mạng thì gửi tới `/api/v1/requests`; mất mạng thì để gửi sau.
        `background=True`: việc gửi lên server chạy ở luồng nền để nút bấm trả về ngay (mạng chập chờn có thể
        chờ vài giây mỗi lần gọi); heartbeat 60 giây sẽ thử lại nếu lần này thất bại.
        """
        queued = self.cache.enqueue_unlock_request(request_type=request_type, subject=subject, reason=reason)
        # Ghi nhận sự kiện unlock_request vào hàng đợi F3
        self.cache.enqueue_f3_event(
            event_type="unlock_request",
            subject=queued["subject"],
            duration_sec=0,
            policy_id=self.rule_engine.policy_id,
        )
        if background:
            def _push() -> None:
                try:
                    self.flush_offline_requests()
                    self.flush_offline_events()
                except Exception:
                    logger.exception("Gửi yêu cầu của trẻ ở luồng nền thất bại (sẽ thử lại ở heartbeat)")

            threading.Thread(target=_push, name="ogk-child-request", daemon=True).start()
        else:
            self.flush_offline_requests()
            self.flush_offline_events()
        return queued

    def flush_offline_requests(self) -> int:
        if not self.cache.load_device_credentials():
            return 0
        with self._request_flush_lock:
            return self._flush_offline_requests_locked()

    def _flush_offline_requests_locked(self) -> int:
        unsynced = self.cache.get_unsynced_requests()
        synced_count = 0
        for req in unsynced:
            status_code, resp = self._request_json(
                "POST",
                "/api/v1/requests",
                payload={
                    "device_id": req["device_id"],
                    "child_id": req["child_id"],
                    "request_type": req["request_type"],
                    "subject": req["subject"],
                    "reason": req["reason"],
                },
                headers=self.get_valid_auth_headers(),
            )
            if status_code in (200, 201):
                server_id = resp.get("id") if isinstance(resp, dict) else None
                self.cache.mark_request_synced(req["id"], int(server_id) if isinstance(server_id, int) else None)
                synced_count += 1
        return synced_count

    # --------------------------------------------------------------------------
    # NC-4 / NC-7: nhắc nhở của phụ huynh + nhiệm vụ thưởng giờ
    # --------------------------------------------------------------------------
    @staticmethod
    def _extract_items(data: Any) -> Optional[List[Dict[str, Any]]]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data["items"]
        return None

    def fetch_and_cache_reminders(self) -> bool:
        """GET /api/v1/device/reminders -> bộ đệm. Server cũ chưa có endpoint (404) thì bỏ qua êm."""
        if not self.cache.load_device_credentials():
            return False
        status_code, data = self._request_json("GET", "/api/v1/device/reminders", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        if items is None:
            return False
        self.cache.sync_parent_reminders(items)
        return True

    def fetch_and_cache_tasks(self) -> bool:
        if not self.cache.load_device_credentials():
            return False
        status_code, data = self._request_json("GET", "/api/v1/device/tasks", headers=self.get_valid_auth_headers())
        items = self._extract_items(data) if status_code == 200 else None
        if items is None:
            return False
        self.cache.replace_tasks(items)
        return True

    def flush_task_claims(self) -> int:
        """Gửi các lần trẻ báo 'Con đã xong' chưa tới server (ngoại tuyến hoặc gửi nền thất bại)."""
        if not self.cache.load_device_credentials():
            return 0
        sent = 0
        for claim in self.cache.get_pending_task_claims():
            status_code, _ = self._request_json(
                "POST",
                f"/api/v1/device/tasks/{int(claim['id'])}/claim",
                payload={"note": claim.get("note", "")},
                headers=self.get_valid_auth_headers(),
            )
            # 409: server đã ghi nhận trước đó -> coi như đã gửi (không gửi lặp)
            if status_code in (200, 201, 409):
                self.cache.mark_task_claim_synced(int(claim["id"]))
                sent += 1
        return sent

    def sync_extras(self) -> None:
        """Đồng bộ nhắc nhở + nhiệm vụ mỗi heartbeat. Lỗi ở đây không được làm hỏng heartbeat."""
        if not self._extras_lock.acquire(blocking=False):
            return
        try:
            self.fetch_and_cache_reminders()
            self.flush_task_claims()
            self.fetch_and_cache_tasks()
        except Exception:
            logger.exception("Đồng bộ nhắc nhở/nhiệm vụ thất bại (sẽ thử lại ở heartbeat sau)")
        finally:
            self._extras_lock.release()

    def claim_task_in_background(self) -> None:
        threading.Thread(
            target=lambda: self._safe(self.flush_task_claims), name="ogk-task-claim", daemon=True
        ).start()

    @staticmethod
    def _safe(fn: Any) -> None:
        try:
            fn()
        except Exception:
            logger.exception("Tác vụ nền thất bại")

    def handle_remote_command(self, command_msg: Dict[str, Any]) -> None:
        """
        Thực thi tức thì các lệnh khẩn cấp nhận qua WebSocket hoặc Heartbeat (< 5 giây - Mục 2.3, F3, F4):
        - `LOCK_NOW`        : Khóa/hạn chế ngay lập tức kèm lý do của phụ huynh (NT4).
        - `UNLOCK`          : Mở khóa máy tính.
        - `ADD_TIME`        : Cộng thêm số phút giải trí (`minutes`) cho trẻ.
        - `SYNC_POLICY`     : Tải và xác thực chữ ký HMAC-SHA256 gói chính sách mới.
        - `WIPE_LOCAL_CACHE`: Xóa toàn bộ dữ liệu sự kiện trong bộ đệm SQLite của Agent (Mục F3 BẮT BUỘC).
        """
        # Bỏ qua lệnh đã xử lý (cùng command_id có thể đến cả qua WebSocket lẫn heartbeat)
        command_id = command_msg.get("command_id")
        if command_id:
            command_id = str(command_id)
            if command_id in self._seen_command_ids:
                return
            if len(self._seen_command_order) == self._seen_command_order.maxlen:
                self._seen_command_ids.discard(self._seen_command_order[0])
            self._seen_command_ids.add(command_id)
            self._seen_command_order.append(command_id)

        cmd_type = str(command_msg.get("type", "")).upper()
        payload = command_msg.get("payload") or {}

        if cmd_type == "LOCK_NOW":
            self.is_locked_by_parent = True
            self.lock_reason = str(payload.get("reason", "Phụ huynh tạm khóa máy từ xa."))
            self.cache.enqueue_f3_event(
                event_type="locked",
                subject="remote_lock_now",
                duration_sec=0,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "UNLOCK":
            self.is_locked_by_parent = False
            self.lock_reason = ""
            self.cache.enqueue_f3_event(
                event_type="override_granted",
                subject="remote_unlock",
                duration_sec=0,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "ADD_TIME":
            minutes = int(payload.get("minutes", 15))
            if self.screen_time_manager is not None:
                self.screen_time_manager.grant_extension(minutes)
            self.is_locked_by_parent = False
            # NT3: phụ huynh duyệt yêu cầu xin giờ -> cập nhật lịch sử yêu cầu của trẻ
            req_id = payload.get("request_id")
            if isinstance(req_id, int):
                self.cache.resolve_request("APPROVED", str(payload.get("parent_note") or ""), server_id=req_id)
            # NC-7: duyệt nhiệm vụ -> thưởng giờ (đã cộng ở trên) và cập nhật trạng thái nhiệm vụ
            task_id = payload.get("task_id")
            if isinstance(task_id, int) and not isinstance(task_id, bool):
                self.cache.resolve_task(task_id, "APPROVED", str(payload.get("parent_note") or ""))
            self.cache.enqueue_f3_event(
                event_type="override_granted",
                subject=f"+{minutes}m",
                duration_sec=minutes * 60,
                policy_id=self.rule_engine.policy_id,
            )

        elif cmd_type == "SYNC_REMINDERS":
            self.fetch_and_cache_reminders()

        elif cmd_type == "SYNC_TASKS":
            self.fetch_and_cache_tasks()

        elif cmd_type == "FOCUS_START":
            if self.focus_session is not None:
                try:
                    self.focus_session.start(payload.get("minutes", 25), "PARENT", str(payload.get("reason") or ""))
                except (ValueError, PermissionError):
                    logger.warning("Bỏ qua FOCUS_START không hợp lệ: %r", payload)

        elif cmd_type == "FOCUS_STOP":
            if self.focus_session is not None:
                self.focus_session.stop("PARENT")

        elif cmd_type == "REQUEST_REJECTED":
            # NT3: phụ huynh từ chối, kèm lời nhắn -> cập nhật lịch sử yêu cầu của trẻ
            req_id = payload.get("request_id")
            self.cache.resolve_request(
                "REJECTED",
                str(payload.get("parent_note") or ""),
                server_id=req_id if isinstance(req_id, int) else None,
            )

        elif cmd_type == "SYNC_POLICY":
            # Duyệt yêu cầu mở web: server gửi SYNC_POLICY kèm `domain` (không có request_id)
            if str(payload.get("reason", "")) == "UNBLOCK_DOMAIN_APPROVED" and payload.get("domain"):
                self.cache.resolve_request(
                    "APPROVED",
                    str(payload.get("parent_note") or ""),
                    request_type="UNBLOCK_DOMAIN",
                    subject=str(payload["domain"]),
                )
            self.fetch_and_apply_latest_policy()
            self.fetch_and_cache_audit_logs()

        elif cmd_type == "WIPE_LOCAL_CACHE":
            # Mục F3 BẮT BUỘC: Nút 'Xóa toàn bộ dữ liệu của con tôi' xóa đồng thời trên server và bộ đệm agent
            self.cache.wipe_all_activity_data()
            if self.screen_time_manager is not None:
                self.screen_time_manager.telemetry_events.clear()
                self.screen_time_manager.app_usage_seconds.clear()

        if self.on_urgent_command:
            self.on_urgent_command(cmd_type, payload)

    # --------------------------------------------------------------------------
    # 5. VÒNG LẶP ĐỒNG BỘ CHẠY NỀN (HEARTBEAT 60S)
    # --------------------------------------------------------------------------
    def _heartbeat_loop(self) -> None:
        while self._running:
            try:
                self.send_heartbeat()
                self.cache.purge_expired_events_90d()
            except Exception:
                logger.exception("Vòng heartbeat gặp lỗi (sẽ thử lại ở chu kỳ sau)")
            for _ in range(self.heartbeat_interval_sec):
                if not self._running:
                    break
                time.sleep(1.0)

    def start_background_sync(self) -> None:
        if self._running:
            return
        self._running = True
        self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self._hb_thread.start()
        if self._ws_client is not None:
            self._ws_client.start()

    def stop_background_sync(self) -> None:
        self._running = False
        if self._ws_client is not None:
            self._ws_client.stop()
        if self._hb_thread:
            self._hb_thread.join(timeout=2.0)

    @property
    def websocket_connected(self) -> bool:
        return bool(self._ws_client and self._ws_client.connected)
