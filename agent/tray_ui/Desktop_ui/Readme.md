# OpenGuard Kids — Giao diện máy của trẻ (cửa sổ chính + ô nhỏ + biểu tượng khay)

Giao diện của trẻ chạy trên máy con, dùng `pywebview` (cửa sổ HTML) và `pystray` (biểu tượng dưới khay đồng hồ). **Giao diện không có dữ liệu mẫu**: mọi con số, danh sách và nút bấm đều lấy từ **agent đang chạy thật** qua IPC cục bộ `127.0.0.1`. Chưa có agent thì giao diện hiện thông báo rõ ràng và tự nối lại khi agent chạy.

## 1. Quy tắc thiết kế (đề bài yêu cầu, đừng phá)

- Giao diện **chỉ nói chuyện với agent qua IPC** (`<data_dir>\public\ipc.json` cho cổng + token). **Không** gọi thẳng backend, **không** đọc thẳng SQLite, **không** giữ token thiết bị.
- **Không** có nút "Gửi hoạt động mẫu" hay "Ngắt ghép đôi": trẻ không tự gỡ được sự quản lý của phụ huynh.
- Mọi dữ liệu từ agent đưa vào HTML phải qua `esc()` (chống XSS). Tiêu đề nhắc nhở/nhiệm vụ là **văn bản tự do** nên càng phải thoát.
- Tông màu xanh ngọc / cam ấm (`child_theme.py`); **không dùng đỏ cảnh báo** kiểu phần mềm gián điệp.
- Biểu tượng khay phải **thật sự hiển thị** (F5: nếu không hiện được thì agent tự dừng).

## 2. Cấu trúc

```text
agent/tray_ui/
├── child_view.py            # LOGIC dùng chung: đọc ipc.json, dựng trạng thái cho giao diện, NotificationWatcher (TV1)
├── ipc_server.py / ipc_client.py   # máy chủ IPC của agent + client (TV1)
├── tray_manager.py          # biểu tượng khay + chống lạm dụng F5 (TV1)
└── Desktop_ui/
    ├── desktop_ui.py        # điểm khởi chạy
    ├── agent_controller.py  # js_api cho JavaScript: get_state, add_reminder, start_focus, claim_task, ... (TV1)
    ├── window_manager.py    # ô nhỏ <-> cửa sổ chính, biểu tượng khay, toast + đưa cửa sổ lên khi bị chặn (TV1)
    ├── main_desktop_view.py # HTML/CSS/JS cửa sổ chính (TV2 vẽ)
    ├── mini_tray_view.py    # HTML ô nhỏ góc trái trên (TV2 vẽ)
    ├── child_theme.py       # bảng màu
    └── agent_state.py       # trạng thái rỗng ban đầu (không dữ liệu mẫu)
```

Phân vùng tệp để tránh xung đột git: `main_desktop_view.py`, `mini_tray_view.py` do **TV2**; phần còn lại do **TV1** (xem `backend/readme.md` mục 3.4).

## 3. Cài đặt và chạy

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent"
& ".\.venv\Scripts\Activate.ps1"
python -m pip install -r requirements.txt     # có pywebview, pystray, Pillow
$env:PYTHONUTF8 = 1

# 1) Chạy agent trước (cửa sổ khác), ghép đôi bằng mã 8 ký tự lấy ở web phụ huynh
python service.py --run --server http://127.0.0.1:8000 --verbose

# 2) Mở giao diện của trẻ (phải đang có màn hình)
python -m tray_ui.Desktop_ui.desktop_ui
```

> **Watchdog F5 đang bật:** phải mở giao diện của trẻ trong vòng **3 phút** sau khi chạy agent, nếu không agent tự dừng (đúng yêu cầu "không hiển thị được biểu tượng thì agent tự dừng"). Khi chỉ thử agent mà không mở giao diện, thêm `--no-tray-watchdog`.
> Chạy agent không kèm `--enforce` là **chế độ thử**: giao diện hiện dòng "chế độ thử" vì máy chưa bị khóa thật.

## 4. Những gì giao diện hiển thị (đều từ agent thật)

| Mục | Nguồn dữ liệu (IPC) |
|---|---|
| Thời gian giải trí còn lại, hôm nay đã dùng gì | `/ipc/status`, `/ipc/my-day` |
| Trang web / ứng dụng vừa bị chặn: lý do + ai đặt luật (NT4) | `/ipc/blocked` |
| Nhật ký thay đổi luật của Bố/Mẹ (NT5) | `/ipc/audit` |
| Yêu cầu của con và phản hồi của Bố/Mẹ: "Đang chờ / Đã duyệt / Từ chối" kèm lời nhắn (NT3) | `/ipc/requests` |
| Nhắc nhở "còn N phút cho việc X" (Bố/Mẹ đặt hoặc con tự đặt, chỉ lưu trên máy) | `/ipc/reminders` |
| Giờ tập trung (con tự bắt đầu / Bố/Mẹ đặt, đếm ngược) | `/ipc/status` (`focus`), `/ipc/focus` |
| Nhiệm vụ thưởng giờ và nút "Con đã xong" | `/ipc/tasks` |
| Mức giải trí Bố/Mẹ cho phép khi máy mất kết nối | `/ipc/status` (`offline_limit_minutes`) |
| Báo "Bố/Mẹ đã gỡ máy này" khi thiết bị bị thu hồi; ghép đôi lại bằng mã mới | `/ipc/status` (`device_revoked`), `/ipc/pair` |

Hàm gọi từ JavaScript (`window.pywebview.api.*`): `get_state`, `get_latest_state`, `pair_device`, `send_child_request`, `dismiss_notice`, `add_reminder`, `finish_reminder`, `claim_task`, `start_focus`, `stop_focus`, `minimize_to_mini_tray`. Mỗi hàm hành động trả `{ok, message?, state}`.

## 5. Thông báo (toast) và cửa sổ nổi

`window_manager.start_notification_watcher` hỏi agent mỗi 3 giây. Mọi thông báo mới hiện thành toast qua biểu tượng khay. Chặn ứng dụng/trang web, khóa máy, thu hồi thiết bị và phản hồi của Bố/Mẹ còn **đưa cửa sổ lên tiền cảnh** (tối đa 1 lần / 20 giây). Riêng chặn **ứng dụng**, agent còn tự hiện một hộp thoại giải thích luôn nằm trên cùng (tắt bằng `--no-block-popup`); chặn **web** thì trình duyệt thấy trang giải thích do agent phục vụ ở cổng 80/443 (xem `start_project.md`).

## 6. Kiểm thử

- Tự động: `python tests/test_child_view.py` (13 test) và `python tests/test_advanced_features.py` (dữ liệu + IPC cho giao diện).
- Bằng mắt (TV3): chạy theo `frontend/readme.md` mục 2B-I (I-19, I-20) và 2C.
