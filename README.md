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

## 🗓️ Phân công đến 20:00 Thứ Ba 10/11/2026 (đóng băng mã 12:00 Thứ Ba)

| Thành viên | Việc chính | Chi tiết |
|---|---|---|
| **TV1 (Agent)** | Viết báo cáo; đẩy bản tái cấu trúc lên `main`; hỗ trợ máy ảo, sửa lỗi agent; kịch bản demo; gói nộp | [agent/readme.md](./agent/readme.md) |
| **TV2 (Backend + UI)** | Viết lại UI/UX web + máy con cho bớt "AI slop" (đẩy `main` 20:00 Thứ Hai 09/11) theo các repo mẫu; viết phụ báo cáo (phần Server, giao diện) | [backend/readme.md](./backend/readme.md) |
| **TV3 (Frontend / tester)** | Clone mới và chạy thử từ đầu; kiểm lại 7 lỗi tester đã báo; kiểm các tính năng nâng cao mới bổ sung; kết quả và ảnh gửi TV1 | [frontend/readme.md](./frontend/readme.md) |

**Việc chung:** mọi người `git pull` bản tái cấu trúc trước khi sửa tiếp; quét bí mật (`.env`, mật khẩu ứng dụng, `*.db`, `certs/`) trước khi nộp; bảng đóng góp từng người khớp `git shortlog -sn`; đọc phần của hai người kia để trả lời vấn đáp chéo.

---

## 📂 Cấu trúc Repository

```text
OpenGuardKids/
├── README.md · PRIVACY.md · start_project.md      # tổng quan · chính sách dữ liệu · cách chạy cả dự án
├── baocao/                                         # báo cáo (LaTeX, PDF, ảnh, bảng phân loại, kịch bản demo, nhật ký AI, phụ lục)
├── docs/                                          # tài liệu: đề bài (.docx), đặc tả server, ghi chú vấn đáp
│
├── backend/                  # OGK-Server (FastAPI + SQLite). Chạy: python main.py  |  uvicorn main:app
│   ├── main.py               # điểm vào mỏng, re-export app.main:app
│   ├── app/
│   │   ├── main.py           # lắp ráp ứng dụng: vòng đời, router, health, tham số chạy HTTP/HTTPS
│   │   ├── middleware.py     # giới hạn tần suất, CORS, header bảo mật + ép HTTPS
│   │   ├── workers.py        # tác vụ nền: dọn dữ liệu 90 ngày, quét thiết bị ngoại tuyến
│   │   ├── models.py · schemas.py   # bảng CSDL (SQLAlchemy) · mô hình dữ liệu vào/ra (Pydantic)
│   │   ├── core/             # config (khóa bí mật), database, security (mật khẩu, JWT, HMAC, TOTP), rate_limit
│   │   ├── api/              # router theo nghiệp vụ: auth, enroll, policy, telemetry, reports, features
│   │   └── services/         # mailer (SMTP), notify (thông báo), ws_manager (WebSocket lệnh khẩn)
│   ├── scripts/gen_cert.py   # sinh chứng chỉ TLS tự ký
│   ├── tests/test_backend.py # kiểm thử tự động toàn bộ server
│   └── requirements.txt · .env.example
│
├── agent/                    # OGK-Agent (Windows): điểm vào service.py
│   ├── service.py            # CLI + khai báo dịch vụ Windows; mã lõi nằm ở agent_core/
│   ├── agent_core/           # orchestrator (+ events, ipc_handlers, status), session_launcher, windows_service, settings
│   ├── dns_proxy/            # bộ lọc DNS, luật, trang giải thích chặn, tường lửa DoH
│   ├── process_monitor/      # theo dõi cửa sổ, phân loại ứng dụng SHA-256, đếm giờ / giới nghiêm / nghỉ giải lao
│   ├── local_cache/          # SQLite WAL: cache_manager + các kho (policy, event, request, feature, audit), DPAPI/AES-GCM, ACL
│   ├── sync_client/          # đồng bộ server: transport, pairing, policy_sync (HMAC), heartbeat, extras, WebSocket, TLS pinning
│   ├── features/             # giờ tập trung, nhắc nhở
│   ├── tray_ui/              # IPC (ipc_server / ipc_client), khay hệ thống, giao diện trẻ (Desktop_ui/)
│   ├── scripts/              # cài / gỡ dịch vụ Windows
│   └── tests/                # test_agent_fixes, test_advanced_features, test_tester_fixes, test_child_view, test_dns, test_monitor, e2e_with_backend
│
├── frontend/                 # Web phụ huynh (React 19 + Vite + Tailwind)
│   └── src/
│       ├── main.jsx · App.jsx        # gốc ứng dụng, trạng thái và gọi API
│       ├── layout/                   # ParentPortal (điều hướng), PortalShell (khung trang)
│       ├── pages/                    # mỗi màn hình một tệp
│       ├── components/               # schedule · policies · advanced · security · notifications · charts
│       ├── hooks/ · services/        # logic giao diện · lời gọi API (api, ogkApi, ogkAdapter)
│
└── tools/acceptance/         # công cụ đo nghiệm thu DNS (F2)
```

**Nguyên tắc tổ chức:** mỗi thư mục là một trách nhiệm; tệp lớn được tách theo nhóm chức năng (mixin / module); điểm vào (`main.py`, `service.py`) chỉ lắp ráp. Cách chạy và kiểm thử từng phần: xem [start_project.md](./start_project.md).
