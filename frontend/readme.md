# 🎨 OpenGuard Kids – Frontend Web App (`React + Vite`)

> **Nền tảng:** React 18 · Vite · React Router (`react-router-dom`) · TailwindCSS · WebSocket  
> **Lưu ý:** Đây là giao diện Frontend phục vụ kiểm thử trực quan toàn bộ tính năng của `OGK-Server` (bao gồm các trang quản lý của Phụ huynh, Góc minh bạch của Con và Bộ mô phỏng 2 máy tính của trẻ kết nối thời gian thực).

---

## 🚀 Cách Chạy Nhanh Frontend Server

> **Yêu cầu:** Hãy bật máy chủ **Backend (`http://127.0.0.1:8000`)** ở một cửa sổ Terminal khác trước khi chạy Frontend.  
> *(Trên Windows PowerShell, sử dụng `npm.cmd` thay cho `npm` nếu máy chặn script `.ps1`).*

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/frontend
npm.cmd install
npm.cmd run dev
```

- **Địa chỉ Web App (Mở trên trình duyệt):** `http://127.0.0.1:5173` *(hoặc `http://localhost:5173`)*
- **Build bản Production:** `npm.cmd run build`

---

## 📂 Cấu Trúc Mã Nguồn Frontend

```text
frontend/
├── index.html                        # Trang HTML gốc tích hợp TailwindCSS
├── package.json                      # Khai báo thư viện React, React Router, Vite
├── vite.config.js                    # Cấu hình Vite Dev Server (cổng 5173) & Proxy sang Backend (/api, /ws)
└── src/
    ├── main.jsx                      # Điểm khởi chạy ứng dụng React
    ├── App.jsx                       # Cấu hình định tuyến nhiều trang (React Router) & Bảo vệ Route
    ├── context/
    │   └── AppContext.jsx            # Quản lý trạng thái đăng nhập, hồ sơ các con & phiên làm việc
    ├── components/
    │   ├── Navbar.jsx                # Thanh điều hướng chuyển trang, chọn hồ sơ con & đăng xuất
    │   └── AgentSimulatorWidget.jsx  # Bộ mô phỏng 2 máy tính của con (Máy #1 & Máy #2) kết nối WebSocket
    └── pages/
        ├── LoginPage.jsx             # Trang đăng nhập Phụ huynh & Khu vực đăng nhập dành cho Con
        ├── RegisterPage.jsx          # Trang đăng ký tài khoản Phụ huynh
        ├── DashboardPage.jsx         # Trang Tổng quan, điều khiển khóa/mở từng máy hoặc tất cả máy & duyệt yêu cầu
        ├── PoliciesPage.jsx          # Trang chỉnh giới hạn giờ, lọc nội dung web & lịch tuần 7×48
        ├── ReportsPage.jsx           # Trang thống kê ứng dụng, trang web đã dùng & xóa dữ liệu hoạt động
        ├── EnrollPage.jsx            # Trang tạo mã kết nối 8 ký tự (hạn 10 phút) cho máy tính mới
        └── ChildViewPage.jsx         # Trang Góc của Con (xem thời gian dùng máy & lịch sử thay đổi của bố mẹ)
```

---

## ✨ Các Trang & Tính Năng Chính Đã Triển Khai

### 1. Đăng Nhập & Đăng Ký (`/login` & `/register`)
- **Phụ huynh:** Đăng ký tài khoản mới (mật khẩu $\ge 10$ ký tự) hoặc đăng nhập bằng Email & Mật khẩu để vào bảng điều khiển.
- **Trẻ em (`Dành cho con`):** Nhập `ID` hồ sơ và `Mã xem của con` (`child_view_token`) ngay tại trang `/login` để vào thẳng trang **Góc của con** ở chế độ chỉ đọc.

### 2. Trang Tổng Quan & Điều Khiển Từ Xa (`/dashboard`)
- **Quản lý nhiều hồ sơ con:** Chuyển đổi giữa các bé trên thanh điều hướng hoặc thêm hồ sơ bé mới (`+ Thêm con`).
- **Điều khiển máy tính thời gian thực (WebSocket):**
  - Điều khiển cùng lúc **tất cả máy của con** (`🔒 Khóa tất cả máy`, `🔓 Mở khóa tất cả máy`, `⏱️ Cộng thêm 15 phút`).
  - Hoặc điều khiển **riêng từng máy tính** (`🔒 Khóa máy này`, `🔓 Mở máy này`, `+15 phút`) trong danh sách thiết bị đang kết nối.
- **Duyệt yêu cầu từ con:** Xem các lời nhắn xin thêm giờ hoặc xin mở trang web từ con và bấm **Đồng ý** / **Từ chối**.

### 3. Trang Giới Hạn & Lịch Dùng Máy (`/policies`)
- Áp dụng nhanh cấu hình mặc định theo độ tuổi (**Mặc định 6–11 tuổi** / **Mặc định 12–15 tuổi**).
- Tùy chỉnh thời gian dùng máy **Ngày thường**, **Cuối tuần** và **Giờ đi ngủ**.
- Bật/tắt chặn các nhóm nội dung web (Mạng xã hội, Trò chơi, Nội dung không phù hợp...) và bật **Tìm kiếm an toàn (SafeSearch)**.
- Tương tác trực tiếp trên **Bảng lịch tuần ($7 \text{ ngày} \times 48 \text{ khung 30 phút}$)** bằng cách bấm vào từng ô để chuyển đổi 🟩 Cho phép / 🟥 Khóa.

### 4. Trang Hoạt Động & Quyền Riêng Tư (`/reports`)
- Xem thống kê theo **Hôm nay** hoặc **7 ngày qua**: tổng số phút dùng máy, số lần truy cập bị hạn chế, danh sách **Ứng dụng dùng nhiều nhất** và **Trang web truy cập nhiều nhất**.
- Nút **🗑️ Xóa toàn bộ dữ liệu của con** giúp xóa ngay toàn bộ lịch sử hoạt động trên máy chủ và dưới máy con.

### 5. Trang Kết Nối Máy Mới (`/enroll`) & Bộ Mô Phỏng 2 Máy Con (`AgentSimulatorWidget`)
- Tại trang `/enroll`, phụ huynh tích xác nhận đồng ý và bấm **Tạo mã 8 ký tự** (có hiệu lực 10 phút).
- Khung bên phải màn hình cung cấp sẵn **2 máy tính mô phỏng độc lập (`Máy của con #1` và `Máy của con #2`)**:
  - Cho phép nhập mã 8 ký tự để ghép đôi từng máy vào tài khoản của mẹ.
  - Nhận lệnh Khóa / Mở khóa / Cộng 15 phút tức thì qua WebSocket.
  - Gửi hoạt động dùng máy mẫu và gửi lời nhắn xin thêm giờ từ từng máy con lên máy mẹ.

### 6. Trang Góc Của Con (`/child-view`)
- Giao diện thân thiện dành riêng cho trẻ để xem thời gian dùng máy trong ngày, số yêu cầu đã gửi và **Lịch sử thay đổi cài đặt của Bố Mẹ (`Audit Log`)**.
