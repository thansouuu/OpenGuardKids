# 🛡️ OpenGuard Kids: Agent (TV1): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV1 (Agent). Mục ghi **TV3** là phần giao diện, TV1 chỉ phối hợp.
> **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md).
> **Chỉ liệt kê việc chưa xong.** Việc đã xong (lỗi AG-01…AG-23, sửa giao diện trẻ không gọi thẳng backend/không dữ liệu mẫu/chống XSS, bộ đo DNS 50/50 · 0/20 · 234 mục · DoH 5/5 · HMAC, toàn bộ test tự động đạt 03/11) xem lịch sử git: `git log -- agent/readme.md`.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra/đo · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn.

---

## 0. Việc cấp bách nhất (hạn gợi ý: tối Thứ Tư 04/11)

| # | Trạng thái | Việc | Ghi chú |
|:-:|:-:|---|---|
| 0.1 | ☐ | **Hoàn tất gộp git.** Xung đột `Desktop_ui/main_desktop_view.py` đã giải quyết (giữ bản của toiladanhhaha, rồi sửa tiếp, xem mục 3) nhưng **chưa `git commit` gộp** | `git status` không còn `UU`; commit; `git push`. **Trước khi push:** commit `2b62d12` (local) có chứa `agent/data/ogk_storage.key`. Tệp đã được bỏ theo dõi và `agent/data/` đã vào `.gitignore`, nhưng khóa vẫn nằm trong lịch sử commit đó. Khóa này chỉ bảo vệ token của lần chạy thử trên máy bạn: xóa thư mục `agent/data/` rồi ghép đôi lại thì khóa mới được sinh, khóa cũ vô dụng |

---

## 1. Còn thiếu về mã (Agent)

| # | Mức | Việc | Chi tiết |
|:-:|:-:|---|---|
| 1.3 | ⚪ | Thưởng giờ khi hoàn thành nhiệm vụ (mức "CÓ THÌ TỐT", điểm thưởng) | Chưa có. Chỉ làm nếu còn thời gian |
| 1.4 | 🔴 | **Chốt chế độ chính sách hết hạn: `SAFE_EDUCATIONAL` / `FAIL_OPEN` / `FAIL_CLOSED`** | Mã đã có cả ba (`local_cache/cache_manager.py`). Đề yêu cầu nhóm **tự chọn và bảo vệ khi vấn đáp**. Họp nhóm chốt, đặt làm mặc định, ghi lý do vào báo cáo |
| 1.5 | 🔴 | **Bật watchdog F5** (`require_tray_report_seconds`, ví dụ 180 trong `service.py`) sau khi xác nhận biểu tượng khay báo đều | Hiện đang **tắt**. Bật rồi thử: tắt giao diện trẻ thì agent phải tự dừng sau hạn |

## 2. Cần kiểm tra trên **máy ảo Windows 10/11** (mã đã viết, chưa chạy thật)

Chụp snapshot máy ảo trước. Cần quyền Administrator. Tài khoản của trẻ là tài khoản thường. **Hạn gợi ý: Thứ Năm 05/11.** Ghi số đo vào `tools/acceptance/results/`.

| # | Mức | Kiểm tra | Cách làm | Kỳ vọng |
|:-:|:-:|---|---|---|
| 2.1 | 🔴 | Cài và gỡ dịch vụ | `.\scripts\install_service.ps1 -ServerUrl http://<ip>:8000` | `Get-Service OGKAgentService` = Running; gỡ xong DNS về DHCP |
| 2.2 | 🔴 | Agent chạy trong phiên của trẻ, trẻ không tắt được | Đăng nhập tài khoản trẻ; Task Manager → Details | `pythonw.exe` chạy dưới SYSTEM, Session 1 |
| 2.3 | 🔴 | Dịch vụ tự chạy lại | Kết thúc tiến trình bằng tài khoản admin | ≤ 10 giây sau tiến trình được chạy lại |
| 2.4 | 🔴 | **Khóa theo hạn mức** (đề: "đặt quota 3 phút, khóa đúng hạn") | `--enforce`; đặt quota 3 phút trên web; dùng trình duyệt | Cảnh báo 1 phút → ân hạn 60 giây → máy khóa |
| 2.5 | 🔴 | **Khóa ngoài khung giờ trong 5 giây** | Tắt ô 30 phút hiện tại trên lưới 7×48 | Khóa ≤ 5 giây, không ân hạn |
| 2.6 | 🔴 | Lệnh khẩn `LOCK_NOW`, `UNLOCK`, `ADD_TIME` ≤ 5 giây | Bấm trên web, bấm giờ | Có số đo |
| 2.7 | 🔴 | Chính sách đổi trên web có hiệu lực ≤ 60 giây | Lưu chính sách, bấm giờ tới khi `policy_version` đổi | Có số đo |
| 2.8 | 🔴 | **Sai số đếm giờ ≤ ±30 giây/giờ** | Bấm giờ tay 1 giờ so với `total_active_seconds` | Có số đo |
| 2.9 | 🔴 | **Chống lùi đồng hồ 3 giờ** | Chỉnh giờ Windows lùi 3 giờ | Quota không tăng, có ghi sự kiện (đã có test mô phỏng `process_monitor/test_monitor.py`; cần thử máy thật) |
| 2.10 | 🔴 | **Đổi tên `notepad.exe` thành `game.exe` vẫn nhận diện** | Đổi tên, chạy, xem log SHA-256 | Bị nhận diện, có cửa sổ giải thích |
| 2.11 | 🔴 | **DNS card mạng thật + trang giải thích chặn** | `--dns-port 53 --manage-dns --block-port 80` (admin); mở trình duyệt vào tên miền bị chặn | DNS = 127.0.0.1, thấy trang giải thích; `mail.google.com` vẫn vào được; tắt DoH trong trình duyệt khi thử |
| 2.12 | 🔴 | **SafeSearch kiểm chứng bằng trình duyệt** (đề: "bằng nslookup **và** trình duyệt") | Mở `google.com` sau khi đổi DNS | Có ảnh chụp |
| 2.13 | 🔴 | Trả DNS khi dừng agent | `Stop-Service OGKAgentService` | Card mạng về DHCP, vào mạng bình thường |
| 2.14 | 🔴 | ACL thư mục dữ liệu (`--strict-acl`) | Tài khoản trẻ đọc/ghi `<data_dir>` | Bị từ chối (trừ đọc `public\ipc.json`) |
| 2.15 | 🔴 | Ngoại tuyến rồi đồng bộ, không trùng sự kiện | Tắt backend, tạo sự kiện, bật lại | Server đếm đúng một lần (đã có trong `e2e_with_backend.py`; cần thử với web thật) |
| 2.16 | 🔴 | Nút "Xóa toàn bộ dữ liệu của con tôi" xóa cả server và bộ đệm agent | Bấm nút trên web; kiểm tra `/ipc/my-day` | Cả hai phía rỗng |
| 2.17 | 🟡 | HTTPS + ghim chứng chỉ với **server thật** | `OGK_PINNED_CERT_SHA256` hoặc `OGK_CA_FILE`; thử sai chứng chỉ | Kết nối đúng thì chạy, sai thì bị từ chối |
| 2.18 | 🟡 | RAM agent (mục tiêu < 40 MB) | Task Manager | Có số đo |

## 3. Giao diện máy con (`agent/tray_ui/Desktop_ui/`, của TV3): TV1 đã sửa các điểm vi phạm

TV3 đưa thư mục `Desktop_ui/` (ô nhỏ + cửa sổ chính bằng pywebview). Các điểm vi phạm đề đã được TV1 sửa ngày 03/11 (đã xóa khỏi bảng). Còn lại:

| # | Trạng thái | Nội dung |
|:-:|:-:|---|
| 3.1 | 🔍 mã đã có, chưa chạy thật | **Biểu tượng khay thật (NT1, F5).** `window_manager.start_optional_windows_tray_icon` dùng `pystray` (đã bắt buộc trong `requirements.txt`) và báo `POST /ipc/tray-status` mỗi 30 giây, **chỉ khi biểu tượng thật sự đang chạy**; thiếu pystray thì không báo giả. Test: `report_tray_visible` qua IPC thật đạt. Chưa mở cửa sổ pywebview + biểu tượng trên máy thật (cần chạy thử, xem 3.7) |
| 3.6 | 🔍 🔴 | **Toast + cửa sổ giải thích khi chặn (NT4) và thông báo khởi động (NT1):** mã đã viết (`child_view.NotificationWatcher` + `window_manager.start_notification_watcher`, poll `/ipc/notifications` mỗi 3 giây; toast qua biểu tượng khay; chặn/khóa/phụ huynh trả lời thì đưa cửa sổ lên, tối đa 1 lần / 20 giây). Logic có test tự động; **chưa xem được toast và cửa sổ nổi trên màn hình thật**: chạy thử (xem 3.7) rồi báo TV3 chỉnh hiển thị |
| 3.7 | 🔍 | **Chạy thử với agent thật + pywebview trên máy có màn hình:** agent chạy, ghép đôi, rồi `python -m tray_ui.Desktop_ui.desktop_ui`. Kiểm tra: đồng hồ còn lại, khóa/mở khóa, xin thêm giờ, **phụ huynh duyệt/từ chối thì dòng yêu cầu đổi trạng thái kèm lời nhắn (NT3)**, báo chặn nhầm, **toast khi vào trang bị chặn (NT4) và khi khởi động (NT1)**, ô nhỏ ↔ cửa sổ chính, biểu tượng khay. **Chưa mở cửa sổ thật trong phiên làm việc này** (chỉ test tự động) |
| 3.8 | ☐ | Cập nhật `Desktop_ui/Readme.md` (của TV3): lệnh chạy mới (`python -m tray_ui.Desktop_ui.desktop_ui`), ghi chú giao diện không còn dữ liệu mẫu |

## 4. Dữ liệu kiểm thử đề yêu cầu nộp (phần Agent)

Bộ đo ở `tools/acceptance/` (xem `tools/acceptance/README.md`). Phần DNS đã đo xong (kết quả ở `tools/acceptance/results/`); còn lại:

| # | Trạng thái | Việc | Kết quả (03/11, máy phát triển) |
|:-:|:-:|---|---|
| 4.9 | 🔍 | Độ trễ DNS | `dns_acceptance.py --mode proxy` đo trung vị 0,9 ms, p95 93,5 ms (n=70, gồm cả truy vấn bị chặn). Đo lại trên máy ảo với agent thật |

## 5. Tài liệu và báo cáo (phần Agent)

| # | Mức | Việc |
|:-:|:-:|---|
| 5.1 | 🔴 | Viết chương Agent trong báo cáo: kiến trúc (service SYSTEM + IPC), đếm giờ, DNS proxy, kiểm soát ứng dụng, đồng bộ (ghép đôi, heartbeat 60 giây, WebSocket, ngoại tuyến), bộ đệm cục bộ + ACL, chống chạy ẩn. Sườn có sẵn ở `BaoCao_Suon.md` (chương 5.2, 6.1) |
| 5.2 | 🔴 | Nêu rõ **hạn chế đã biết**: trẻ có quyền Administrator thì vượt được; Chrome/Edge dùng DoH có thể bỏ qua DNS proxy; một trẻ chỉ thuộc một tài khoản phụ huynh (đúng đề) |
| 5.3 | 🔴 | Ghi **phạm vi sử dụng hợp pháp** (đề yêu cầu có trong tài liệu) |
| 5.4 | 🔴 | Chuẩn bị vấn đáp cá nhân: ghép đôi, heartbeat, idempotency key, HMAC + chống hạ cấp phiên bản, ACL, vì sao DNS proxy chặn được tên miền con, chọn fail-open/closed |

---

## 6. Lịch gợi ý đến hạn chót (tự điều chỉnh)

| Thời điểm | Việc |
|---|---|
| Thứ Tư 04/11, tối | 0.1 (commit gộp, push); 3.7 (chạy giao diện thật); bắt đầu 1.1 |
| Thứ Năm 05/11, cả ngày | Mục 2 (máy ảo); 1.4 chốt với nhóm; 3.6 cùng TV3; 4.8 |
| Thứ Sáu 06/11, 12:00 | **Đóng băng mã.** Bật watchdog F5 (1.5) |
| Thứ Sáu 06/11, 12:00 → 20:00 | Chạy lại toàn bộ test; hoàn thiện báo cáo chương Agent; ảnh chụp và số đo |
| Thứ Sáu 06/11, **22:00** | **Nộp** |

## 7. Cách chạy và kiểm thử nhanh

- Chạy dự án: xem [start_project.md](../start_project.md). Giao diện máy con: `python -m tray_ui.Desktop_ui.desktop_ui` (agent phải đang chạy).
- Bộ test: `python test_agent_fixes.py`, `python test_child_view.py`, `python test_agent_full.py`, `python dns_proxy/test_dns.py`, `python process_monitor/test_monitor.py`, `python e2e_with_backend.py` (đặt `$env:PYTHONUTF8 = 1`).
- Agent mặc định ở **chế độ an toàn**: không khóa máy, không đổi DNS, không đổi ACL. Chỉ bật `--enforce`, `--manage-dns`, `--strict-acl` trên **máy ảo**.
- Không commit: `agent/data/` (đã vào `.gitignore`), `__pycache__/`, `.venv/`, `*.db*`.
