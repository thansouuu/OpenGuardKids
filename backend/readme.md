# 🛡️ OpenGuard Kids – Backend Server (`OGK-Server`)

> **Nền tảng:** Python 3.11+ · FastAPI · SQLite (WAL Mode) · SQLAlchemy · Argon2id · AES-256-GCM · HMAC-SHA256 · WebSocket

---

## 🚀 Cách Chạy Nhanh Backend Server

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/backend
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi passlib pyjwt cryptography httpx pytest email-validator
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- **Backend API:** `http://127.0.0.1:8000`
- **Tài liệu Swagger UI (Test trực tiếp API):** `http://127.0.0.1:8000/docs`
- **Chạy kiểm thử tự động (Unit & Integration Tests):** `python test_backend.py`
- **Chạy kịch bản Demo luồng hoạt động:** `python demo_flow.py`

---

## 📂 Cấu Trúc Mã Nguồn Backend

```text
backend/
├── main.py           # Khởi chạy FastAPI, cấu hình CORS, gắn router & tác vụ nền xóa sự kiện > 90 ngày
├── database.py       # Kết nối SQLite, tự động bật PRAGMA journal_mode=WAL & foreign_keys=ON
├── models.py         # Khai báo 8 bảng cơ sở dữ liệu bằng SQLAlchemy ORM
├── schemas.py        # Kiểm tra dữ liệu đầu vào/ra (Pydantic), ép chuẩn 7 trường sự kiện & cắt URL về tên miền cấp 2
├── security.py       # Băm mật khẩu Argon2id, mã hóa AES-256-GCM, ký HMAC-SHA256, tạo JWT/Cookie & chống IDOR
├── ws_manager.py     # Quản lý kết nối WebSocket thời gian thực tới từng máy con (< 5 giây)
├── routers/
│   ├── auth.py       # Đăng ký, Đăng nhập (khóa 15p khi sai 5 lần), Đăng xuất, Hồ sơ Phụ huynh & Thêm hồ sơ Con
│   ├── enroll.py     # Tạo mã ghép đôi 8 ký tự (hạn 10 phút), Ghép đôi máy con, Làm mới Access Token (15 phút)
│   ├── policy.py     # Lấy/Cập nhật chính sách, tăng version, ký HMAC-SHA256, ghi Audit Log & đẩy WebSocket
│   ├── telemetry.py  # Nhận nhịp tim Heartbeat 60s, nhận lô sự kiện 7 trường (chống trùng) & bắn lệnh khẩn
│   └── reports.py    # Yêu cầu xin thêm giờ của trẻ (NT3), Báo cáo Top 10 ứng dụng/tên miền, Audit Log & Xóa dữ liệu
├── demo_flow.py      # Kịch bản mô phỏng luồng hoạt động thực tế giữa Phụ huynh - Server - Máy con
└── test_backend.py   # Bộ kiểm thử tự động toàn bộ tính năng Backend
```

---

## ✨ Các Tính Năng Chính Đã Triển Khai

### 1. Xác Thực Phụ Huynh & Phân Quyền (`routers/auth.py` & `security.py`)
- **Đăng ký (`POST /api/v1/auth/register`):** Yêu cầu mật khẩu tối thiểu 10 ký tự, băm bằng thuật toán **Argon2id**, tự động khởi tạo hồ sơ con mặc định và mã xem `child_view_token`.
- **Đăng nhập (`POST /api/v1/auth/login`):** Tự động khóa tài khoản tạm thời **15 phút** (`HTTP 429`) nếu nhập sai mật khẩu 5 lần liên tiếp. Khi thành công, cấp Session Cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, hạn 12 giờ) kèm `csrf_token`.
- **Hồ sơ Gia đình (`GET /api/v1/auth/me` & `POST /api/v1/auth/children`):** Hỗ trợ mô hình **1 Phụ huynh : $n$ Trẻ : $m$ Thiết bị** và kiểm tra quyền sở hữu chống lỗ hổng **IDOR** (`child.parent_id == current_user.id`).

### 2. Ghép Đôi Thiết Bị Bằng Mã 8 Ký Tự (`routers/enroll.py`)
- **Sinh mã 8 ký tự (`POST /api/v1/enroll/generate-code`):** Phụ huynh xác nhận đồng ý theo Nghị định 13/2023/NĐ-CP và tạo mã 8 ký tự dùng 1 lần, tự động hết hạn sau **10 phút**.
- **Ghép đôi Máy con (`POST /api/v1/enroll/pair`):** Máy của trẻ đổi mã 8 ký tự lấy `device_id`, `access_token` (hạn 15 phút), `refresh_token`, khóa bí mật `hmac_secret` (lưu trên Server bằng mã hóa **AES-256-GCM**) và gói chính sách khởi tạo.
- **Làm mới Token (`POST /api/v1/enroll/refresh`):** Cấp lại `access_token` mới mỗi 15 phút và từ chối nếu thiết bị đã bị thu hồi (`is_revoked == True`).

### 3. Quản Lý Chính Sách, Lịch Tuần $7 \times 48$ & Chữ Ký HMAC-SHA256 (`routers/policy.py`)
- **Lấy & Cập nhật chính sách (`GET / PUT /api/v1/policy/{child_id}`):**
  - Quản lý hạn mức Ngày thường (T2–T6), Cuối tuần (T7–CN), Giờ giới nghiêm và **Ma trận lịch tuần $7 \times 48$ khung 30 phút**.
  - Hỗ trợ lọc 6 nhóm website (`education`, `entertainment`, `social`, `games`, `inappropriate`, `doh`), cưỡng chế **SafeSearch VIP**, kiểm soát ứng dụng kèm mã băm **SHA-256** và danh sách miễn chặn vĩnh viễn **NT6** (`111.vn`, `chinhphu.vn`, `*.edu.vn`).
  - Mỗi lần cập nhật tự động tăng `version += 1`, tính lại chữ ký toàn vẹn **`hmac_signature` (HMAC-SHA256)**, lưu vào bảng `audit_logs` và bắn thông báo đồng bộ qua **WebSocket** xuống các máy của trẻ.

### 4. Nhịp Tim 60s, Lô Sự Kiện 7 Trường & Lệnh Khẩn WebSocket $< 5\text{s}$ (`routers/telemetry.py` & `ws_manager.py`)
- **Nhịp tim định kỳ (`POST /api/v1/heartbeat`):** Cập nhật trạng thái Online, thời gian đã dùng và đối chiếu `policy_version` để báo đồng bộ khi có chính sách mới.
- **Nhận lô sự kiện tối thiểu (`POST /api/v1/events/batch`):**
  - Chỉ nhận đúng **7 trường sự kiện chuẩn F3** (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`). Từ chối mọi trường ngoài luồng như `window_title` hay `full_url`.
  - Tự động cắt gọt mọi URL đầy đủ về **tên miền cấp 2** (VD: `https://portal.fit.hcmus.edu.vn/login?...` $\rightarrow$ `hcmus.edu.vn`) và chống ghi trùng bằng `idempotency_key`.
- **Lệnh khẩn cấp thời gian thực (`POST /api/v1/commands/{child_id}/urgent` & `WS /ws/device/{device_id}`):**
  - Đẩy các lệnh **Khóa máy ngay (`LOCK_NOW`)**, **Mở khóa (`UNLOCK`)**, **Cộng thêm giờ (`ADD_TIME`)** tới tất cả máy hoặc từng máy cụ thể của trẻ qua WebSocket trong vòng **$< 5$ giây**.

### 5. Tiếng Nói Của Trẻ (NT3), Báo Cáo Minh Bạch (NT5) & Tự Xóa Sau 90 Ngày (`routers/reports.py` & `main.py`)
- **Yêu cầu của trẻ (`POST /api/v1/requests` & `POST /api/v1/requests/{id}/review`):** Trẻ gửi lời nhắn xin thêm giờ hoặc báo chặn nhầm trang web học tập; khi phụ huynh duyệt sẽ tự động mở khóa/cộng giờ qua WebSocket.
- **Báo cáo & Nhật ký kiểm toán (`GET /api/v1/reports/{child_id}/summary` & `GET /api/v1/audit/{child_id}`):** Cung cấp thống kê Top 10 ứng dụng (`.exe`), Top 10 tên miền cấp 2 và lịch sử thay đổi quy tắc của bố mẹ cho cả Phụ huynh và góc nhìn chỉ đọc của Trẻ (`X-Child-View-Token`).
- **Quyền xóa dữ liệu & Dọn dẹp 90 ngày (`DELETE /api/v1/children/{child_id}/data`):** Cho phép phụ huynh xóa sạch dữ liệu của con bất cứ lúc nào (đồng thời gửi lệnh `WIPE_LOCAL_CACHE` xuống máy con), kết hợp tác vụ nền `purge_expired_events_90d()` tự động xóa các sự kiện cũ hơn 90 ngày.

---

## 🗄️ Danh Sách 8 Bảng Cơ Sở Dữ Liệu (`models.py`)

| STT | Tên bảng | Mô tả chức năng chính |
| :--- | :--- | :--- |
| 1 | `users` | Tài khoản Phụ huynh / Quản trị (mật khẩu Argon2id, khóa 15p sau 5 lần sai, TOTP) |
| 2 | `children` | Hồ sơ Trẻ em (liên kết `parent_id`, nhóm tuổi `6-11` / `12-15`, mã chỉ đọc `child_view_token`) |
| 3 | `devices` | Máy tính của trẻ (`device_id`, trạng thái Online, khóa HMAC mã hóa AES-GCM, băm Refresh Token) |
| 4 | `enrollment_codes` | Mã ghép đôi 8 ký tự dùng 1 lần, hết hạn sau 10 phút |
| 5 | `policies` | Chính sách kiểm soát theo trẻ (hạn mức, lịch tuần $7 \times 48$, lọc web/app, `version`, `hmac_signature`) |
| 6 | `events` | Lược đồ sự kiện đúng 7 trường chuẩn F3 (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) + `idempotency_key` |
| 7 | `unlock_requests` | Yêu cầu xin thêm giờ / mở web bị chặn nhầm từ trẻ và phản hồi của phụ huynh |
| 8 | `audit_logs` | Nhật ký kiểm toán mọi thay đổi quy tắc (Ai thay đổi, Lúc nào, Từ IP nào, Giá trị cũ $\rightarrow$ mới) |
