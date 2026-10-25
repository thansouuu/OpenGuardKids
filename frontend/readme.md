# 🎨 OpenGuard Kids – Frontend Web App (`React + Vite`)

> **Tech Stack:** React 18 · Vite · React Router (`react-router-dom`) · TailwindCSS · WebSocket  
> **Ghi chú:** Đây là giao diện **React Frontend** tạm thời đi kèm bộ **Dual Child-PC WebSocket Simulator** dùng để kiểm thử trực quan toàn bộ luồng hoạt động với `OGK-Server` trên môi trường Local.

---

## 🚀 Hướng Dẫn Chạy Frontend Server

> **Yêu cầu trước khi chạy:** Hãy bật sẵn **Backend Server (`http://127.0.0.1:8000`)** ở một cửa sổ Terminal khác.  
> *(Trên Windows PowerShell, sử dụng `npm.cmd` thay cho `npm` nếu hệ thống chặn thực thi file script `.ps1`).*

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/frontend
npm.cmd install
npm.cmd run dev
```

- **Frontend Dev Server URL (Mở trên trình duyệt):** `http://127.0.0.1:5173` *(hoặc `http://localhost:5173`)*
- **Lệnh đóng gói Production Build:** `npm.cmd run build`

---

## 📂 Cấu Trúc Thư Mục Frontend

```text
frontend/
├── index.html                        # File HTML gốc tích hợp TailwindCSS
├── package.json                      # Khai báo các Dependencies (react, react-dom, react-router-dom, vite)
├── vite.config.js                    # Cấu hình Vite Dev Server (port 5173) & API/WebSocket Proxy (/api, /ws)
└── src/
    ├── main.jsx                      # Điểm khởi chạy React DOM
    ├── App.jsx                       # Cấu hình React Router, ProtectedRoute Wrapper & MainLayout
    ├── context/
    │   └── AppContext.jsx            # Quản lý Global State (Access Token, CSRF Token, danh sách Child Profiles)
    ├── components/
    │   ├── Navbar.jsx                # Thanh Navigation Bar chuyển trang, bộ chọn Child Profile & nút Logout
    │   └── AgentSimulatorWidget.jsx  # Bộ mô phỏng 2 máy tính của con (Máy #1 & Máy #2) kết nối Real-Time WebSocket
    └── pages/
        ├── LoginPage.jsx             # Trang Parent Login & khu vực Child-View Login (chế độ Read-Only)
        ├── RegisterPage.jsx          # Trang đăng ký tài khoản Phụ huynh
        ├── DashboardPage.jsx         # Trang Tổng quan, gửi Remote Commands tới từng máy / tất cả máy & duyệt Request Inbox
        ├── PoliciesPage.jsx          # Trang cấu hình Screen-Time Quotas, Web Filter Categories & 7×48 Weekly Schedule Matrix
        ├── ReportsPage.jsx           # Trang xem Activity Summary theo Ngày/Tuần, Top 10 Apps/Domains & nút Data Wipe
        ├── EnrollPage.jsx            # Trang sinh mã One-Time Enrollment Code 8 ký tự (10m TTL)
        └── ChildViewPage.jsx         # Trang Góc của Con (hiển thị thống kê trong ngày & bảng Parent Audit Log)
```

---

## ✨ Các Trang & Tính Năng Đã Triển Khai

### 1. Trang Authentication (`/login` & `/register`)
- **Đăng nhập & Đăng ký Phụ huynh:** Cho phép phụ huynh tạo tài khoản mới (mật khẩu $\ge 10$ ký tự) hoặc đăng nhập để nhận **Session Token** và `CSRF Token`.
- **Đăng nhập dành cho Con (`Child-View Login`):** Cho phép trẻ nhập `Child ID` và mã `Child-View Token` (`cv_...`) ngay tại trang `/login` để truy cập trực tiếp vào trang `/child-view` ở chế độ **Read-Only** mà không cần mật khẩu.

### 2. Trang Tổng Quan & Điều Khiển Từ Xa (`/dashboard`)
- **Chuyển đổi & Thêm Child Profile:** Chuyển nhanh giữa các bé trên thanh **Navbar** hoặc thêm hồ sơ bé mới (`+ Thêm con`).
- **Điều khiển từ xa qua Real-Time WebSocket:**
  - Gửi lệnh khẩn (**Broadcast Commands**: `LOCK_NOW`, `UNLOCK`, `ADD_TIME`) tới **tất cả máy tính đang kết nối** của bé.
  - Hoặc gửi lệnh riêng cho **từng máy tính cụ thể** (`🔒 Khóa máy này`, `🔓 Mở máy này`, `+15 phút`) trong danh sách thiết bị.
- **Hộp thư duyệt yêu cầu (`Child Request Inbox`):** Xem và bấm **Đồng ý / Từ chối** đối với các yêu cầu `TIME_EXTENSION` hoặc `UNBLOCK_DOMAIN` do con gửi lên.

### 3. Trang Cấu Hình Giới Hạn & Lịch Tuần (`/policies`)
- Chọn nhanh cấu hình mẫu theo độ tuổi (**Age Group Presets**: `6–11` và `12–15`).
- Tùy chỉnh hạn mức thời gian Ngày thường / Cuối tuần (**Weekday / Weekend Quotas**) và giờ giới nghiêm (**Curfew Hours**).
- Bật/tắt 6 nhóm **Web Filter Categories** và chế độ tìm kiếm an toàn (**SafeSearch Enforcement**).
- Tương tác trực tiếp trên bảng lưới **$7 \times 48$ Weekly Schedule Matrix** (bấm vào từng khung 30 phút để đổi trạng thái Cho phép 🟩 / Khóa 🟥).

### 4. Trang Báo Cáo Hoạt Động & Xóa Dữ Liệu (`/reports`)
- Chuyển đổi chế độ xem báo cáo theo **Hôm nay (`day`)** hoặc **7 ngày qua (`week`)**.
- Hiển thị tổng số phút sử dụng, số lần bị chặn, danh sách **Top 10 Applications (`.exe`)** và **Top 10 Second-Level Domains**.
- Tích hợp nút **🗑️ Xóa toàn bộ dữ liệu của con** (`DELETE /api/v1/children/{child_id}/data`) để xóa sạch dữ liệu trên Server và gửi lệnh `WIPE_LOCAL_CACHE` xuống Agent.

### 5. Trang Kết Nối Máy Mới (`/enroll`) & Bộ Mô Phỏng 2 Máy Con (`AgentSimulatorWidget`)
- Tại trang `/enroll`, phụ huynh tích xác nhận đồng ý và tạo mã **One-Time Enrollment Code** 8 ký tự (hiệu lực 10 phút).
- Khung bên phải màn hình cung cấp **2 máy tính mô phỏng độc lập (`Máy của con #1` và `Máy của con #2`)**:
  - Cho phép nhập mã 8 ký tự riêng để thực hiện **Device Pairing** cho từng máy.
  - Duy trì 2 kết nối **WebSocket** độc lập (`/ws/device/{device_id}`) để kiểm thử việc khóa/mở riêng từng máy hoặc khóa cả 2 máy cùng lúc.
  - Hỗ trợ gửi dữ liệu mẫu (**Heartbeat**, **Batch Events**) và gửi **Unlock Requests** từ từng máy con lên máy mẹ.

### 6. Trang Góc Của Con (`/child-view`)
- Sử dụng header `X-Child-View-Token` (vai trò `child-view` chỉ đọc) để hiển thị thời gian dùng máy trong ngày của trẻ và bảng lịch sử thay đổi cài đặt của bố mẹ (**Parent Audit Log**).
