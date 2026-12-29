# 🖥️ OpenGuard Kids: Backend + UI/UX (TV2)

**Hạn: 20:00 Thứ Ba 10/11/2026. Đóng băng mã 12:00 Thứ Ba.** Cách chạy: [start_project.md](../start_project.md). Cấu trúc thư mục: [README.md](../README.md). Đề gốc: `docs/MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. Đặc tả giao thức / ERD / bảo mật: [docs/Báo cáo phần máy chủ.md](../docs/Báo cáo phần máy chủ.md).

## Việc của TV2

Backend đã xong. Việc còn lại là **viết lại UI/UX cho bớt "AI slop"** và **viết phụ báo cáo** (TV1 viết chính; phần TV2 viết nhóm thống nhất sau). **Toàn bộ kiểm thử do TV3 làm**; TV2 chỉ sửa lỗi TV3 báo.

1. **CN 08/11 tối:** `git pull origin main` lấy bản tái cấu trúc của TV1 (nhiều tệp đổi chỗ; sửa trên mã cũ sẽ xung đột). Tạo nhánh `ui-redesign`.
2. **Viết lại giao diện web phụ huynh** (`frontend/src/`) và **giao diện máy con** (`agent/tray_ui/Desktop_ui/main_desktop_view.py`, `mini_tray_view.py`), lấy các repo ở bảng dưới làm mẫu bố cục và luồng. Thứ tự: khung + bảng màu/phông (`index.css`, `layout/PortalShell.jsx`) → AuthPage → Tổng quan → Chính sách (lưới 7×48 + bảng ứng dụng) → Yêu cầu / Nhiệm vụ → Hoạt động / Nhật ký / Thiết bị → giao diện máy con. Trang nào chưa kịp thì giữ bản cũ nhưng dùng chung bảng màu và phông.
3. **Máy con còn thiếu 2 thứ:** dòng "Khi mất kết nối, Bố/Mẹ cho phép X phút" (`offlineLimitMinutes` có trong trạng thái nhưng chưa hiển thị) và báo "Bố/Mẹ đã gỡ máy này" (`agent.notice`).
4. **20:00 Thứ Hai 09/11: đẩy UI mới lên `main`** (`npx eslint .`, `npx vite build`, `python agent/tests/test_child_view.py` sạch) và báo TV3 để kiểm lại.
5. **Sáng Thứ Ba 10/11:** sửa lỗi TV3 báo; 12:00 đóng băng mã.
6. **Viết phụ báo cáo:** phần Server (cập nhật `baocao/Báo cáo phần máy chủ.md` theo cấu trúc mới `app/core`, `app/api`, `app/services`) và mô tả giao diện mới; gửi TV1 trước 18:00 Thứ Ba. Phạm vi cụ thể chốt trong nhóm.
7. **Quét bí mật trước khi nộp:** không `.env`, mật khẩu ứng dụng, `certs/`, `*.db` trong repo và lịch sử git; đổi mật khẩu ứng dụng nếu đã lộ.

## Tránh "AI slop"

| Dấu hiệu | Làm thay bằng |
|---|---|
| Gradient tím/xanh, kính mờ, bóng và góc bo giống hệt nhau ở mọi nơi | Một bảng màu riêng (xanh ngọc + cam ấm như máy con), tối đa 1 màu nhấn, chữ tương phản ≥ 4.5:1 |
| Emoji làm biểu tượng; câu chữ chung chung ("Chào mừng trở lại! 🚀") | Một bộ biểu tượng nét thống nhất; câu chữ gia đình: "Hôm nay con đã dùng 1 giờ 20 phút", "Có 2 yêu cầu đang chờ Bố/Mẹ" |
| Hàng thẻ số liệu giống nhau rồi biểu đồ mẫu | Mỗi trang trả lời một câu hỏi của phụ huynh (Tổng quan: "Hôm nay con thế nào, tôi cần làm gì?"; Chính sách: "Con được dùng gì, lúc nào?") |
| Dữ liệu mẫu đẹp, số vô nghĩa | Chỉ dữ liệu thật; trạng thái rỗng viết tử tế |
| Phông mặc định, cỡ chữ lộn xộn | Một cặp phông, thang cỡ chữ cố định (12/14/16/20/28), chữ số đều |
| Hiệu ứng trang trí vô nghĩa | Chuyển động chỉ để báo trạng thái; tôn trọng `prefers-reduced-motion` |
| Đỏ cảnh báo kiểu phần mềm gián điệp ở máy con | Cam/vàng, giọng khích lệ |

Tự kiểm mỗi trang: xóa logo đi, người xem có đoán được đây là app quản lý máy tính của trẻ không?

## Repo mẫu và thư viện

| Nguồn | Học gì |
|---|---|
| [KidShield Dashboard](https://github.com/KylixMedusa/kidshield-dashboard) (React + TS + Vite, MIT) | Bố cục bảng điều khiển lọc nội dung, hoạt động duyệt web |
| [FamBoard](https://gh.r-mj.com/zControl/famboard) (React + Tailwind + shadcn/ui) | Trang nhiệm vụ gia đình, phụ huynh duyệt, thưởng |
| [KidsTube Filter](https://gh.r-mj.com/limelightseychelles-git/KidsTube-filter) (Material-UI) | Luồng phụ huynh duyệt yêu cầu |
| [echska/ska](https://gh.r-mj.com/echska/ska) | Cấu trúc tối giản |
| [Radix UI](https://www.radix-ui.com/) · [shadcn/ui](https://ui.shadcn.com/) · [Headless UI](https://headlessui.com/) | Thành phần có sẵn ARIA (hộp thoại, tab, công tắc, thanh trượt). Đổi hết token để không ra giao diện mặc định |

Chỉ học bố cục, không chép nguyên; kiểm giấy phép trước khi lấy mã. Thêm thư viện mới thì báo nhóm trước, chạy `npm install --legacy-peer-deps` và `vite build`.

## Màn hình phải giữ (đổi trình bày, không đổi chức năng)


| # | Tính năng | Web phụ huynh | Giao diện máy con |
|:-:|---|---|---|
| NC-1 | Mức an toàn khi mất kết nối | Ô "Khi máy mất kết nối quá 7 ngày, giải trí tối đa ___ phút (ngày thường / cuối tuần)" trong trang chính sách, kèm giải thích | Dòng thông tin "Khi mất kết nối, Bố/Mẹ cho phép X phút" (từ `/ipc/status`) |
| NC-2 | **Mã QR cho TOTP** | `TotpSettings.jsx`: dựng mã QR từ `totp_uri` (thư viện QR nhẹ, ví dụ `qrcode`), giữ ô khóa nhập tay; khóa/QR chỉ hiện trong lúc thiết lập, không lưu trong trình duyệt | |
| NC-3 | Xuất báo cáo | Nút "Tải CSV" (gọi export) và "In / Lưu PDF" (trang in gọn, ẩn thanh điều hướng) ở trang báo cáo | |
| NC-4 | Nhắc nhở + nhắc nghỉ | Mục "Nhắc nhở": tạo/xóa nhắc nhở cho con ("còn N phút cho việc ___"); cấu hình nhắc nghỉ (sau ___ phút, nghỉ ___ phút) | Khung "Nhắc nhở của con": danh sách có đếm ngược ("Còn 25 phút: Làm bài Toán"), nút "Con đã xong", form tự đặt nhắc nhở (ghi rõ "chỉ trên máy này"); nhắc nhở của Bố/Mẹ không xóa được |
| NC-5 | Thông báo | Chuông + số chưa đọc ở thanh trên; danh sách thông báo, đánh dấu đã đọc | |
| NC-6 | Chế độ tập trung | Nút "Bắt đầu giờ tập trung" (chọn 15/30/60 phút hoặc nhập) và "Dừng" ở trang lệnh khẩn | Ô trạng thái "Đang giờ tập trung đến HH:MM" với đếm ngược; nút "Con muốn tập trung" (chọn phút); lý do chặn nêu rõ do chế độ tập trung và ai đặt |
| NC-7 | Nhiệm vụ + thưởng giờ | Trang "Nhiệm vụ": tạo/xóa nhiệm vụ (+phút thưởng), danh sách chờ duyệt (Duyệt/Từ chối + lời nhắn) | Danh sách nhiệm vụ của con, nút "Con đã xong" , hiển thị "Đã duyệt: +15 phút" hoặc lời nhắn từ chối |
| NC-8 | Gợi ý chính sách | Thẻ "Gợi ý" trong dashboard: văn bản + bằng chứng + nút "Áp dụng" (mở xác nhận trước khi `PUT /policy`) | |

## Ràng buộc của đề (không được làm mất)


| # | Việc | Ràng buộc phải giữ |
|:-:|---|---|
| A1 | Đổi bố cục, màu, kiểu chữ, biểu tượng, thành phần cho đồng bộ toàn hệ thống | Giữ đủ thành phần bắt buộc của đề: lưới lịch 7×48, dashboard 5 thành phần (biểu đồ ngày + tuần, top 10 ứng dụng, top 10 tên miền, số lần chặn, danh sách yêu cầu của trẻ), nhật ký kiểm toán có `ip_address` và giá trị cũ → mới, checkbox đồng ý khi ghép đôi, nút "Xóa toàn bộ dữ liệu" 2 bước, dùng được trên điện thoại. **Chừa chỗ** cho các màn hình mới ở mục 3.2 |
| A2 | Giao diện máy con: tông xanh ngọc/cam ấm, lời khích lệ | **Không dùng đỏ cảnh báo kiểu phần mềm gián điệp**; không dữ liệu mẫu; không nút "hoạt động mẫu" hay "ngắt ghép đôi"; mọi dữ liệu đi qua IPC (không gọi thẳng backend, không đọc thẳng SQLite, không giữ token thiết bị) |
| A3 | Chống XSS khi viết lại HTML của giao diện máy con | Mọi dữ liệu từ agent vào `innerHTML` phải qua `esc()` (xem `main_desktop_view.py`); tiêu đề nhắc nhở/nhiệm vụ là **văn bản tự do** nên càng phải thoát; không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền |
| A4 | Chỉ sửa **phần trình bày**; logic nằm ở `agent_controller.py`, `child_view.py`, `window_manager.py` (TV1 giữ) | Trước khi sửa `main_desktop_view.py`, **lấy bản `main` mới nhất** (vừa được sửa chống XSS, bỏ dữ liệu mẫu, thêm trạng thái yêu cầu và toast) để không ghi đè |
| A5 | Báo cáo chỉ hiển thị tên miền cấp hai và tên `.exe` (NT2) | Không đưa URL đầy đủ hoặc tiêu đề cửa sổ vào bất kỳ màn hình nào |

Mọi dữ liệu từ agent vào HTML phải qua `esc()`; không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền; chỉ hiển thị tên miền cấp hai và tên `.exe` (NT2).

## Quy tắc git

- Phân vùng: `backend/` và `frontend/src/` là của TV2; `agent/` là của TV1 (trừ `main_desktop_view.py`, `mini_tray_view.py` là của TV2); `frontend/readme.md` và `tools/acceptance/` của TV3. Không sửa tệp của người khác; cần thì báo.
- Mỗi người một nhánh, `git pull origin main` trước khi bắt đầu và trước khi đẩy; chạy test phần mình. Không định dạng lại cả tệp. Xung đột thì hỏi chủ tệp, không chọn bừa.
- Trước khi sửa `main_desktop_view.py`, lấy `main` mới nhất.

## Chạy

`cd backend`, kích hoạt `agent\.venv`, `pip install -r requirements.txt`, `python main.py` (thiếu khóa bí mật thì đặt `OGK_ENV=lab`). Kiểm thử: `python tests/test_backend.py`.
