# 🛡️ OpenGuard Kids (OGK) – "Người Bạn Đồng Hành"
> **Đồ án môn Mạng Máy Tính (MMT) - Khoa CNTT, HCMUS (ĐHQG-HCM)**  
> **Kiến trúc:** Monorepo (`agent/`, `backend/`, `frontend/`)  
> **Triết lý sản phẩm:** *"Công cụ đồng hành, bảo vệ và thấu hiểu - Không phải phần mềm gián điệp theo dõi lén"*

---

## 👥 Phân công nhiệm vụ nhóm (3 thành viên)

| Thành viên | Thư mục phụ trách | Trách nhiệm chính |
| :--- | :--- | :--- |
| **Thành viên 1 (Lead / Systems & Networks)** | [`agent/`](./agent/) | DNS Proxy cổng 53, Giám sát tiến trình & Screen-Time, Lưu trữ đệm Offline SQLite, Giao diện khay hệ thống (Tray UI). |
| **Thành viên 2 (Backend Dev)** | [`backend/`](./backend/) | FastAPI Server, REST API (Auth JWT, Device Pairing, Policies, Telemetry), Real-time WebSocket. |
| **Thành viên 3 (Frontend Dev)** | [`frontend/`](./frontend/) | React/Vue Web Dashboard cho Phụ huynh: Biểu đồ thời gian dùng máy, xem web bị chặn, duyệt yêu cầu của con. |

---

## 🧭 6 Tiêu chuẩn Đạo đức & Kỹ thuật cốt lõi (NT1 - NT6)
1. **NT1 (Thông báo minh bạch):** Hiển thị Tray Icon rõ ràng trên máy con, thông báo trước 10 phút, 5 phút, 1 phút khi sắp hết giờ.
2. **NT2 (Thu nhỏ dữ liệu - Data Minimization):** Chỉ lưu tên miền, tên file thực thi (`.exe`), thời lượng. **Tuyệt đối không chụp màn hình, không lưu phím gõ (NO keylogger), không lưu full URL.**
3. **NT3 (Quyền lên tiếng của trẻ - Voice & Agency):** Trẻ có nút bấm trực tiếp để gửi yêu cầu xin thêm 15 phút làm bài tập hoặc xin mở website học tập bị chặn nhầm.
4. **NT4 (Chặn giải thích được - Explainable Blocking):** Khi vào web bị chặn, hiện trang Block Page giải thích rõ lý do chặn thay vì báo lỗi mất mạng giả tạo.
5. **NT5 (Minh bạch hai chiều):** Trẻ được xem báo cáo thời gian của chính mình và xem nhật ký thay đổi luật của cha mẹ.
6. **NT6 (Miễn trừ vĩnh viễn - Permanent Whitelist):** Các dịch vụ công ích và giáo dục (`chinhphu.vn`, `111.vn`, `*.edu.vn`) không bao giờ bị chặn.

---

## 📂 Cấu trúc Repository
```text
OpenGuardKids/
├── .gitignore               # Cấu hình bỏ qua file rác khi commit
├── README.md                # Tài liệu tổng quan dự án (file này)
├── agent/                   # Mã nguồn OGK-Agent chạy trên máy tính Windows của con (5 phân hệ chuẩn Mục 2.2)
│   ├── dns_proxy/           # 1. Bộ lọc DNS cổng 53, SafeSearch, Chống DoH & Trang giải thích (127.0.0.1:8080)
│   ├── process_monitor/     # 2. Bộ theo dõi tiến trình, mã băm SHA-256, lịch tuần 7x48 & chống chỉnh giờ
│   ├── local_cache/         # 3. Kho dữ liệu cục bộ SQLite (WAL), mã hóa DPAPI/AES-GCM, ACL & hàng đợi F3
│   ├── sync_client/         # 4. Bộ đồng bộ Server: Ghép đôi 8 ký tự, TLS Pinning, HMAC-SHA256 & Heartbeat 60s
│   ├── tray_ui/             # 5. Giao diện khay hệ thống (Tray UI), chống chạy ẩn (F5) & kênh IPC bảo mật
│   ├── service.py           # Điểm vào điều phối hợp nhất (OGKAgentOrchestrator) & Windows Service (SCM)
│   └── test_agent_full.py   # Bộ kiểm thử tích hợp tự động toàn diện cho cả 5 phân hệ Agent
├── backend/                 # Mã nguồn Máy chủ FastAPI (Xem chi tiết tại backend/readme.md)
│   └── readme.md            # Đặc tả API và hướng dẫn cho Backend Dev
└── frontend/                # Mã nguồn Web Dashboard Phụ huynh (Xem chi tiết tại frontend/readme.md)
    └── readme.md            # Thiết kế màn hình, hướng dẫn và Mock Data cho Frontend Dev
```
