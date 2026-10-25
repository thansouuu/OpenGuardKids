# 🛡️ OpenGuard Kids – Backend Server (`OGK-Server`)

> **Tech Stack:** Python 3.11+ · FastAPI · SQLite (WAL Mode) · SQLAlchemy ORM · Pydantic · Argon2id · AES-256-GCM · HMAC-SHA256 · WebSocket

---

## 🚀 Hướng Dẫn Chạy Backend Server

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/backend
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi passlib pyjwt cryptography httpx pytest email-validator
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- **Backend API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI (Test trực tiếp REST API):** `http://127.0.0.1:8000/docs`
- **Chạy Automated Test Suite (Unit & Integration Tests):** `python test_backend.py` *(hoặc `python -m pytest test_backend.py -v`)*
- **Chạy CLI Demo Flow:** `python demo_flow.py`

---

## 📂 Cấu Trúc Thư Mục Backend

```text
backend/
├── main.py           # Điểm khởi chạy FastAPI, cấu hình CORS Middleware, gắn Router & chạy Background Retention Worker (90d)
├── database.py       # Khởi tạo SQLite Engine & SessionLocal, tự động bật PRAGMA journal_mode=WAL & foreign_keys=ON
├── models.py         # Khai báo 8 SQLAlchemy ORM Models (Database Schema)
├── schemas.py        # Khai báo Pydantic Schemas, kiểm tra 7 trường Event F3 & xử lý Second-Level Domain Sanitization
├── security.py       # Xử lý Argon2id Password Hashing, AES-256-GCM Encryption, HMAC-SHA256 Signing, JWT/CSRF & IDOR Guard
├── ws_manager.py     # Quản lý kết nối Real-Time WebSocket & hàng đợi Pending Command Queue (< 5s latency)
├── routers/
│   ├── auth.py       # Xử lý Authentication, Brute-Force Lockout (khóa 15p sau 5 lần sai), Session Cookie & Child Profiles
│   ├── enroll.py     # Sinh One-Time Enrollment Code 8 ký tự (10m TTL), Device Pairing & Token Rotation (15m)
│   ├── policy.py     # Quản lý Policy CRUD, tăng Version, ký HMAC-SHA256 Signature, ghi Audit Log & phát WebSocket Broadcast
│   ├── telemetry.py  # Nhận Heartbeat 60s, xử lý Idempotent Batch Event Ingestion & gửi Urgent WebSocket Commands
│   └── reports.py    # Xử lý Unlock Requests của trẻ, xuất Activity Summary Reports, xem Audit Log & gọi Data Wipe API
├── demo_flow.py      # Kịch bản CLI Demo mô phỏng luồng End-to-End (Parent <-> OGK-Server <-> Agent)
└── test_backend.py   # Bộ Automated Test Suite kiểm thử toàn bộ tính năng Backend
```

---

## ✨ Các Tính Năng Chính Của Backend

### 1. Authentication, Session Security & IDOR Protection (`routers/auth.py` & `security.py`)
- **Đăng ký tài khoản Phụ huynh (`POST /api/v1/auth/register`):** Kiểm tra độ dài mật khẩu ($\ge 10$ ký tự), thực hiện **Password Hashing** bằng **Argon2id**, đồng thời khởi tạo sẵn hồ sơ `Child` mặc định kèm mã `child_view_token` (chế độ **Read-Only**).
- **Đăng nhập & chống Brute-Force (`POST /api/v1/auth/login`):** Áp dụng cơ chế **Brute-Force Lockout** khóa tài khoản tạm thời **15 phút** (`HTTP 429 Too Many Requests`) nếu nhập sai mật khẩu 5 lần liên tiếp. Khi đăng nhập thành công, hệ thống cấp **Session Cookie** (`HttpOnly`, `Secure`, `SameSite=Lax`, thời hạn 12 giờ) kèm theo `csrf_token`.
- **Quản lý hồ sơ Gia đình & chống IDOR (`GET /api/v1/auth/me` & `POST /api/v1/auth/children`):** Hỗ trợ mô hình quan hệ **1 Parent : $n$ Children : $m$ Devices** và luôn kiểm tra quyền sở hữu qua hàm `verify_child_ownership()` (`child.parent_id == current_user.id`) tại mọi **API Endpoint** của phụ huynh để chống lỗ hổng **IDOR (Insecure Direct Object Reference)**.

### 2. Device Enrollment & Token Rotation (`routers/enroll.py`)
- **Sinh mã ghép đôi (`POST /api/v1/enroll/generate-code`):** Sinh mã **One-Time Enrollment Code** gồm **8 ký tự** với thời hạn **10 phút (TTL)** sau khi phụ huynh xác nhận đồng ý (`consent_confirmed=true`).
- **Ghép đôi thiết bị (`POST /api/v1/enroll/pair`):** Máy của trẻ gửi mã 8 ký tự lên để nhận `device_id`, **Access Token** ngắn hạn (15 phút), **Refresh Token** dài hạn (chỉ lưu bản băm **SHA-256 Hash** trong DB), khóa bí mật `hmac_secret` (được mã hóa trên Server bằng **AES-256-GCM**) và gói `Policy` khởi tạo.
- **Làm mới Token (`POST /api/v1/enroll/refresh`):** Thực hiện **Token Rotation** cấp lại **Access Token** mới mỗi 15 phút và từ chối nếu thiết bị đã bị thu hồi (`is_revoked == True`).

### 3. Policy Engine, $7 \times 48$ Weekly Schedule Matrix & HMAC-SHA256 Integrity (`routers/policy.py`)
- **Quản lý Policy (`GET / PUT /api/v1/policy/{child_id}`):**
  - Thiết lập hạn mức thời gian Ngày thường / Cuối tuần (**Screen-Time Quotas**), giờ giới nghiêm (**Curfew Hours**) và ma trận lịch tuần **$7 \times 48$ Weekly Schedule Matrix** (mỗi ô 30 phút).
  - Quản lý 6 nhóm **Web Filter Categories** (`education`, `entertainment`, `social`, `games`, `inappropriate`, `doh`), cưỡng chế **SafeSearch VIP**, kiểm soát ứng dụng bằng **SHA-256 File Hash**, và giữ nguyên danh sách miễn trừ vĩnh viễn **Permanent Whitelist** (`111.vn`, `chinhphu.vn`, `*.edu.vn`).
  - Mỗi khi cập nhật sẽ tự động tăng `version += 1`, tính lại chữ ký **HMAC-SHA256** (`hmac_signature`), ghi bản ghi vào bảng `audit_logs` và đẩy sự kiện `SYNC_POLICY` xuống Agent qua **WebSocket**.

### 4. 60s Heartbeat, Idempotent Batch Events & Real-Time WebSocket (`routers/telemetry.py` & `ws_manager.py`)
- **Nhận Heartbeat định kỳ (`POST /api/v1/heartbeat`):** Cập nhật trạng thái `is_online`, thời gian đã sử dụng trong ngày và đối chiếu `policy_version` để báo cờ `sync_policy_required` khi có bản cập nhật mới.
- **Nhận lô sự kiện theo nguyên tắc Data Minimization (`POST /api/v1/events/batch`):**
  - Chỉ chấp nhận đúng **7 trường trong F3 Event Schema** (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) với cấu hình Pydantic `extra="forbid"` (từ chối mọi trường nhạy cảm như `window_title` hay `full_url`).
  - Tự động rút gọn mọi đường dẫn URL đầy đủ về **Second-Level Domain** (VD: `https://portal.fit.hcmus.edu.vn/login?...` $\rightarrow$ `hcmus.edu.vn`) và chống ghi trùng dữ liệu khi đồng bộ lại bằng `idempotency_key`.
- **Gửi lệnh khẩn cấp qua WebSocket (`POST /api/v1/commands/{child_id}/urgent` & `WS /ws/device/{device_id}`):**
  - Đẩy các **Urgent Commands** (`LOCK_NOW`, `UNLOCK`, `ADD_TIME`) tới toàn bộ máy của trẻ hoặc từng `device_id` cụ thể qua **WebSocket** với độ trễ **$< 5$ giây**.

### 5. Unlock Requests, Two-Way Transparency & 90-Day Data Retention (`routers/reports.py` & `main.py`)
- **Xử lý yêu cầu của trẻ (`POST /api/v1/requests` & `POST /api/v1/requests/{id}/review`):** Cho phép trẻ gửi yêu cầu xin thêm giờ (`TIME_EXTENSION`) hoặc mở khóa tên miền (`UNBLOCK_DOMAIN`); khi phụ huynh duyệt sẽ tự động đẩy lệnh xuống Agent qua **WebSocket**.
- **Xuất báo cáo & xem Audit Log (`GET /api/v1/reports/{child_id}/summary` & `GET /api/v1/audit/{child_id}`):** Trả về thống kê Top 10 ứng dụng (`.exe`), Top 10 **Second-Level Domains** và lịch sử `AuditLog` cho cả phiên của Phụ huynh lẫn phiên **Read-Only** của Trẻ (`X-Child-View-Token`).
- **Xóa dữ liệu & dọn dẹp 90 ngày (`DELETE /api/v1/children/{child_id}/data`):** Cho phép phụ huynh xóa toàn bộ dữ liệu sự kiện/yêu cầu của con trên Server bất cứ lúc nào, đồng thời gửi lệnh `WIPE_LOCAL_CACHE` xuống Agent và chạy **Background Task** `purge_expired_events_90d()` để tự động xóa các bản ghi quá 90 ngày (**Data Retention**).

---

## 🗄️ Thiết Kế Database Schema (8 Bảng SQLite trong `models.py`)

| STT | Tên Bảng (Table) | Chức năng chính |
| :--- | :--- | :--- |
| 1 | `users` | Lưu tài khoản Phụ huynh / Admin (`Argon2id` password hash, `role`, các trường **Brute-Force Lockout**, `totp_secret` mã hóa **AES-GCM**) |
| 2 | `children` | Lưu hồ sơ Trẻ em (khóa ngoại `parent_id`, nhóm tuổi `age_group` `6-11` / `12-15`, mã chỉ đọc `child_view_token`) |
| 3 | `devices` | Lưu các máy tính đã ghép đôi của trẻ (`device_id`, trạng thái `is_online`, `refresh_token_hash` băm **SHA-256**, `shared_hmac_secret_enc` mã hóa **AES-GCM**) |
| 4 | `enrollment_codes` | Lưu mã **One-Time Enrollment Code** 8 ký tự có thời hạn 10 phút (`expires_at`, `is_used`) |
| 5 | `policies` | Lưu cấu hình **Policy** theo từng trẻ (hạn mức giờ, JSON ma trận lịch tuần $7 \times 48$, luật lọc web/app, `version`, `hmac_signature`) |
| 6 | `events` | Lưu sự kiện **Telemetry** gồm đúng 7 trường chuẩn F3 (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) kèm khóa chống trùng `idempotency_key` |
| 7 | `unlock_requests` | Lưu các yêu cầu `TIME_EXTENSION` / `UNBLOCK_DOMAIN` từ trẻ và phản hồi xét duyệt của phụ huynh |
| 8 | `audit_logs` | Lưu nhật ký **Audit Log** minh bạch mọi thay đổi quy tắc (`actor_id`, `actor_name`, `ip_address`, `action`, `old_value_json`, `new_value_json`, `timestamp`) |
