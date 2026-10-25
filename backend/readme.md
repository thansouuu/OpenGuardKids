# 🛡️ OpenGuard Kids (OGK-Server) – Đặc Tả Kỹ Thuật Cho Backend Developer

> **Phụ trách:** Thành viên 2 (Backend Developer)  
> **Nền tảng:** Python 3.11+ · FastAPI · SQLite (WAL mode) · SQLAlchemy · Uvicorn · Passlib (`Argon2id`)  
> **Mục tiêu:** Xây dựng `OGK-Server` cung cấp REST API (HTTPS/TLS 1.2+) và Real-time WebSocket kết nối giữa **OGK-Agent** (máy của trẻ) và **Dashboard Phụ huynh / Màn hình Minh bạch của trẻ**.  
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx` (Mục 2, F1, F2, F3, F4, F5).

---

## ⚠️ 1. Nguyên Tắc Sống Còn (Tránh Bị Trừ Điểm Khi Chấm & Vấn Đáp)

1. **Nguyên tắc NT2 & Mục F3 (Tối thiểu dữ liệu & Lược đồ sự kiện 7 trường BẮT BUỘC):**
   - Bảng sự kiện (`events`) chỉ được phép lưu đúng **7 trường**: `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`.
   - **TUYỆT ĐỐI KHÔNG** tạo cột lưu URL đầy đủ, tiêu đề cửa sổ (`window_title`), nội dung gõ phím, hay ảnh chụp màn hình.
   - Trường `subject` chỉ nhận **tên ứng dụng** (VD: `valorant.exe`) hoặc **tên miền cấp hai** (VD: `facebook.com`, `hcmus.edu.vn`).
2. **Quy định dữ liệu kiểm thử (Mục F2 & Phụ lục):**
   - Trong toàn bộ file seed DB, unit test, swagger example của Backend: **Tuyệt đối không sử dụng tên miền người lớn thật** (sẽ bị trừ điểm trực tiếp). Bắt buộc dùng tên miền mô phỏng trung tính chuẩn RFC 2606 như `adult-sim-01.example.com`, `unsafe-content-01.test`, `restricted-demo.invalid`.
3. **Ký hiệu toàn vẹn chính sách (Mục F4):**
   - Mọi gói chính sách (`Policy`) trả về cho Agent bắt buộc phải có `version` (số nguyên tăng dần) và chữ ký **`hmac_signature` (HMAC-SHA256)** để Agent xác thực không bị chỉnh sửa trái phép.
4. **Nhật ký kiểm toán (Audit Log - Mục F4 & NT5):**
   - Mọi thao tác thay đổi chính sách của phụ huynh phải ghi vào bảng `audit_logs` gồm: `ai (actor_id)`, `lúc nào (ts)`, `từ IP nào (ip_address)`, `giá trị cũ (old_value)`, `giá trị mới (new_value)`. Trẻ được quyền xem bảng này (NT5).

---

## 🗄️ 2. Thiết Kế Cơ Sở Dữ Liệu (SQLite + SQLAlchemy)

> **Cấu hình SQLite bắt buộc (Mục 2.2):** Khi khởi tạo kết nối SQLite, bắt buộc bật chế độ **WAL (Write-Ahead Logging)** bằng lệnh `PRAGMA journal_mode=WAL;` và `PRAGMA foreign_keys=ON;` để không bị lỗi `database is locked` khi Agent gửi heartbeat/events đồng thời với Phụ huynh xem báo cáo.

### 2.1. Bảng `users` (Tài khoản Phụ huynh / Quản trị - Mục F4, F5)
- `id`: Integer, Primary Key.
- `email`: String, Unique, Not Null, Indexed.
- `password_hash`: String, Not Null *(Bắt buộc băm bằng **Argon2id** hoặc **scrypt** qua `passlib` / `argon2-cffi`, mật khẩu gốc tối thiểu 10 ký tự)*.
- `full_name`: String, Not Null.
- `role`: String, Default `"parent"` *(Ba vai trò chuẩn F5: `"parent"`, `"child-view"`, `"admin"`)*.
- `failed_login_attempts`: Integer, Default `0`.
- `locked_until`: DateTime, Nullable *(Khóa tạm **15 phút** sau **5 lần** nhập sai mật khẩu - F5)*.
- `totp_secret`: String, Nullable *(Điểm cộng F5: Xác thực 2 yếu tố TOTP, mã hóa AES-GCM khi lưu)*.
- `created_at`: DateTime.

### 2.2. Bảng `children` (Hồ sơ Trẻ em - Mô hình 1 Phụ huynh : $n$ Trẻ - Mục F4)
- `id`: Integer, Primary Key (`child_id`).
- `parent_id`: Integer, Foreign Key $\rightarrow$ `users.id` *(Luôn kiểm tra `child.parent_id == current_user.id` ở mọi câu query để **chống lỗ hổng IDOR** - F5)*.
- `child_name`: String, Not Null.
- `birth_year`: Integer.
- `age_group`: String, Default `"6-11"` *(`"6-11"` hoặc `"12-15"` để áp dụng chính sách mặc định theo độ tuổi - F2)*.
- `child_view_token`: String, Unique *(Token chỉ đọc giúp trẻ xem màn hình "Hôm nay em đã dùng gì" và Audit Log theo vai trò `child-view` - NT5)*.

### 2.3. Bảng `devices` (Thiết bị của Trẻ - Mô hình $n$ Trẻ : $m$ Thiết bị - Mục 2.3, F4, F5)
- `id`: String/Integer, Primary Key (`device_id`).
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`.
- `device_name`: String (VD: `"PC-PhongHoc"`).
- `device_fingerprint`: String *(Mã định danh phần cứng gửi lên lúc ghép đôi)*.
- `refresh_token_hash`: String *(Băm của refresh token thiết bị, không lưu plaintext - F5)*.
- `shared_hmac_secret_enc`: String *(Khóa bí mật dùng để ký HMAC chính sách cho thiết bị này, mã hóa AES-GCM bằng khóa từ biến môi trường - F5)*.
- `is_revoked`: Boolean, Default `False` *(Thu hồi khi phụ huynh gỡ thiết bị - F5)*.
- `is_online`: Boolean, Default `False`.
- `last_heartbeat_at`: DateTime.
- `policy_version_ack`: Integer, Default `0` *(Phiên bản policy mà Agent đang áp dụng báo về qua Heartbeat)*.

### 2.4. Bảng `enrollment_codes` (Mã ghép đôi 8 ký tự - Mục 2.3)
- `id`: Integer, Primary Key.
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`.
- `code`: String(8), Unique, Indexed *(Mã **8 ký tự** chữ-số ngẫu nhiên, VD: `"OGK8249A"`)*.
- `consent_confirmed`: Boolean, Default `True` *(Ghi nhận sự đồng ý của cha mẹ theo Nghị định 13/2023 - Mục 2.3)*.
- `expires_at`: DateTime *(Hết hạn sau đúng **10 phút** - Mục 2.3)*.
- `is_used`: Boolean, Default `False`.

### 2.5. Bảng `policies` (Chính sách kiểm soát có đánh số phiên bản & ký HMAC - Mục F1, F2, F4)
- `id`: String, Primary Key (`policy_id`, VD: `"pol_child1_v3"`).
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`, Unique.
- `version`: Integer, Not Null, Default `1` *(Tăng thêm +1 mỗi khi phụ huynh lưu thay đổi)*.
- `weekday_limit_minutes`: Integer, Default `60` *(Hạn mức ngày thường Thứ 2 – Thứ 6 - F1)*.
- `weekend_limit_minutes`: Integer, Default `120` *(Hạn mức cuối tuần Thứ 7 – Chủ nhật - F1)*.
- `curfew_enabled`: Boolean, Default `True`.
- `curfew_start`: String, Default `"22:00"`.
- `curfew_end`: String, Default `"06:00"`.
- `weekly_schedule_json`: Text *(JSON ma trận $7 \times 48$ boolean tương ứng 7 ngày $\times$ 48 khung 30 phút; `true` = cho phép, `false` = khóa - F1 BẮT BUỘC)*.
- `app_budgets_json`: Text *(JSON ngân sách theo nhóm ứng dụng, VD: `{"STUDY": null, "ENTERTAINMENT": 60, "GAMES": 45}` - F1)*.
- `app_rules_json`: Text *(JSON danh sách ứng dụng cho phép/chặn kèm **mã băm SHA-256** để chống đổi tên file `.exe`, VD: `[{"process_name": "valorant.exe", "sha256": "...", "action": "BLOCK", "category": "GAMES"}]` - F2 BẮT BUỘC)*.
- `web_categories_json`: Text *(JSON trạng thái bật/tắt 6 nhóm phân loại: `education`, `entertainment`, `social`, `games`, `inappropriate`, `doh` - F2 BẮT BUỘC)*.
- `safesearch_enabled`: Boolean, Default `True` *(Cưỡng chế SafeSearch VIP - F2)*.
- `custom_blacklist_json`: Text *(JSON danh sách tên miền phụ huynh chặn thêm)*.
- `custom_whitelist_json`: Text *(JSON danh sách tên miền phụ huynh mở thêm; lưu ý nhóm NT6 `111.vn`, `chinhphu.vn`, `*.edu.vn` luôn miễn chặn vĩnh viễn)*.
- `hmac_signature`: String, Not Null *(Chữ ký HMAC-SHA256 tính trên payload chính sách - F4 BẮT BUỘC)*.
- `updated_at`: DateTime.

### 2.6. Bảng `events` (Lược đồ sự kiện 7 trường BẮT BUỘC - Mục F3 & NT2)
> ⚠️ **BẮT BUỘC (Mục F3):** Lược đồ sự kiện chỉ gồm đúng 7 trường dữ liệu nghiệp vụ dưới đây (+ khóa chống trùng `idempotency_key` khi đồng bộ offline theo lô ở Mục 2.3). Trường nào không giải thích được mục đích trong `PRIVACY.md` phải loại bỏ.
- `id`: Integer, Primary Key (Internal row ID).
- `idempotency_key`: String, Unique, Indexed *(UUID do Agent sinh ra cho từng sự kiện để khi đồng bộ offline theo lô không bị ghi trùng 2 lần - Mục 2.3)*.
- `ts`: Integer, Not Null, Indexed *(Unix timestamp tính bằng giây)*.
- `device_id`: String, Foreign Key $\rightarrow$ `devices.id`, Not Null, Indexed.
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`, Not Null, Indexed.
- `type`: String, Not Null *(Bắt buộc chỉ thuộc 1 trong 9 giá trị chuẩn F3: `app_start`, `app_stop`, `domain_query`, `blocked_app`, `blocked_domain`, `quota_warning`, `locked`, `unlock_request`, `override_granted`)*.
- `subject`: String, Not Null *(Chỉ lưu tên ứng dụng `.exe` hoặc tên miền cấp hai, tuyệt đối không lưu URL đầy đủ hay tiêu đề cửa sổ)*.
- `duration_sec`: Integer, Default `0` *(Thời lượng tính bằng giây)*.
- `policy_id`: String, Not Null *(Phiên bản chính sách đang áp dụng lúc xảy ra sự kiện)*.

### 2.7. Bảng `unlock_requests` (Yêu cầu xin thêm giờ / mở web bị chặn nhầm - NT3 & F3)
- `id`: Integer, Primary Key (`request_id`).
- `device_id`: String, Foreign Key $\rightarrow$ `devices.id`.
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`.
- `request_type`: String *(`"TIME_EXTENSION"` hoặc `"UNBLOCK_DOMAIN"`)*.
- `subject`: String *(Số phút xin thêm VD `"15"` hoặc tên miền xin mở VD `"scratch.mit.edu"`)*.
- `reason`: String *(Lời nhắn của trẻ gửi bố mẹ)*.
- `status`: String, Default `"PENDING"` *(`"PENDING"`, `"APPROVED"`, `"REJECTED"`)*.
- `parent_response_note`: String, Nullable *(Lời nhắn phản hồi của phụ huynh cho trẻ - NT3)*.
- `created_at`: DateTime.
- `reviewed_at`: DateTime, Nullable.

### 2.8. Bảng `audit_logs` (Nhật ký kiểm toán minh bạch 2 chiều - Mục F4 & NT5)
- `id`: Integer, Primary Key.
- `child_id`: Integer, Foreign Key $\rightarrow$ `children.id`, Indexed.
- `actor_id`: Integer, Foreign Key $\rightarrow$ `users.id` *(Ai thay đổi)*.
- `actor_name`: String *(VD: `"Mẹ Mai"`)*.
- `ip_address`: String, Not Null *(Thay đổi từ địa chỉ IP nào - F4 BẮT BUỘC)*.
- `action`: String *(VD: `"UPDATE_QUOTA"`, `"UPDATE_SCHEDULE"`, `"APPROVE_REQUEST"`, `"LOCK_NOW"`)*.
- `old_value_json`: Text *(Giá trị cũ trước khi sửa - F4 BẮT BUỘC)*.
- `new_value_json`: Text *(Giá trị mới sau khi sửa - F4 BẮT BUỘC)*.
- `timestamp`: DateTime, Default `utcnow`, Indexed *(Lúc nào - F4 BẮT BUỘC)*.

---

## 📡 3. Đặc Tả Các Nhóm REST API & WebSocket Cần Lập Trình

### Nhóm 1: Xác Thực & Phiên Làm Việc (`/api/v1/auth` - Mục F5)
- `POST /api/v1/auth/register`:
  - Kiểm tra mật khẩu $\ge 10$ ký tự, băm bằng **Argon2id**.
- `POST /api/v1/auth/login`:
  - Giới hạn tần suất (Rate-limit) theo IP. Nếu sai mật khẩu 5 lần liên tiếp $\rightarrow$ cập nhật `locked_until = now + 15 phút` và trả về HTTP `429 Too Many Requests`.
  - Khi thành công: Cấp Session Cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, hạn **12 giờ**) kèm `csrf_token` (hoặc JWT phục vụ Header + CSRF protection cho mọi thao tác ghi `POST/PUT/DELETE`).
- `POST /api/v1/auth/logout`:
  - Hủy phiên làm việc phía máy chủ (xóa session trong DB/cache) và xóa Cookie.
- `GET /api/v1/auth/me`:
  - Trả về thông tin phụ huynh và danh sách các con (`children`) + thiết bị (`devices`).

### Nhóm 2: Ghép Đôi Thiết Bị & Định Danh Agent (`/api/v1/enroll` - Mục 2.3 & F5)
- `POST /api/v1/enroll/generate-code` *(Phụ huynh gọi trên Dashboard)*:
  - Body: `{ "child_id": 1, "consent_confirmed": true }`
  - Sinh mã **8 ký tự** (VD: `"OGK8249A"`), hạn **10 phút**.
- `POST /api/v1/enroll/pair` *(Agent gọi khi cài đặt)*:
  - Body: `{ "code": "OGK8249A", "device_name": "DESKTOP-BE-AN", "device_fingerprint": "sha256-hw-id" }`
  - Response:
    ```json
    {
      "device_id": "dev_01",
      "child_id": 1,
      "access_token": "jwt_short_lived_15m",
      "expires_in": 900,
      "refresh_token": "rt_long_lived_secret",
      "hmac_secret": "shared_secret_for_policy_verification",
      "policy": { "...gói policy kèm version & hmac_signature..." }
    }
    ```
- `POST /api/v1/enroll/refresh` *(Agent gọi mỗi 15 phút để làm mới Access Token - F5)*:
  - Dùng `refresh_token` để lấy `access_token` mới (hạn 15 phút). Từ chối nếu `is_revoked == True`.

### Nhóm 3: Quản Lý Chính Sách & Ký Toàn Vẹn HMAC (`/api/v1/policy` - Mục F1, F2, F4)
- `GET /api/v1/policy/{child_id}` *(Cho cả Dashboard & Agent)*:
  - Trả về gói chính sách kèm `version` và chữ ký `hmac_signature` (tính bằng `PolicyRuleEngine.compute_policy_hmac(payload, secret)` như trong `agent/dns_proxy/rules.py`).
- `PUT /api/v1/policy/{child_id}` *(Phụ huynh cập nhật trên Dashboard)*:
  - Kiểm tra quyền sở hữu `child.parent_id == current_user.id` (chống IDOR).
  - Tăng `version += 1`, tính lại `hmac_signature`.
  - **Tự động ghi 1 bản ghi vào `audit_logs`** (lưu `ip_address` từ `request.client.host`, `old_value_json`, `new_value_json`).
  - Đẩy thông báo qua WebSocket xuống Agent để có hiệu lực ngay lập tức.

### Nhóm 4: Nhịp Tim 60s, Nhận Sự Kiện Lô & Lệnh Khẩn (`/api/v1/events` & `/api/v1/commands` - Mục 2.3, F3, F4)
- `POST /api/v1/heartbeat` *(Agent gọi định kỳ mỗi 60 giây - Mục 2.3)*:
  - Body từ Agent:
    ```json
    {
      "device_id": "dev_01",
      "policy_version": 2,
      "entertainment_used_sec": 2400,
      "study_used_sec": 5400
    }
    ```
  - Response từ Server:
    ```json
    {
      "server_time": 1792754383,
      "latest_policy_version": 3,
      "sync_policy_required": true,
      "pending_commands": [
        { "command_id": "cmd_101", "type": "ADD_TIME", "payload": { "minutes": 15 } }
      ]
    }
    ```
- `POST /api/v1/events/batch` *(Agent gửi lô sự kiện chuẩn F3, hỗ trợ đồng bộ sau khi có mạng lại - Mục 2.3 & F3)*:
  - Body: Mảng các sự kiện chuẩn 7 trường + `idempotency_key`:
    ```json
    [
      {
        "idempotency_key": "550e8400-e29b-41d4-a716-446655440000",
        "ts": 1792754300,
        "device_id": "dev_01",
        "child_id": 1,
        "type": "blocked_domain",
        "subject": "example.com",
        "duration_sec": 0,
        "policy_id": "pol_child1_v2"
      }
    ]
    ```
  - Server dùng `INSERT OR IGNORE` (hoặc kiểm tra `idempotency_key`) để **không bao giờ tính trùng sự kiện 2 lần**.
- `POST /api/v1/commands/{child_id}/urgent` *(Phụ huynh bấm Khóa ngay / Mở khóa / Cộng 15 phút - F4)*:
  - Ghi vào `audit_logs` và bắn ngay lập tức xuống kênh **WebSocket `/ws/device/{device_id}`** (đảm bảo độ trễ **< 5 giây** theo tiêu chí nghiệm thu F4).

### Nhóm 5: Yêu Cầu Của Trẻ (NT3), Báo Cáo Minh Bạch (F3, NT5) & Xóa Dữ Liệu 90 Ngày
- `POST /api/v1/requests` *(Agent gửi khi trẻ bấm "Xin thêm giờ" hoặc "Con nghĩ trang này bị chặn nhầm" - NT3)*:
  - Lưu vào `unlock_requests` và đồng thời ghi sự kiện `unlock_request` vào bảng `events`.
- `POST /api/v1/requests/{request_id}/review` *(Phụ huynh Duyệt / Từ chối)*:
  - Nếu `APPROVED`: Ghi sự kiện `override_granted`, ghi `audit_logs`, và đẩy lệnh qua WebSocket xuống Agent trong vòng < 5 giây.
- `GET /api/v1/reports/{child_id}/summary?period=day|week` *(Dùng chung cho cả Phụ huynh và màn hình "Hôm nay em đã dùng gì" của Trẻ - F3 & NT5)*:
  - Trả về: Tổng thời gian theo ngày/tuần, **Top 10 ứng dụng**, **Top 10 tên miền**, **Số lần bị chặn**, **Danh sách yêu cầu của trẻ**.
- `GET /api/v1/audit/{child_id}` *(Phụ huynh và Trẻ cùng xem được nhật ký thay đổi luật - F4 & NT5)*:
  - Hỗ trợ phân trang (`page`, `limit`).
- `DELETE /api/v1/children/{child_id}/data` *(Nút "Xóa toàn bộ dữ liệu của con tôi" - F3 BẮT BUỘC)*:
  - Xóa toàn bộ bản ghi trong `events` và `unlock_requests` của `child_id` trên Server, đồng thời gửi lệnh `WIPE_LOCAL_CACHE` xuống Agent để xóa bộ đệm SQLite trên máy con.
- **Tác vụ tự động xóa sau 90 ngày (F3 BẮT BUỘC):**
  - Khi `OGK-Server` khởi động (sử dụng `lifespan` của FastAPI), chạy background task định kỳ xóa mọi bản ghi trong bảng `events` có `ts < now - 90 ngày`.

---

## 📄 4. Tệp Tài Liệu Bắt Buộc Nộp Kèm: `PRIVACY.md` (Mục F3)

Backend Dev phối hợp tạo file `PRIVACY.md` ở thư mục gốc của dự án theo đúng cấu trúc bảng bắt buộc của mục F3:

| Trường dữ liệu (`events`) | Mục đích thu thập | Thời hạn lưu trữ | Ai được quyền xem |
| :--- | :--- | :--- | :--- |
| `ts` | Xác định thời điểm diễn ra hoạt động để vẽ biểu đồ theo khung giờ/ngày/tuần | Tối đa 90 ngày (tự động xóa) | Phụ huynh & Trẻ (NT5) |
| `device_id` | Phân biệt hoạt động giữa các máy tính khác nhau của trẻ | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `child_id` | Gắn kết dữ liệu với hồ sơ của trẻ thuộc quyền quản lý của phụ huynh | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `type` | Phân loại 9 sự kiện chuẩn (`app_start`, `blocked_domain`, `unlock_request`,...) | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `subject` | Tên ứng dụng (`.exe`) hoặc tên miền cấp hai để thống kê Top 10 ứng dụng/website | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `duration_sec` | Tính tổng thời gian sử dụng thực tế và kiểm tra hạn mức (Quota) | Tối đa 90 ngày | Phụ huynh & Trẻ |
| `policy_id` | Đối chiếu sự kiện với phiên bản chính sách mà phụ huynh đã ban hành | Tối đa 90 ngày | Phụ huynh & Trẻ |

---

## 🚀 5. Cài Đặt & Khởi Chạy Nhanh Cho Backend Dev

### 5.1. Cài đặt thư viện (Chạy 1 lần đầu)
```powershell
cd OpenGuardKids/backend
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi passlib pyjwt cryptography httpx pytest email-validator
```

### 5.2. Khởi chạy Máy chủ Backend (Cổng `8000`)
Mở **Terminal 1 (PowerShell)** và chạy:
```powershell
cd OpenGuardKids/backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```
- **Địa chỉ Backend:** `http://127.0.0.1:8000`
- **Swagger UI kiểm thử trực tiếp API:** `http://127.0.0.1:8000/docs`
- **Chạy kiểm thử tự động (Unit & Integration Tests):** `python test_backend.py` (hoặc `python -m pytest test_backend.py -v`)
- **Chạy kịch bản Demo console:** `python demo_flow.py`
