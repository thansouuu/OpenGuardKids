# OpenGuard Kids — Desktop UI & Mini Tray Hướng Dẫn Chạy Thử

Giao diện ứng dụng máy con (Child Agent) của hệ thống **OpenGuard Kids**, được xây dựng bằng Python `pywebview` kết hợp giao diện HTML/Tailwind CSS hiện đại. Ứng dụng hỗ trợ chế độ chạy ngầm thông minh: hiển thị ô nhỏ tại góc trái trên màn hình và chuyển đổi mượt mà sang giao diện điều khiển chính khi người dùng tương tác.

---

## 1. Cấu trúc thư mục

Các mã nguồn giao diện được tách modular hóa trong thư mục `Desktop_ui/`:

```text
agent/
└── tray_ui/
    ├── __init__.py
    ├── tray_manager.py          # Quản lý IPC & chống chạy ẩn (F5)
    └── Desktop_ui/
        ├── __init__.py          # Export package
        ├── agent_state.py       # Dữ liệu khởi tạo mẫu
        ├── agent_controller.py  # Điều phối logic IPC & API Bridge
        ├── mini_tray_view.py    # Giao diện HTML ô nhỏ (Góc trái trên)
        ├── main_desktop_view.py # Giao diện HTML cửa sổ chính
        ├── window_manager.py    # Quản lý cửa sổ & hiệu ứng ẩn/hiện
        └── desktop_ui.py        # Điểm khởi chạy chính (Entry point)
```

---

## 2. Yêu cầu hệ thống & Thư viện

Đảm bảo môi trường Python của bạn đã được cài đặt các thư viện phụ thuộc bắt buộc:

* Python `3.8+`
* `pywebview` (Hiển thị cửa sổ Desktop)
* `pystray` & `Pillow` (Tùy chọn: hiển thị icon phụ dưới khay hệ thống Windows)

Cài đặt nhanh qua pip:
```bash
pip install pywebview pystray pillow
```

---

## 3. Hướng dẫn chạy thử

Bạn có thể khởi chạy ứng dụng trực tiếp từ thư mục gốc của dự án bằng lệnh:

```bash
python agent/tray_ui/Desktop_ui/desktop_ui.py
```

Hoặc chạy dưới dạng module Python chuẩn:
```bash
python -m agent.tray_ui.Desktop_ui.desktop_ui
```

---

## 4. Các tính năng & Trải nghiệm tương tác

* **Ô nhỏ chạy ngầm góc trái trên**: Khi khởi động, một ô trạng thái nhỏ gọn, nền trắng sạch sẽ sẽ xuất hiện cố định ở góc trên bên trái màn hình (`x=16, y=16`), thông báo thời gian giải trí còn lại của trẻ theo thời gian thực.
* **Mở giao diện chính**: Nhấp chuột trực tiếp vào ô nhỏ hoặc bấm nút **"Mở App"** để ẩn ô nhỏ và mở ngay cửa sổ quản lý chính đầy đủ tính năng.
* **Thu về ô nhỏ**: Khi đang ở cửa sổ chính, bấm nút **"↖ Thu về ô nhỏ"** trên Header hoặc bấm nút đóng `X` để hệ thống tự động thu gọn ứng dụng trở lại ô nhỏ ở góc màn hình mà không làm tắt ngang ứng dụng.
* **Mô phỏng tính năng**: Giao diện tích hợp sẵn các tab chức năng chính (Xem thời gian hôm nay, Website bị chặn, Nhật ký & Báo cáo, Xin thêm giờ, Báo chặn nhầm) để phục vụ việc demo trực quan cho đồ án hoặc giảng viên.