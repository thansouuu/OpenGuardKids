# 🎨 OpenGuard Kids: Frontend, giao diện trẻ (tray UI) & kiểm thử nghiệm thu (TV3): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV3 (giao diện trẻ, tray, kiểm thử, báo cáo). Web phụ huynh (`frontend/src/`) do TV2 sửa lỗi, TV3 rà soát.
> **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md).
> Nội dung cũ của file này (kế hoạch M0–M3, bảng lỗi FE-01…FE-11, bảng 17 tiêu chí nghiệm thu) còn trong lịch sử git: `git log -- frontend/readme.md`. Bảng 17 tiêu chí được giữ lại ở mục 3. **Chỉ liệt kê việc chưa xong**; đã xong: ESLint 0 lỗi + build sạch, gỡ hoạt động mẫu/ngắt ghép đôi/dữ liệu mẫu/gọi thẳng backend khỏi giao diện trẻ, rà tên miền cấm.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra/đo · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn.

**Hiện trạng (đối chiếu code ngày 03/11):** `ChildAgent.jsx` và `mockData.js` đã được gỡ khỏi web (agent giả không còn); các lỗi FE-01…FE-07, FE-09, FE-10 đã sửa; web có lưới lịch 7×48, biểu đồ (`Charts.jsx`), top 10, duyệt yêu cầu, lệnh khóa/mở khóa/`ADD_TIME`, nút xóa dữ liệu, chế độ mobile. Giao diện trẻ nằm ở `agent/tray_ui/Desktop_ui/` (pywebview). Phần dưới liệt kê **chỉ những gì còn thiếu hoặc chưa kiểm chứng**.

---

## 0. Việc cấp bách nhất (hạn gợi ý: tối Thứ Tư 04/11)

| # | Trạng thái | Việc | Ghi chú |
|:-:|:-:|---|---|
| 0.1 | ☐ | Phối hợp TV1 **hoàn tất gộp git** (xung đột `main_desktop_view.py` đã giải quyết, chưa commit gộp) | Xem `agent/readme.md` mục 0.1, **có lưu ý về `ogk_storage.key` trước khi push** |
| 0.3 | ☐ | `BaoCao_OpenGuardKids.tex` là tệp **chưa theo dõi** trong git (`??`). Xác nhận ai viết, có đưa vào repo không | Tránh hai người viết hai báo cáo khác nhau; sườn chung là `BaoCao_Suon.md` |

## 1. Giao diện trẻ và biểu tượng khay (`agent/tray_ui/Desktop_ui/`)

Ngày 03/11 TV1 đã sửa các điểm vi phạm trong thư mục của TV3 (chi tiết ở `agent/readme.md` mục 3). **TV3 cần đọc lại mã mới trước khi sửa tiếp** để không ghi đè.

| # | Mức | Trạng thái | Việc | Ghi chú |
|:-:|:-:|:-:|---|---|
| 1.1 | 🔴 | 🔍 mã đã có, chưa chạy thật | **Biểu tượng khay thật, luôn hiển thị (NT1)** và báo `POST /ipc/tray-status` (F5) | `window_manager.start_optional_windows_tray_icon` dùng `pystray` (đã bắt buộc trong `requirements.txt`), báo mỗi 30 giây chỉ khi biểu tượng thật sự chạy. **Cần chạy thử trên máy có màn hình**; sau đó TV1 bật watchdog F5 (`agent/readme.md` 1.5) |
| 1.2 | 🔴 | 🔍 | **Thông báo khi agent khởi động (NT1)** | TV1 đã nối: `start_notification_watcher` hiện toast `STARTUP_NT1` khi giao diện mở. Cần xem trên màn hình thật; chỉnh câu chữ/giọng thân thiện nếu cần |
| 1.3 | 🔴 | 🔍 | **Cửa sổ giải thích khi chặn ứng dụng/trang web (NT4):** lý do + ai đặt luật, hiện **ngay lúc chặn** | TV1 đã nối: poll `/ipc/notifications`, có chặn mới thì toast + đưa cửa sổ lên (tối đa 1 lần / 20 giây). **Việc của TV3:** kiểm tra bằng mắt (vào tên miền bị chặn, xem toast và danh sách lý do/người đặt luật); nếu muốn một hộp thoại riêng thay vì đưa cửa sổ lên thì sửa trong `window_manager.start_notification_watcher` |
| 1.7 | 🔴 | 🔍 | **Nhật ký thay đổi luật (NT5)** và **"Hôm nay con đã dùng gì"** bằng ngôn ngữ đơn giản + hình minh họa | Dữ liệu thật từ `/ipc/audit`, `/ipc/my-day` (đã nối). Cần xem bằng mắt: trạng thái rỗng thân thiện, có hình minh họa |
| 1.8 | 🔴 | 🔍 | **Hiển thị phản hồi của phụ huynh với yêu cầu của trẻ (NT3)** | TV1 đã thêm `GET /ipc/requests`; `requestsHistory` nay có `status` (PENDING/APPROVED/REJECTED) và `parentReply`. Có test đầu-cuối với backend thật. Cần xem bằng mắt: dòng yêu cầu đổi sang "Đã duyệt"/"Từ chối" kèm lời nhắn |
| 1.9 | 🟡 | 🔍 | Phong cách: tông xanh ngọc / cam ấm, lời khích lệ; **không dùng đỏ cảnh báo kiểu phần mềm gián điệp** | Thông báo lỗi/cảnh báo đã đổi sang cam/vàng. Rà lại toàn giao diện |
| 1.10 | 🔍 | 🔍 | Chạy `python -m tray_ui.Desktop_ui.desktop_ui` (từ thư mục `agent`) với agent thật đã ghép đôi; kiểm tra đồng hồ, khóa, xin thêm giờ, báo chặn nhầm, thông báo | Chưa mở cửa sổ thật; ảnh chụp cho báo cáo |
| 1.11 | ☐ | ☐ | Cập nhật `Desktop_ui/Readme.md` (của TV3): lệnh chạy mới, ghi chú giao diện không còn dữ liệu mẫu | |

## 2. Web phụ huynh (`frontend/src/`): cần kiểm tra và bổ sung

| # | Mức | Việc | Ghi chú |
|:-:|:-:|---|---|
| 2.1 | 🔍 mã đã có, chưa thử trên trình duyệt | **Giao diện TOTP (điểm cộng):** bật/tắt 2 lớp, hiện khóa thiết lập, xác nhận mã; ô nhập mã 6 số ở form đăng nhập | `components/TotpSettings.jsx` (trang "Kết nối Thiết bị"), `ParentPortal.jsx`, `App.jsx`, `ogkAdapter.js` (`totpEnabled`). ESLint và build sạch. **Chưa có mã QR** (không có thư viện QR): hiển thị khóa để nhập thủ công vào Authenticator. Cần thử đủ luồng trên trình duyệt: bật → đăng xuất → đăng nhập có mã → tắt |
| 2.2 | 🔍 | **Biểu đồ dùng dữ liệu thật** (đề: biểu đồ thời lượng **theo ngày và theo tuần**) | Chạy web với backend + agent có dữ liệu, kiểm tra từng biểu đồ trong `ParentPortal.jsx`, `Charts.jsx`; chuyển được ngày/tuần (`period=day|week`) |
| 2.3 | 🔍 | **Dashboard đủ 5 thành phần (F3 BẮT BUỘC):** biểu đồ ngày + tuần, top 10 ứng dụng, top 10 tên miền, số lần bị chặn, danh sách yêu cầu của trẻ | Ảnh chụp từng thành phần |
| 2.4 | 🔍 | **Nhật ký kiểm toán hiển thị cột `ip_address` và giá trị cũ → mới (F4)**; **checkbox bắt buộc** cho sự đồng ý theo Nghị định 13/2023 khi ghép đôi; nút **"Xóa toàn bộ dữ liệu của con tôi"** (xác nhận 2 bước); nút **+15 phút** | Các mục này được ghi "đã sửa" ở FE-03; **xác nhận lại bằng mắt trên giao diện** |
| 2.5 | 🔍 | Lưới lịch 7×48 và bảng quy tắc ứng dụng thật sự **lưu được** (`PUT /policy/{child_id}`) và agent áp dụng | Đổi một ô, chờ ≤ 60 giây, kiểm tra `policy_version` ở `/ipc/status` |
| 2.6 | 🔍 | Quy tắc ứng dụng có mã băm thật (`Get-FileHash game.exe -Algorithm SHA256`); preset 6–11 tuổi dùng đúng khóa danh mục của backend (`social`, `games`, `entertainment`) | Lỗi FE-06, FE-07 đã sửa; thử thật |
| 2.7 | 🔍 | **Giao diện điện thoại** (đề: dashboard phải dùng được trên trình duyệt điện thoại) | Chế độ giả lập thiết bị trong Chrome DevTools; chụp ảnh |
| 2.8 | 🔍 | WebSocket phía phụ huynh (nếu có) và hiển thị trạng thái thiết bị trực tuyến/ngoại tuyến | Kiểm tra khi tắt agent |
| 2.10 | 🔴 | **NT2 trên màn hình báo cáo:** chỉ hiện tên miền cấp hai và tên `.exe`, không URL đầy đủ, không tiêu đề cửa sổ | |
| 2.11 | 🟡 | FE-04 (JWT trong `localStorage`): khi backend chạy HTTPS thì chuyển sang cookie HttpOnly + `withCredentials`; nếu giữ nguyên thì ghi rõ rủi ro trong báo cáo | |
| 2.12 | 🟡 | FE-11: web phụ huynh tự làm mới mỗi 10 giây (polling) | Chấp nhận được; ghi rõ trong báo cáo |
| 2.13 | 🟡 | **Tái cấu trúc** (đề nhóm chọn backend **hoặc** frontend): tách `ParentPortal.jsx` (~2300 dòng) thành trang và component; gom lời gọi API vào `services/` | Commit bắt đầu bằng `[REFACTOR-FE]` |

## 2B. Kiểm thử thủ công do TV3 làm (nhận từ readme Agent và Backend)

Các mục dưới đây là việc **chạy tay rồi ghi kết quả**, không thể kiểm bằng test tự động. TV3 làm thay vai tester; người viết (TV1/TV2) hỗ trợ khi cần bật cờ hoặc đọc log. Ghi kết quả (đạt/không đạt, số đo, ảnh chụp) vào `tools/acceptance/results/` và bảng mục 3. **Chi tiết cách làm từng mục nằm ở readme gốc** (cột "Mục" trỏ tới số mục đó). Trước khi test: lấy bản `main` mới nhất, chạy `start_project.md`, chụp snapshot máy ảo.

### Từ `agent/readme.md`: chạy trên **máy ảo Windows 10/11** (cần Administrator; tài khoản trẻ là tài khoản thường)

| Mục | Việc kiểm tra | Kết quả cần ghi |
|:-:|---|---|
| 2.1 | Cài/gỡ dịch vụ (`install_service.ps1`, `uninstall_service.ps1`) | `Get-Service OGKAgentService` = Running; gỡ xong DNS về DHCP |
| 2.2 | Agent chạy trong phiên của trẻ, trẻ không tắt được | Ảnh Task Manager (SYSTEM, Session 1) |
| 2.3 | Dịch vụ tự chạy lại sau khi bị kết thúc | Số giây (≤ 10) |
| 2.4 | **Khóa theo hạn mức** (quota 3 phút) | Cảnh báo 1 phút → ân hạn 60 giây → khóa; ghi giờ |
| 2.5 | **Khóa ngoài khung giờ** trong ≤ 5 giây | Số giây |
| 2.6 | Lệnh khẩn `LOCK_NOW`, `UNLOCK`, `ADD_TIME` ≤ 5 giây | Số giây từng lệnh |
| 2.7 | Đổi chính sách trên web có hiệu lực ≤ 60 giây | Số giây |
| 2.8 | **Sai số đếm giờ ≤ ±30 giây/giờ** | So bấm giờ tay 1 giờ với `total_active_seconds` |
| 2.9 | **Chống lùi đồng hồ 3 giờ** | Quota không tăng, có ghi sự kiện |
| 2.10 | Đổi tên `notepad.exe` thành `game.exe` vẫn nhận diện | Ảnh log SHA-256 + cửa sổ giải thích |
| 2.11 | **DNS card mạng thật + trang giải thích chặn** | Ảnh trang chặn; `mail.google.com` vẫn vào được (tắt DoH trong trình duyệt khi thử) |
| 2.12 | **SafeSearch bằng trình duyệt** (đề: `nslookup` **và** trình duyệt) | Ảnh |
| 2.13 | Dừng agent thì DNS card mạng về DHCP | Vào mạng bình thường |
| 2.14 | ACL thư mục dữ liệu (`--strict-acl`) | Tài khoản trẻ bị từ chối ghi/đọc (trừ `public\ipc.json`) |
| 2.15 | Ngoại tuyến rồi đồng bộ, không trùng sự kiện (thử với **web thật**) | Server đếm đúng một lần |
| 2.16 | Nút "Xóa toàn bộ dữ liệu của con tôi" xóa cả server và bộ đệm agent | Hai phía rỗng (`/ipc/my-day`) |
| 2.17 | HTTPS + ghim chứng chỉ với server thật (🟡) | Đúng thì chạy, sai chứng chỉ bị từ chối |
| 2.18 | RAM agent < 40 MB (🟡) | Ảnh Task Manager |
| 3.7 | **Chạy giao diện trẻ thật** (`python -m tray_ui.Desktop_ui.desktop_ui`, máy có màn hình): đồng hồ còn lại, khóa/mở khóa, xin thêm giờ, báo chặn nhầm, ô nhỏ ↔ cửa sổ chính, biểu tượng khay | Ảnh từng màn hình |
| 3.6 | **Toast + cửa sổ nổi khi bị chặn (NT4) và khi khởi động (NT1)**; **phụ huynh duyệt/từ chối thì dòng yêu cầu đổi trạng thái kèm lời nhắn (NT3)** | Ảnh; ghi chỗ cần TV1 chỉnh |
| 4.9 | Độ trễ DNS với agent thật (`dns_acceptance.py --mode proxy`) | Trung vị, p95 |

### Từ `backend/readme.md`: chạy trên máy phát triển với web thật

| Mục | Việc kiểm tra | Kết quả cần ghi |
|:-:|---|---|
| 2.1 | **HTTPS + chứng chỉ tự ký + ghim chứng chỉ cho agent** (`gen_cert.py`, `OGK_PINNED_CERT_SHA256`) | Đúng chứng chỉ chạy, sai bị từ chối |
| 2.2 | Cookie phiên khi chạy HTTPS: HttpOnly, **Secure**, SameSite=Lax; hết hạn 12 giờ; đăng xuất hủy phiên **phía server** | Ảnh DevTools; gọi lại API bằng cookie cũ phải 401 |
| 2.3 | **Tự xóa dữ liệu > 90 ngày** | Sự kiện cũ bị xóa (tiêu chí 15) |
| 2.4 | **`DELETE /children/{id}/data`** xóa server và agent nhận `WIPE_LOCAL_CACHE` | Hai phía rỗng (tiêu chí 14) |
| 2.5 | **Chống IDOR:** phụ huynh A đụng dữ liệu trẻ của B ở mọi endpoint (policy, reports, audit, commands, requests, children/data) | Bảng endpoint ↔ mã trả về (phải 403/404) |
| 2.6 | Vai trò `child-view` chỉ đọc (thử `PUT /policy`, `POST /commands/.../urgent` bằng `child_view_token`) | Phải bị từ chối |
| 2.7 | **Thu hồi thiết bị** (`/enroll/revoke/{device_id}`) | Token cũ bị từ chối ở HTTP và WebSocket; agent dừng đồng bộ |
| 2.9 | Độ trễ lệnh khẩn ≤ 5 giây, chính sách ≤ 60 giây (đo cùng mục Agent 2.6, 2.7) | Số đo |
| 2.10 | **Tấn công tần suất:** 20 lần đăng nhập/phút/IP; 10 lần ghép đôi/phút; khóa 15 phút sau 5 lần sai | Số liệu "trước/sau" cho báo cáo |
| 1.3 | Dữ liệu báo cáo đủ vẽ **biểu đồ theo ngày và theo tuần** (hay chỉ có tổng) | Báo TV2 nếu thiếu chuỗi theo ngày |
| 1.4 | `ip_address` trong nhật ký kiểm toán không tin `X-Forwarded-For` do client gửi | Thử gửi header giả; IP ghi phải là IP thật |

**Quy ước báo lỗi:** mỗi lỗi ghi *bước tái hiện – kết quả thực tế – kết quả mong đợi – ảnh/log* và gửi đúng người (Agent → TV1, Backend/giao diện web → TV2). Không tự sửa mã của người khác khi chưa báo.

---

## 3. Bộ đo nghiệm thu: `tools/acceptance/`

**Đã có phần DNS** (TV1 dựng 03/11): `dns_acceptance.py`, `dnsq.py`, `data/` (50 + 20 + 5 tên miền), `results/`, `README.md`. Các tiêu chí còn lại (khóa, đếm giờ, lùi đồng hồ, độ trễ lệnh khẩn, ACL, RAM) cần **máy ảo Windows**, chạy cùng TV1 (hạn gợi ý: Thứ Năm 05/11); TV3 viết thêm script/bảng ghi kết quả cho các mục đó. Quy tắc dữ liệu: chỉ dùng địa chỉ công khai, an toàn (miền `example`, miền trường học, báo điện tử); **tuyệt đối không dùng tên miền người lớn**. Bộ mẫu theo phụ lục đề: giáo dục 20, giải trí phù hợp lứa tuổi 10, mạng xã hội 8, trò chơi 7, điểm cuối DoH 5, miền mô phỏng cần chặn 10.

| # | Tiêu chí | Cách đo | Cần agent thật | Kết quả |
|---|---|---|:-:|---|
| 1 | F1: quota 3 phút, máy khóa đúng hạn | Đặt `weekday_limit` = 3, dùng ứng dụng giải trí, bấm giờ | ✔ | ☐ |
| 2 | F1: ngoài khung lịch tuần, khóa trong 5 giây | Tắt ô 30 phút hiện tại, đo | ✔ | ☐ |
| 3 | F1: sai số đếm giờ ≤ ±30 giây/giờ | So với đồng hồ bấm tay | ✔ | ☐ |
| 4 | F1: cảnh báo 10/5/1 phút + ân hạn 60 giây | Quan sát toast và thời điểm khóa | ✔ | ☐ |
| 5 | F1: lùi đồng hồ 3 giờ, quota không tăng, có ghi sự kiện | Chỉnh giờ Windows | ✔ | ☐ |
| 6 | F2: đổi `notepad.exe` thành `game.exe` vẫn nhận diện | Đổi tên, chạy, xem log SHA-256 | ✔ | ☐ |
| 9 | F2: ép SafeSearch | `nslookup` **và** mở `google.com` bằng trình duyệt | ✔ | ☐ |
| 10 | F4: đổi chính sách trên web tới agent ≤ 60 giây | Đo từ lúc bấm lưu | ✔ | ☐ |
| 11 | F4: lệnh khẩn (khóa, +15 phút) ≤ 5 giây | Bấm nút, đo | ✔ | ☐ |
| 13 | 2.3: ngắt mạng, đệm sự kiện, đồng bộ lô không trùng | Ngắt backend, tạo sự kiện, nối lại, đếm trên server | ✔ | ☐ |
| 14 | F3: nút "Xóa toàn bộ dữ liệu" xóa cả server và bộ đệm agent | Bấm nút, kiểm tra hai phía | ✔ | ☐ |
| 15 | F3: tự xóa dữ liệu > 90 ngày | Chèn sự kiện cũ, chạy tác vụ dọn | — | ☐ |
| 16 | F5: tài khoản trẻ không thuộc Administrators; thư mục agent chỉ SYSTEM/Administrators được ghi | `whoami /groups`, `icacls` | ✔ | ☐ |
| 17 | Hiệu năng: độ trễ DNS, RAM agent (< 40 MB), thời gian lệnh khẩn | Script đo, Task Manager | ✔ | ☐ |

Số đo DNS mới nhất nằm ở `tools/acceptance/results/` (ghi ngày giờ và tên máy). Độ trễ đo trên máy phát triển, **cần đo lại trên máy ảo** với agent thật; các số cũ ngày 30/10 không dùng nữa.

## 4. Báo cáo: TV3 giữ sườn và tổng hợp

| # | Mức | Việc |
|:-:|:-:|---|
| 4.1 | 🔴 | Hoàn thiện báo cáo từ `BaoCao_Suon.md`: mỗi chương có người viết; các chỗ `[ĐIỀN]` bổ sung số đo thật |
| 4.2 | 🔴 | Bảng NT1…NT6 ↔ tính năng ↔ nơi hiện thực; bảng yêu cầu F1…F5 ↔ đã làm/chưa làm (lấy từ README ba phần) |
| 4.3 | 🔴 | **Ảnh chụp màn hình (làm cuối, sau khi mã đóng băng):** dashboard (đủ 5 thành phần), lưới lịch, duyệt yêu cầu, nhật ký kiểm toán, giao diện trẻ, trang giải thích chặn, biểu tượng khay |
| 4.4 | 🔴 | Kết quả đo ở mục 3 đưa vào chương "Kiểm thử và đánh giá" |
| 4.5 | 🔴 | Phạm vi sử dụng hợp pháp, hạn chế đã biết, hướng phát triển |
| 4.6 | 🔴 | Bảng phân công và đóng góp từng thành viên (khớp với vấn đáp cá nhân) |

## 5. Lịch gợi ý đến hạn chót (tự điều chỉnh)

| Thời điểm | Việc |
|---|---|
| Thứ Tư 04/11, tối | Mục 0; bắt đầu 1.1, 1.2, 1.3; dựng khung `tools/acceptance/` |
| Thứ Tư 04/11, sau 20:00 | Lấy bản `main` TV2 vừa đẩy (giao diện mới); bắt đầu kiểm thử thủ công mục 2B (phần Backend và web trước) |
| Thứ Năm 05/11, cả ngày | Mục 1 xong; chạy bộ đo (mục 3) cùng TV1 trên máy ảo; mục 2 và 2B kiểm tra bằng mắt / chạy tay |
| Thứ Sáu 06/11, 12:00 | **Đóng băng mã.** Bắt đầu chụp ảnh màn hình |
| Thứ Sáu 06/11, 12:00 → 20:00 | Hoàn thiện báo cáo; rà checklist dưới đây; push |
| Thứ Sáu 06/11, **22:00** | **Nộp** |

## 6. Rà soát trước khi nộp

- [ ] Console trình duyệt sạch; `npx eslint .` không lỗi; không `console.log` debug.
- [ ] Không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền (chống XSS).
- [ ] Không có tên miền người lớn hay cờ bạc thật trong mã, dữ liệu mẫu và ảnh chụp.
- [ ] Trang báo cáo chỉ hiển thị tên miền cấp hai và tên `.exe`.
- [ ] Không lưu mật khẩu dạng rõ trong `localStorage`.
- [ ] Giao diện trẻ không còn "hoạt động mẫu", "ngắt ghép đôi", số liệu giả.
- [ ] Không commit `node_modules/`, `dist/`.

## 7. Cách chạy

```powershell
cd frontend
npm install --legacy-peer-deps
npm run dev          # http://localhost:5173 (proxy /api và /ws sang 127.0.0.1:8000)
npx eslint .
npx vite build
```

Cần chạy backend ở cổng 8000. Cách chạy đầy đủ cả dự án: [start_project.md](../start_project.md).
