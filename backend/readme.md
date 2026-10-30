# 🛡️ OpenGuard Kids – Phân Công Công Việc & Đặc Tả Cho Backend Developer (`OGK-Server`)

> **Phụ trách:** Thành viên 2 (Backend Developer)  
> **Tech Stack:** Python 3.11+ · FastAPI · SQLite (WAL Mode) · SQLAlchemy ORM · Pydantic · Argon2id · AES-256-GCM · HMAC-SHA256 · WebSocket  
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`

---

## ⏰ 1. LỊCH TRÌNH & DEADLINE BẮT BUỘC TRONG TUẦN NÀY

### 📌 DEADLINE 1: 20h00 Thứ Ba (Ngày 27/10/2026) — Nộp File Word Take-Note Kỹ Thuật
- **Sản phẩm bàn giao:** 01 file Word đặt tên `TakeNote_KyThuat_Backend.docx`.
- **Mục đích:** Chuẩn bị kiến thức chuyên sâu cho buổi **Vấn đáp cá nhân** với giảng viên (đề bài quy định chấm điểm qua *Sản phẩm + Báo cáo + Vấn đáp cá nhân*).
- **Nội dung bắt buộc phải trình bày trong file Word (dựa trên `MoTa_Doan_QLyViecSuDungPCCuaTre.docx` và code `backend/`):**
  1. **Danh mục các kỹ thuật mật mã, bảo mật & cơ sở dữ liệu đã sử dụng trong `backend/`:**
     - **SQLite WAL Mode (`PRAGMA journal_mode=WAL;`) & Foreign Keys (`database.py`):** Cơ chế đọc/ghi đồng thời không khóa bảng.
     - **Băm mật khẩu bằng `Argon2id` & Brute-Force Lockout (`security.py`, `routers/auth.py`):** Tham số `time_cost`, `memory_cost`, `parallelism` và cơ chế khóa tạm 15 phút sau 5 lần đăng nhập sai (Mục F5).
     - **Mã hóa đối xứng xác thực `AES-256-GCM` (`security.py`):** Cấu trúc `nonce (12 bytes) + ciphertext + authentication tag` dùng để bảo vệ `shared_hmac_secret` và `totp_secret` trong CSDL (Mục F5).
     - **Chữ ký toàn vẹn chính sách `HMAC-SHA256` & Versioning (`security.py`, `routers/policy.py`):** Cách chuẩn hóa JSON (`sort_keys=True, separators=(",", ":")`) để ký trên Server và đối chiếu khớp 100% dưới Agent nhằm chống sửa đổi chính sách và chống tấn công hạ cấp phiên bản (Rollback Attack - Mục F4).
     - **Quản lý phiên Cookie `HttpOnly`, `Secure`, `SameSite=Lax` (12 giờ) + `X-CSRF-Token` + Token Rotation Thiết bị (Access Token 15 phút + Refresh Token băm SHA-256) + Chống lỗ hổng IDOR (`verify_child_ownership`) (Mục F5).**
     - **Cơ chế Idempotent Batch Ingestion (`idempotency_key`), Second-Level Domain Sanitization (`sanitize_f3_subject`) và Kênh Lệnh Khẩn WebSocket $< 5$ giây (`ws_manager.py`, `routers/telemetry.py`).**
  2. **Giải thích bản chất kỹ thuật (Hiểu sao về kỹ thuật đó):**
     - Giải thích nguyên lý hoạt động của từng kỹ thuật trên (ví dụ: Vì sao `Argon2id` chống GPU cracking tốt hơn `MD5/SHA256/bcrypt`? Vì sao `AES-GCM` vừa mã hóa vừa xác thực toàn vẹn? Vì sao cần `idempotency_key` khi mạng chập chờn?).
  3. **Ánh xạ cụ thể vào đồ án (Ứng dụng ở file/hàm nào & Tại sao):**
     - Chỉ rõ từng kỹ thuật nằm ở file nào, hàm nào trong `backend/`, giải quyết yêu cầu nào trong mục F1–F5 và NT1–NT6 của đề bài, và tại sao lại thiết kế như vậy.

---

### 📌 DEADLINE 2: 19h00 Thứ Sáu (Ngày 30/10/2026) — Kết Nối Full-Stack (`backend/` $\leftrightarrow$ `frontend/`) & Hoàn Thiện Bảo Mật

Hiện tại phần `backend/` đã hoàn thiện rất tốt các REST API & WebSocket, và phần `frontend/` (React Vite) cũng đã có đầy đủ giao diện `ParentPortal.jsx` và `ChildAgent.jsx` nhưng đang chạy bằng dữ liệu giả lập (`mockData.js`). Nhiệm vụ trọng tâm của Backend trong tuần này là **nối trực tiếp code React `frontend/` vào `backend/`**:

#### 🔗 Nhiệm vụ A (Trọng tâm): Kết nối trực tiếp Code `frontend/` với `backend/`
1. **Cấu hình HTTP Client & CORS (`frontend/src/services/api.js` & `backend/main.py`):**
   - Trong `frontend/src/services/api.js`, đổi `baseURL` từ `http://localhost:8080/api/v1` sang **`http://127.0.0.1:8000/api/v1`**.
   - Bật `withCredentials: true` trong `axios` và tự động đính kèm Header `Authorization: Bearer <access_token>` cùng `X-CSRF-Token: <csrf_token>` cho mọi thao tác ghi (`POST`, `PUT`, `DELETE`).
2. **Nối luồng Xác thực & Hồ sơ gia đình (`ParentPortal.jsx` $\leftrightarrow$ `/api/v1/auth/*`):**
   - Khi phụ huynh Đăng nhập / Đăng ký trên giao diện React, gọi thật tới `POST /api/v1/auth/login` và `POST /api/v1/auth/register`.
   - Sau khi đăng nhập, gọi `GET /api/v1/auth/me` để lấy danh sách con (`children`), `child_view_token` và trạng thái thiết bị (`devices`).
3. **Nối luồng Sinh mã ghép đôi 8 ký tự (`ParentPortal.jsx` $\leftrightarrow$ `/api/v1/enroll/generate-code`):**
   - Khi phụ huynh bấm tạo mã ghép đôi trên React, gọi `POST /api/v1/enroll/generate-code` (`consent_confirmed: true`) và hiển thị mã **8 ký tự** thật từ Server kèm đồng hồ đếm ngược 10 phút.
4. **Nối luồng Đọc & Cập nhật Chính sách có ký HMAC (`ParentPortal.jsx` $\leftrightarrow$ `GET/PUT /api/v1/policy/{child_id}`):**
   - Khi phụ huynh chỉnh hạn mức giờ giải trí, giờ giới nghiêm, bật/tắt danh mục web hoặc thêm tên miền tùy chỉnh trên React, gọi `PUT /api/v1/policy/{child_id}` để lưu vào SQLite, tự động nâng `version += 1`, ký lại `hmac_signature` và sinh bản ghi `AuditLog` thật.
5. **Nối luồng Tiếng nói của Trẻ & Xét duyệt Yêu cầu (`ChildAgent.jsx` & `ParentPortal.jsx` $\leftrightarrow$ `/api/v1/requests`):**
   - Khi trẻ bấm *"Xin thêm giờ"* hoặc *"Báo trang bị chặn nhầm"* bên `ChildAgent.jsx`, gọi `POST /api/v1/requests`.
   - Khi phụ huynh bấm *"Duyệt"* hoặc *"Từ chối"* bên `ParentPortal.jsx`, gọi `POST /api/v1/requests/{request_id}/review` để cập nhật trạng thái thật và cộng giờ tự động.
6. **Nối luồng Báo cáo, Nhật ký Kiểm toán & Xóa dữ liệu 90 ngày (`/api/v1/reports/*`, `/api/v1/audit/*`):**
   - Đổ dữ liệu từ `GET /api/v1/reports/{child_id}/summary` và `GET /api/v1/audit/{child_id}` lên biểu đồ và bảng lịch sử của cả Phụ huynh lẫn màn hình của Trẻ (sử dụng `X-Child-View-Token` cho chế độ của trẻ theo NT5).
   - Nối nút *"Xóa toàn bộ dữ liệu của con tôi"* vào `DELETE /api/v1/children/{child_id}/data`.
7. **Nối kênh Real-time WebSocket (`/ws/device/{device_id}`):**
   - Tích hợp `new WebSocket("ws://127.0.0.1:8000/ws/device/...")` hoặc cơ chế đồng bộ thời gian thực để khi Phụ huynh bấm duyệt yêu cầu / khóa máy ngay trên `ParentPortal.jsx`, giao diện `ChildAgent.jsx` nhận được phản hồi trong vòng **$< 5$ giây** (Mục F4).

#### 🛡️ Nhiệm vụ B: Gắn các Nút chức năng gắn liền với API trên `ParentPortal.jsx` & Hoàn thiện Backend (trước 19h00 30/10)

> **⚡ Phân chia chống đụng file (Git Conflict) & Cân bằng khối lượng 50–50 với Frontend:**  
> Vì tuần này **Frontend Developer** phải gánh viết **Bản thảo Báo cáo 4–6 trang** và đang code 2 component tách rời (`frontend/src/components/WeeklyScheduleGrid.jsx` và `frontend/src/components/AppRulesTable.jsx`), nên trong lúc bạn mở `ParentPortal.jsx`, `ChildAgent.jsx` và `PairingModal.jsx` ra để nối API, bạn **phụ trách gắn luôn các nút bấm gọi thẳng xuống API của mình** trên các file đó (để 2 người không bao giờ sửa chung 1 file cùng lúc):

1. **Trên `PairingModal.jsx` / `ParentPortal.jsx` (Mục 2.3 BẮT BUỘC):**
   - Hiển thị **Mã ghép đôi 8 ký tự** thật lấy từ API `POST /api/v1/enroll/generate-code` và thêm ô Checkbox bắt buộc tích trước khi tạo mã: *"Tôi là phụ huynh/người giám hộ hợp pháp và đồng ý thiết lập công cụ đồng hành trên máy tính của con (theo Nghị định 13/2023/NĐ-CP)"*.
2. **Trên `ParentPortal.jsx` tab `/dashboard` — Cụm 3 Nút Lệnh Khẩn Cấp WebSocket $< 5$ giây (Mục F4 BẮT BUỘC):**
   - Gắn 3 nút bấm thao tác nhanh ngay trên thẻ Thiết bị của con và nối thẳng vào API lệnh khẩn của Backend:
     - **[🔒 Khóa máy ngay (`LOCK_NOW`)]**
     - **[🔓 Mở khóa (`UNLOCK`)]**
     - **[⏱️ Cộng nóng +15 phút (`ADD_TIME`)]**
3. **Trên `ParentPortal.jsx` tab `/activity` — Nút "Xóa toàn bộ dữ liệu của con tôi" (Mục F3 BẮT BUỘC):**
   - Gắn nút màu đỏ **[🗑️ Xóa toàn bộ dữ liệu của con tôi]** gọi thẳng xuống API xóa dữ liệu (`DELETE /api/v1/reports/{child_id}/wipe` / `DELETE /api/v1/children/{child_id}/data`) kèm ghi chú rõ dữ liệu tự xóa sau 90 ngày.
4. **Trên bảng Nhật ký Kiểm toán (Audit Log) ở `ParentPortal.jsx` & `ChildAgent.jsx` (Mục F4 & NT5 BẮT BUỘC):**
   - Hiển thị đầy đủ các trường trả về từ API `/api/v1/audit/{child_id}`: **Ai thay đổi (`actor_name`)**, **Lúc nào (`timestamp`)**, **Từ địa chỉ IP nào (`ip_address`)**, và **Giá trị cũ (`old_value`) $\rightarrow$ Giá trị mới (`new_value`)**.
5. **Nhúng 2 Component của Frontend vào tab `/policies` & Tạo Script Seed Data (`seed_demo_data.py`):**
   - Khi Frontend tạo xong `WeeklyScheduleGrid.jsx` và `AppRulesTable.jsx`, bạn `import` 2 component đó vào tab `/policies` trên `ParentPortal.jsx` và truyền dữ liệu từ API `/api/v1/policy/{child_id}` vào.
   - Bổ sung giới hạn tần suất request theo IP (Rate Limit - Mục 2.2 & F5) và tạo script `seed_demo_data.py` bơm sẵn dữ liệu mẫu 7 ngày (an toàn, chỉ dùng tên miền giáo dục & tên miền mô phỏng `*.example.com`) để bật máy lên là biểu đồ Frontend có số liệu đẹp ngay.

---

## 🌿 QUY TẮC LÀM VIỆC VỚI GIT & PHÂN VÙNG FILE TUẦN NÀY (QUAN TRỌNG)

- **Gộp thẳng vào nhánh `main`:** Hai thành viên (`backend` và `frontend`) cứ tự tin làm việc và **merge / push thẳng vào nhánh `main`**, không cần tạo nhiều branch phụ phức tạp.
- **Phân vùng file rõ ràng trong tuần này để KHÔNG đụng độ khi code song song:**
  - **Backend Developer** toàn quyền chỉnh sửa: Thư mục `backend/` + các file `frontend/src/services/api.js`, `frontend/src/pages/ParentPortal.jsx`, `frontend/src/pages/ChildAgent.jsx`, `frontend/src/components/PairingModal.jsx` và file Word Take-Note của Backend.
  - **Frontend Developer** chỉ tạo/sửa: `frontend/src/components/WeeklyScheduleGrid.jsx`, `frontend/src/components/AppRulesTable.jsx`, `frontend/src/data/mockData.js` và file Word Báo cáo 4–6 trang / Take-Note của Frontend.
- **Thông báo khi tạo/sửa file bên ngoài phạm vi trên:** Nếu cần sửa bất kỳ file nào nằm ngoài danh sách phân vùng trên (ví dụ ở thư mục gốc của dự án), bắt buộc phải **ghi rõ trong nội dung commit (`git commit -m "..."`) là thêm/sửa file gì** và **nhắn báo lại ngay cho nhóm qua Zalo** trước khi sửa!

---

## 🚀 2. Hướng Dẫn Chạy Backend Server Trên Máy Local

Mở **PowerShell / Terminal** và chạy:

```powershell
cd backend
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi passlib pyjwt cryptography httpx pytest email-validator
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

- **Backend API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI (Test trực tiếp REST API):** `http://127.0.0.1:8000/docs`
- **Giao diện Demo tích hợp sẵn của Backend:** `http://127.0.0.1:8000/demo`
- **Chạy Automated Test Suite (Unit & Integration Tests):** `python test_backend.py`
- **Chạy CLI Demo Flow:** `python demo_flow.py`

---

## 📂 3. Cấu Trúc Thư Mục Backend Hiện Tại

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

## 🧹 4. Quy Trình "Dọn Rác Hệ Thống" & Làm Sạch Bảo Mật (Ăn Điểm Tư Duy Thiết Kế & Bảo Mật 20%)

> **Lưu ý quan trọng:** Giảng viên chấm rất kỹ phần **Tư duy thiết kế hệ thống & bảo mật (20%)**. Trước khi kết thúc mỗi mốc hoàn thành và trước khi nộp bài, Backend Developer cần thực hiện quy trình dọn dẹp hệ thống sau:

1. **Làm sạch file rác & Database tạm trước khi Commit:**
   - Tuyệt đối không push các file cơ sở dữ liệu phát sinh khi chạy thử (`*.db`, `*.db-wal`, `*.db-shm`) hoặc thư mục `__pycache__/`, `.pytest_cache/` lên Git.
   - Đảm bảo chương trình tự động khởi tạo bảng sạch sẽ khi chạy lần đầu trên máy mới.
2. **Làm sạch Code & Chuẩn hóa Cấu hình Bảo mật:**
   - Xóa toàn bộ các dòng `print()` debug thừa, các đoạn code comment cũ không còn sử dụng.
   - Đảm bảo toàn bộ các khóa bí mật (`OGK_MASTER_SECRET`, `OGK_JWT_SECRET`, `OGK_PEPPER`) đều được đọc qua biến môi trường `os.getenv(...)` (kèm chú thích rõ giá trị fallback chỉ dùng cho môi trường Lab chấm bài).
   - Kiểm tra cấu hình CORS trong `main.py`: Chỉ cho phép đúng Origin của Frontend (`http://localhost:5173`, `http://127.0.0.1:5173`), không mở `allow_origins=["*"]` tràn lan.
3. **Rà soát Tuân thủ Quyền riêng tư & An toàn Dữ liệu (NT2, F2, F3):**
   - Kiểm tra chắc chắn trong `schemas.py`, `models.py`, `demo_flow.py` và `test_backend.py` **tuyệt đối không chứa bất kỳ tên miền người lớn thật nào** (chỉ dùng tên miền mô phỏng chuẩn RFC 2606 như `adult-sim-01.example.com`, `unsafe-content-01.test`).
   - Đảm bảo API `/api/v1/events/batch` luôn lọc sạch và chỉ lưu đúng 7 trường của mục F3 (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`), tự động cắt bỏ đường dẫn URL đầy đủ về tên miền cấp hai (SLD).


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
