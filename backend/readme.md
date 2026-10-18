# 🛡️ OpenGuard Kids - Backend Service (FastAPI)

> **Dành cho:** Thành viên phụ trách Backend  
> **Mục tiêu:** Xây dựng hệ thống REST API & Real-time WebSocket phục vụ Web Dashboard của phụ huynh và Agent trên máy con.  
> **Nguyên tắc đạo đức cốt lõi:** Tuyệt đối tuân thủ **NT2 (Thu nhỏ dữ liệu)** - chỉ lưu tên miền, tên app, thời lượng; không lưu URL đầy đủ, không lưu ảnh màn hình, không lưu phím gõ.  
> 
> ⚠️ **LƯU Ý VỀ PHÂN CHIA TRÁCH NHIỆM:**  
> Toàn bộ các công việc kỹ thuật tầng mạng & hệ điều hành gồm **Bước 1 (DNS Proxy UDP 53, Lọc mạng, Block Server)** và **Bước 2 (Giám sát tiến trình Windows, Screen-Time Monitor)** do **Lead Developer phụ trách tại thư mục `agent/`**.  
> Backend **KHÔNG** làm các phần này, chỉ cần thiết kế CSDL và viết các API nhận dữ liệu/quản lý tài khoản như mô tả bên dưới.

---

## 🛠️ Công nghệ đề xuất (Tech Stack)
* **Ngôn ngữ & Framework:** Python 3.10+ & **FastAPI** (nhanh, tự sinh tài liệu Swagger UI tại `/docs`).
* **Database & ORM:** SQLite (phát triển cục bộ) hoặc PostgreSQL + **SQLAlchemy / SQLModel**.
* **Xác thực:** **JWT (JSON Web Token)** cho phụ huynh + **Device Token (Bearer/Header)** cho máy tính con.
* **Mã hóa:** `passlib[bcrypt]` hoặc `bcrypt` để băm mật khẩu.
* **Real-time:** Native WebSocket của FastAPI.

---

## 🗄️ Thiết kế Cơ sở Dữ liệu (Database Schema)

Cần tạo các Models/Tables sau trong thư mục `models/`:

1. **`users` (Tài khoản phụ huynh):**
   - `id`: Integer, Primary Key.
   - `email`: String, Unique, Not Null.
   - `password_hash`: String, Not Null.
   - `full_name`: String.
   - `created_at`: DateTime.

2. **`children` (Hồ sơ của con):**
   - `id`: Integer, Primary Key.
   - `user_id`: Integer, Foreign Key -> `users.id`.
   - `child_name`: String, Not Null.
   - `birth_year`: Integer.

3. **`devices` (Máy tính của con):**
   - `id`: Integer, Primary Key.
   - `child_id`: Integer, Foreign Key -> `children.id`.
   - `device_token`: String, Unique, Indexed (Chuỗi token bí mật cấp cho Agent).
   - `device_name`: String (VD: "PC-PhongHoc").
   - `is_online`: Boolean, Default False.
   - `last_seen`: DateTime.

4. **`policies` (Luật kiểm soát do mẹ đặt):**
   - `id`: Integer, Primary Key.
   - `child_id`: Integer, Foreign Key -> `children.id`, Unique.
   - `daily_entertainment_minutes`: Integer (Mặc định: 60 phút).
   - `curfew_enabled`: Boolean (Mặc định: True).
   - `curfew_start`: String (VD: "22:00").
   - `curfew_end`: String (VD: "06:00").
   - `safesearch_enabled`: Boolean (Mặc định: True).
   - `custom_blacklist`: Text (JSON danh sách domain cha mẹ tự chặn).
   - `custom_whitelist`: Text (JSON danh sách domain cha mẹ cho phép).

5. **`activity_logs` (Nhật ký gửi về từ Agent - NT2):**
   - `id`: Integer, Primary Key.
   - `device_id`: Integer, Foreign Key -> `devices.id`.
   - `event_type`: String ("DNS_BLOCKED", "DNS_ALLOWED", "APP_USAGE").
   - `target_name`: String (VD: "bet88.com", "valorant.exe").
   - `category`: String ("STUDY", "ENTERTAINMENT", "SYSTEM").
   - `duration_seconds`: Float (Dành cho app usage).
   - `timestamp`: DateTime.

6. **`child_requests` (Yêu cầu xin phép của trẻ - NT3):**
   - `id`: Integer, Primary Key.
   - `device_id`: Integer, Foreign Key -> `devices.id`.
   - `request_type`: String ("TIME_EXTENSION" | "UNBLOCK_DOMAIN").
   - `request_value`: String (VD: "15" [phút] hoặc "scratch.mit.edu").
   - `reason`: String (VD: "Con cần hoàn thành bài tập nhóm môn MMT").
   - `status`: String ("PENDING" | "APPROVED" | "REJECTED").
   - `created_at`: DateTime.

7. **`pairing_codes` (Mã ghép nối OTP):**
   - `id`: Integer, Primary Key.
   - `child_id`: Integer, Foreign Key -> `children.id`.
   - `code`: String (6 số ngẫu nhiên, VD: "824913").
   - `expires_at`: DateTime (Hết hạn sau 10 phút).
   - `is_used`: Boolean, Default False.

---

## 📡 Danh sách Endpoints cần lập trình (API Specifications)

### 1. Nhóm Xác thực Phụ huynh (`/api/v1/auth`)
* `POST /auth/register`:
  - Body: `{ "email": "...", "password": "...", "full_name": "..." }`
  - Response: `{ "status": "success", "message": "User registered" }`
* `POST /auth/login`:
  - Body: `{ "email": "...", "password": "..." }`
  - Response: `{ "access_token": "eyJhbG...", "token_type": "bearer" }`
* `GET /auth/me`:
  - Header: `Authorization: Bearer <token>`
  - Response: Thông tin người dùng hiện tại.

### 2. Nhóm Quản lý Gia đình & Thiết bị (`/api/v1/family`)
* `GET /family/children`: Lấy danh sách con của phụ huynh hiện tại.
* `POST /family/children`: Thêm hồ sơ con (`child_name`, `birth_year`).
* `POST /family/devices/generate-code`:
  - Body: `{ "child_id": 1 }`
  - Response: `{ "code": "824913", "expires_in_seconds": 600 }`
* `POST /family/devices/pair`: *(Dành riêng cho Agent khi cài đặt)*
  - Body: `{ "code": "824913", "device_name": "DESKTOP-AN" }`
  - Response: `{ "device_token": "uuid-secret-here", "child_id": 1, "policy": { ... } }`

### 3. Nhóm Chính sách (`/api/v1/policies`)
* `GET /policies/{child_id}`: Trả về cấu hình giới hạn giờ và web của bé.
* `PUT /policies/{child_id}`:
  - Header: `Authorization: Bearer <token>`
  - Body: Cấu hình mới (`daily_entertainment_minutes`, `curfew_start`, `curfew_end`, v.v.).

### 4. Nhóm Telemetry (Agent gửi dữ liệu về máy chủ)
* `POST /telemetry/heartbeat`:
  - Header: `X-Device-Token: <token>`
  - Body: `{ "status": "active" }`
* `POST /telemetry/report-dns`:
  - Header: `X-Device-Token: <token>`
  - Body: `[ { "domain": "bet88.com", "action": "BLOCKED", "timestamp": "..." } ]`
* `POST /telemetry/report-apps`:
  - Header: `X-Device-Token: <token>`
  - Body: `[ { "process_name": "valorant.exe", "duration_seconds": 1800, "category": "ENTERTAINMENT" } ]`

### 5. Nhóm Xử lý Yêu cầu của Trẻ (NT3) & Real-time
* `POST /requests/create`: *(Agent gửi lên)*
  - Header: `X-Device-Token: <token>`
  - Body: `{ "request_type": "TIME_EXTENSION", "request_value": "15", "reason": "Làm bài tập" }`
* `GET /requests/pending`: *(Phụ huynh xem)*
  - Header: `Authorization: Bearer <token>`
  - Response: Danh sách các yêu cầu đang `PENDING`.
* `POST /requests/{request_id}/review`: *(Phụ huynh duyệt)*
  - Header: `Authorization: Bearer <token>`
  - Body: `{ "action": "APPROVED" | "REJECTED" }`
* `WebSocket /ws/device`:
  - Agent kết nối WebSocket duy trì đường truyền.
  - Khi phụ huynh bấm `APPROVED` ở API trên, Backend gửi gói tin ngay lập tức xuống WebSocket:
    `{ "event": "EXTENSION_GRANTED", "minutes": 15 }`.

---

## 🚀 Hướng dẫn bắt đầu
1. Cài đặt thư viện: `pip install fastapi uvicorn sqlalchemy pydantic pyjwt bcrypt python-multipart`
2. Chạy thử server: `uvicorn main:app --reload --port 8000`
3. Truy cập xem Swagger UI: `http://localhost:8000/docs`
