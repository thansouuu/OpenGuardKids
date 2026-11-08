# 🎨 OpenGuard Kids: Frontend, giao diện trẻ (tray UI) & kiểm thử nghiệm thu (TV3): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** **Đóng băng mã 12:00 Thứ Sáu.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV3 = **tester của cả dự án** (agent, backend, web, giao diện trẻ) + tổng hợp báo cáo. **Toàn bộ kiểm thử thủ công nằm ở file này** (mục 2B, 2C); các readme Agent/Backend không còn lặp lại. Mã web phụ huynh và việc vẽ giao diện máy con do TV2 làm, logic agent do TV1 làm.
> **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md).
> Nội dung cũ của file này (kế hoạch M0–M3, bảng lỗi FE-01…FE-11, bảng 17 tiêu chí nghiệm thu) còn trong lịch sử git: `git log -- frontend/readme.md`. Bảng 17 tiêu chí được giữ lại ở mục 3. **Chỉ liệt kê việc chưa xong**; đã xong: ESLint 0 lỗi + build sạch, gỡ hoạt động mẫu/ngắt ghép đôi/dữ liệu mẫu/gọi thẳng backend khỏi giao diện trẻ, rà tên miền cấm.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra/đo · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn.

**Hiện trạng (đối chiếu code ngày 03/11):** `ChildAgent.jsx` và `mockData.js` đã được gỡ khỏi web (agent giả không còn); các lỗi FE-01…FE-07, FE-09, FE-10 đã sửa; web có lưới lịch 7×48, biểu đồ (`Charts.jsx`), top 10, duyệt yêu cầu, lệnh khóa/mở khóa/`ADD_TIME`, nút xóa dữ liệu, chế độ mobile. Giao diện trẻ nằm ở `agent/tray_ui/Desktop_ui/` (pywebview). Phần dưới liệt kê **chỉ những gì còn thiếu hoặc chưa kiểm chứng**.

---

## 1. Giao diện trẻ và biểu tượng khay (`agent/tray_ui/Desktop_ui/`)

Ngày 03/11 TV1 đã sửa các điểm vi phạm trong thư mục của TV3 (xem lịch sử git của `agent/readme.md`). Giao diện này đang được **TV2 vẽ lại** (backend/readme.md 3.3); TV3 kiểm thử trên bản mới. **TV3 cần đọc lại mã mới trước khi sửa tiếp** để không ghi đè.

| # | Mức | Trạng thái | Việc | Ghi chú |
|:-:|:-:|:-:|---|---|
| 1.1 | 🔴 | 🔍 mã đã có, chưa chạy thật | **Biểu tượng khay thật, luôn hiển thị (NT1)** và báo `POST /ipc/tray-status` (F5) | `window_manager.start_optional_windows_tray_icon` dùng `pystray` (đã bắt buộc trong `requirements.txt`), báo mỗi 30 giây chỉ khi biểu tượng thật sự chạy. **Cần chạy thử trên máy có màn hình**; sau đó watchdog F5 của agent đã bật mặc định, kiểm ở 2B-I mục I-19 |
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
| 2.1 | 🔍 mã đã có, chưa thử trên trình duyệt | **Giao diện TOTP (điểm cộng):** bật/tắt 2 lớp, hiện khóa thiết lập, xác nhận mã; ô nhập mã 6 số ở form đăng nhập | `components/TotpSettings.jsx` (trang "Kết nối Thiết bị"), `ParentPortal.jsx`, `App.jsx`, `ogkAdapter.js` (`totpEnabled`). ESLint và build sạch. **Chưa có mã QR**: hiển thị khóa để nhập thủ công (mã QR là NC-2, TV2 làm; kiểm ở mục 2C). Cần thử đủ luồng trên trình duyệt: bật → đăng xuất → đăng nhập có mã → tắt |
| 2.2 | 🔍 | **Biểu đồ dùng dữ liệu thật** (đề: biểu đồ thời lượng **theo ngày và theo tuần**) | Chạy web với backend + agent có dữ liệu, kiểm tra từng biểu đồ trong `ParentPortal.jsx`, `Charts.jsx`; chuyển được ngày/tuần (`period=day|week`) |
| 2.3 | 🔍 | **Dashboard đủ 5 thành phần (F3 BẮT BUỘC):** biểu đồ ngày + tuần, top 10 ứng dụng, top 10 tên miền, số lần bị chặn, danh sách yêu cầu của trẻ | Ảnh chụp từng thành phần |
| 2.4 | 🔍 | **Nhật ký kiểm toán hiển thị cột `ip_address` và giá trị cũ → mới (F4)**; **checkbox bắt buộc** cho sự đồng ý theo Nghị định 13/2023 khi ghép đôi; nút **"Xóa toàn bộ dữ liệu của con tôi"** (xác nhận 2 bước); nút **+15 phút** | Các mục này được ghi "đã sửa" ở FE-03; **xác nhận lại bằng mắt trên giao diện** |
| 2.5 | 🔍 | Lưới lịch 7×48 và bảng quy tắc ứng dụng thật sự **lưu được** (`PUT /policy/{child_id}`) và agent áp dụng | Đổi một ô, chờ ≤ 60 giây, kiểm tra `policy_version` ở `/ipc/status` |
| 2.6 | 🔍 | Quy tắc ứng dụng có mã băm thật (`Get-FileHash game.exe -Algorithm SHA256`); preset 6–11 tuổi dùng đúng khóa danh mục của backend (`social`, `games`, `entertainment`) | Lỗi FE-06, FE-07 đã sửa; thử thật |
| 2.7 | 🔍 | **Giao diện điện thoại** (đề: dashboard phải dùng được trên trình duyệt điện thoại) | Chế độ giả lập thiết bị trong Chrome DevTools; chụp ảnh |
| 2.8 | 🔍 | WebSocket phía phụ huynh (nếu có) và hiển thị trạng thái thiết bị trực tuyến/ngoại tuyến | Kiểm tra khi tắt agent |
| 2.10 | 🔴 | **NT2 trên màn hình báo cáo:** chỉ hiện tên miền cấp hai và tên `.exe`, không URL đầy đủ, không tiêu đề cửa sổ | |
| 2.11 | 🔍 | FE-04: web đã dùng cookie HttpOnly + `withCredentials`, CSRF token chỉ giữ trong bộ nhớ. Kiểm tra lại khi chạy HTTPS | |
| 2.12 | 🟡 | FE-11: web phụ huynh tự làm mới mỗi 10 giây (polling) | Chấp nhận được; ghi rõ trong báo cáo |
| 2.13 | ✅ | **Tái cấu trúc đã xong (TV2, 04/11):** trang ở `src/pages/`, khung ở `src/layout/PortalShell.jsx`, trạng thái ở `src/hooks/usePortal.js`, API ở `src/services/ogkApi.js`, bảng màu ở `src/index.css` | |

## 2B. Kiểm thử thủ công các tính năng hiện có (TV3 làm; nhận từ readme Agent và Backend)

Đây là **toàn bộ** việc chạy tay: các readme Agent và Backend không còn lặp lại. Người viết (TV1 agent, TV2 backend/giao diện web) hỗ trợ khi TV3 cần bật cờ hoặc đọc log. **Bản kiểm thử lượt 1** là `main` lúc 20:00 Thứ Tư 04/11 (sau khi TV2 đẩy giao diện mới). Trước khi test: lấy `main`, chạy theo `start_project.md`, chụp snapshot máy ảo. Ghi kết quả (đạt/không đạt, số đo, ảnh chụp) vào `tools/acceptance/results/` và cột "Kết quả" của bảng ở mục 3.

**Quy ước báo lỗi:** mỗi lỗi ghi *bước tái hiện, kết quả thực tế, kết quả mong đợi, ảnh/log* và gửi đúng người (agent hoặc giao diện máy con → TV1; backend hoặc web phụ huynh → TV2). Không tự sửa mã của người khác khi chưa báo.

### 2B-I. Agent: máy ảo Windows 10/11 (cần Administrator; tài khoản của trẻ là tài khoản thường)

Hạn gợi ý: Thứ Năm 05/11. Tài khoản trẻ không thuộc nhóm Administrators.

| Mục | Mức | Kiểm tra | Cách làm | Kỳ vọng / kết quả cần ghi |
|:-:|:-:|---|---|---|
| I-1 | 🔴 | Cài và gỡ dịch vụ | `.\scripts\install_service.ps1 -ServerUrl http://<ip>:8000`; gỡ bằng `uninstall_service.ps1` | `Get-Service OGKAgentService` = Running; gỡ xong DNS về DHCP |
| I-2 | 🔴 | Agent chạy trong phiên của trẻ, trẻ không tắt được | Đăng nhập tài khoản trẻ; Task Manager → Details | `pythonw.exe` chạy dưới SYSTEM, Session 1; ảnh |
| I-3 | 🔴 | Dịch vụ tự chạy lại | Kết thúc tiến trình bằng tài khoản admin | ≤ 10 giây sau tiến trình được chạy lại; ghi số giây |
| I-4 | 🔴 | **Khóa theo hạn mức** (đề: "đặt quota 3 phút, khóa đúng hạn") | `--enforce`; đặt quota 3 phút trên web; dùng trình duyệt | Cảnh báo 1 phút → ân hạn 60 giây → máy khóa; ghi giờ từng mốc |
| I-5 | 🔴 | **Khóa ngoài khung giờ trong 5 giây** | Tắt ô 30 phút hiện tại trên lưới 7×48 | Khóa ≤ 5 giây, không ân hạn; số giây |
| I-6 | 🔴 | Lệnh khẩn `LOCK_NOW`, `UNLOCK`, `ADD_TIME` ≤ 5 giây | Bấm trên web, bấm giờ | Số giây từng lệnh |
| I-7 | 🔴 | Chính sách đổi trên web có hiệu lực ≤ 60 giây | Lưu chính sách, bấm giờ tới khi `policy_version` đổi (`/ipc/status`) | Số giây |
| I-8 | 🔴 | **Sai số đếm giờ ≤ ±30 giây/giờ** | Bấm giờ tay 1 giờ, so với `total_active_seconds` | Số đo |
| I-9 | 🔴 | **Chống lùi đồng hồ 3 giờ** | Chỉnh giờ Windows lùi 3 giờ | Quota không tăng, có ghi sự kiện (đã có test mô phỏng; cần máy thật) |
| I-10 | 🔴 | **Đổi tên `notepad.exe` thành `game.exe` vẫn nhận diện** | Đổi tên, chạy, xem log SHA-256 | Bị nhận diện, có cửa sổ giải thích; ảnh |
| I-11 | 🔴 | **DNS card mạng thật + trang giải thích chặn** | `--dns-port 53 --manage-dns --block-port 80` (admin); mở trình duyệt vào tên miền bị chặn | DNS = 127.0.0.1, thấy trang giải thích; `mail.google.com` vẫn vào được; tắt DoH trong trình duyệt khi thử; ảnh |
| I-12 | 🔴 | **SafeSearch bằng trình duyệt** (đề: `nslookup` **và** trình duyệt) | Mở `google.com` sau khi đổi DNS | Ảnh |
| I-13 | 🔴 | Trả DNS khi dừng agent | `Stop-Service OGKAgentService` | Card mạng về DHCP, vào mạng bình thường |
| I-14 | 🔴 | ACL thư mục dữ liệu (`--strict-acl`) | Tài khoản trẻ đọc/ghi `<data_dir>` | Bị từ chối (trừ đọc `public\ipc.json`) |
| I-15 | 🔴 | Ngoại tuyến rồi đồng bộ, không trùng sự kiện (**web thật**) | Tắt backend, tạo sự kiện, bật lại | Server đếm đúng một lần |
| I-16 | 🔴 | Nút "Xóa toàn bộ dữ liệu của con tôi" xóa cả server và bộ đệm agent | Bấm nút trên web; xem `/ipc/my-day` | Cả hai phía rỗng (tiêu chí 14) |
| I-17 | 🟡 | HTTPS + ghim chứng chỉ với **server thật** | `OGK_PINNED_CERT_SHA256` hoặc `OGK_CA_FILE`; thử sai chứng chỉ | Đúng thì chạy, sai bị từ chối |
| I-18 | 🟡 | RAM agent (mục tiêu < 40 MB) | Task Manager | Ảnh + số đo |
| I-19 | 🔴 | **Giao diện trẻ thật + biểu tượng khay + watchdog F5** | Agent chạy, ghép đôi, `python -m tray_ui.Desktop_ui.desktop_ui` (máy có màn hình). Xem đồng hồ còn lại, khóa/mở khóa, xin thêm giờ, báo chặn nhầm, ô nhỏ ↔ cửa sổ chính, biểu tượng khay. Sau đó tắt giao diện trẻ | Mọi thứ hiện đúng; ảnh từng màn hình. Mở giao diện trong 3 phút đầu thì agent sống lâu hơn 180 giây; tắt giao diện trẻ thì agent **tự dừng** sau ~180 giây (log "Không nhận được báo cáo hiển thị từ tray") |
| I-20 | 🔴 | **Toast + cửa sổ nổi khi bị chặn (NT4), thông báo khởi động (NT1), phản hồi phụ huynh (NT3)** | Vào tên miền bị chặn; khởi động lại agent; trẻ xin thêm giờ, phụ huynh duyệt rồi từ chối trên web | Toast hiện, cửa sổ nổi lên (tối đa 1 lần/20 giây) và nêu lý do + ai đặt luật; dòng yêu cầu đổi sang "Đã duyệt"/"Từ chối" kèm lời nhắn < 5 giây. Ghi chỗ cần TV1 chỉnh |
| I-21 | 🔴 | **Hết hạn chính sách SAFE_EDUCATIONAL** | Chạy agent với `--offline-days 0.001` (hoặc đợi), tắt backend | Thông báo "Máy đã lâu chưa kết nối"; giải trí bị giới hạn (30/45 phút hoặc mức phụ huynh đặt, sau NC-1); SafeSearch vẫn bật; học tập vẫn dùng. Bật backend: có "Đã kết nối lại" và quy tắc thật được khôi phục |
| I-22 | 🔍 | Độ trễ DNS với agent thật | `python tools\acceptance\dns_acceptance.py --mode proxy --port 10053` | Trung vị, p95 (máy phát triển đo trung vị 0,9 ms, p95 93,5 ms; đo lại trên máy ảo) |

### 2B-II. Backend: máy phát triển, với web thật

| Mục | Mức | Kiểm tra | Cách làm | Kỳ vọng / kết quả cần ghi |
|:-:|:-:|---|---|---|
| II-1 | 🔴 | **HTTPS + chứng chỉ tự ký + ghim cho agent** (F5: TLS 1.2+) | Làm theo `start_project.md` mục "Chạy bằng HTTPS": `python gen_cert.py`, `python main.py`, `npm run dev:https`, agent với `OGK_PINNED_CERT_SHA256` và `--server https://127.0.0.1:8443`. Thử thêm: sai vân tay; đặt `OGK_REQUIRE_HTTPS=1` rồi gọi HTTP; mở web bằng `https://localhost:5173` | Đúng chứng chỉ thì agent chạy, sai vân tay bị từ chối; HTTP thường tới cổng 8443 hỏng (không nhận); khóa 🔒 trên trình duyệt (chấp nhận cảnh báo chứng chỉ tự ký lần đầu). Ảnh thanh địa chỉ + log agent |
| II-1b | 🔴 | **Header bảo mật HTTP** | DevTools → Network → chọn một yêu cầu `/api/v1/...` → Headers; hoặc `curl.exe -sk -D - https://127.0.0.1:8443/api/v1/health`. Thử trên trang `/docs` và trang chủ web | Có `strict-transport-security` (chỉ qua HTTPS), `content-security-policy`, `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy`, `cache-control: no-store` cho `/api/`. Trang web qua Vite **không** hiện HSTS (đã chặn ở proxy). Bản Netlify: kiểm bằng https://securityheaders.com (nếu có triển khai) |
| II-2 | 🔴 | Cookie phiên khi chạy HTTPS | Chạy chế độ HTTPS, đăng nhập, DevTools → Application → Cookies; sau khi đăng xuất gọi lại API bằng cookie cũ | `ogk_session`: HttpOnly ✔, **Secure ✔**, SameSite=Lax; hết hạn 12 giờ; đăng xuất hủy phiên **phía server** (gọi lại phải 401); ảnh |
| II-3 | 🔴 | **Tự xóa dữ liệu > 90 ngày** | Chèn sự kiện có `ts` cũ hơn 90 ngày, chạy `purge_expired_events_90d()`, kiểm tra | Đã xóa (tiêu chí 15) |
| II-4 | 🔴 | **`DELETE /api/v1/children/{id}/data`** | Gọi API (hoặc nút trên web) | Server xóa sạch dữ liệu trẻ và agent nhận `WIPE_LOCAL_CACHE` (tiêu chí 14) |
| II-5 | 🔴 | **Chống IDOR** | Tạo hai tài khoản A và B; dùng token của A gọi từng endpoint (policy, reports, audit, commands, requests, children/data) với `child_id` của B | Bảng endpoint ↔ mã trả về, phải 403/404. Làm lại sau khi có tính năng nâng cao (2C), vì có thêm endpoint mới |
| II-6 | 🔴 | Vai trò `child-view` chỉ đọc | Dùng `child_view_token` thử `PUT /policy`, `POST /commands/.../urgent` | Phải bị từ chối |
| II-7 | 🔴 | **Thu hồi thiết bị** | Gọi `/enroll/revoke/{device_id}` | Token cũ bị từ chối ở HTTP và WebSocket; agent nhận biết và dừng đồng bộ |
| II-8 | 🔍 | Độ trễ lệnh khẩn (≤ 5 giây) và chính sách (≤ 60 giây) | Đo cùng I-6, I-7 | Số đo |
| II-9 | 🔍 | **Tấn công tần suất** | 20 lần đăng nhập/phút/IP; 10 lần ghép đôi/phút; 5 lần sai liên tiếp | Bị chặn đúng ngưỡng, khóa tạm 15 phút; số liệu "trước/sau" cho báo cáo |
| II-10 | 🔍 | Dữ liệu báo cáo đủ vẽ **biểu đồ theo ngày và theo tuần** | Gọi `GET /reports/{id}/summary?period=day` và `week`, xem biểu đồ | Có chuỗi theo ngày/giờ hay chỉ tổng? Nếu thiếu → báo TV2 (backend/readme.md 1.2) |
| II-11 | 🔍 | `ip_address` trong nhật ký kiểm toán không tin `X-Forwarded-For` | Gửi yêu cầu có header `X-Forwarded-For` giả, xem IP ghi trong nhật ký | IP ghi là IP thật; nếu bị giả thì báo TV2 (backend/readme.md 1.3) |

---

## 2C. Kiểm thử tính năng nâng cao (lượt 2; TV3 làm)

TV3 **chỉ kiểm lượt 1 trên các tính năng đã có** (2B); các tính năng mới dưới đây được kiểm ở **lượt 2** khi người viết báo đã xong (đẩy lên `main` trước 18:00 Thứ Năm 05/11 với bậc A và B). Hợp đồng chi tiết ở [backend/readme.md](../backend/readme.md) mục 3.0. Với mỗi mục, người viết đã phải có test tự động; TV3 kiểm **bằng mắt, trên giao diện thật, theo kịch bản của người dùng**, và chụp ảnh cho báo cáo. Tính năng chưa xong lúc 12:00 Thứ Sáu thì **không kiểm** (đã cắt).

| NC | Kịch bản kiểm | Kỳ vọng | Báo lỗi cho |
|:-:|---|---|:-:|
| NC-1 | Trên web đặt mức an toàn 10 phút (ngày thường), lưu; đợi `policy_version` đổi; chạy agent với `--offline-days 0.001`, tắt backend | Giải trí bị giới hạn đúng 10 phút (không phải 30); giao diện trẻ nói "Bố/Mẹ cho phép 10 phút khi mất kết nối"; nối lại thì khôi phục. Thử giá trị ngoài khoảng (-1, 2000): web/server từ chối | TV1 (agent), TV2 (web/server) |
| NC-2 | Bật TOTP, quét mã QR bằng Google/Microsoft Authenticator; đăng xuất, đăng nhập có mã; tắt TOTP | Quét QR được; mã 6 số đúng đăng nhập được; mã sai/cũ bị từ chối; khóa/QR không còn sau khi đóng màn hình thiết lập | TV2 |
| NC-3 | Mở báo cáo tuần, bấm "Tải CSV" và "In / Lưu PDF" | CSV mở bằng Excel đọc đúng tiếng Việt, đúng số liệu so với màn hình, chỉ tên miền cấp hai/tên `.exe`; PDF in gọn, không thanh điều hướng; thử với tài khoản khác → không tải được báo cáo của trẻ khác | TV2 |
| NC-4 | (a) Phụ huynh tạo nhắc nhở "Làm bài Toán, còn 12 phút" cho con. (b) Trẻ tự đặt "Ăn cơm sau 5 phút" trên giao diện trẻ. (c) Đặt nhắc nghỉ 2 phút dùng liên tục, nghỉ 1 phút | Nhắc nhở của Bố/Mẹ xuất hiện trên máy trẻ < 60 giây, đếm ngược đúng, toast tại mốc 10/5/1 phút và lúc đến hạn; nhắc nhở trẻ tự đặt **không** hiện trên web phụ huynh (chỉ trên máy); trẻ không xóa được nhắc nhở của Bố/Mẹ (chỉ "Con đã xong"); nhắc nghỉ hiện một lần rồi không lặp khi chưa nghỉ; nhắc nhở không làm giảm hạn mức và không khóa máy | TV1, TV2 |
| NC-5 | Lần lượt: trẻ xin thêm giờ; trẻ báo xong nhiệm vụ (NC-7); lùi đồng hồ máy ảo; tắt agent / dừng bằng watchdog; ngắt mạng agent > 10 phút | Chuông trên web hiện số chưa đọc và đúng loại thông báo, **mỗi loại không lặp quá 1 lần/giờ**; đánh dấu đã đọc giảm số; phụ huynh khác không thấy thông báo của nhà này; file trong `backend/outbox/` (nếu có SMTP giả) đúng nội dung | TV2 (web/server), TV1 (tín hiệu agent) |
| NC-6 | (a) Phụ huynh bấm "Bắt đầu giờ tập trung 5 phút". (b) Trong phiên mở game, mạng xã hội, rồi ứng dụng học tập và `mail.google.com`. (c) Trẻ tự bắt đầu 5 phút. (d) Khởi động lại agent giữa phiên | Game/mạng xã hội bị chặn kèm lý do "giờ tập trung đến HH:MM, do Bố/Mẹ đặt"; ứng dụng học tập và danh sách miễn trừ (NT6) vẫn dùng được; trẻ **không dừng được** phiên do phụ huynh đặt nhưng dừng được phiên tự đặt; tự kết thúc đúng hạn; khởi động lại vẫn còn phiên; lệnh tới máy < 5 giây | TV1, TV2 |
| NC-7 | Phụ huynh tạo nhiệm vụ "Dọn phòng, +15 phút". Trẻ bấm "Con đã xong". Phụ huynh duyệt (rồi thử nhiệm vụ khác, từ chối kèm lời nhắn). Thử bấm duyệt hai lần | Nhiệm vụ hiện trên máy trẻ; phụ huynh nhận thông báo; duyệt thì hạn mức tăng đúng 15 phút và trẻ thấy "Đã duyệt: +15 phút"; từ chối thì trẻ thấy lời nhắn, không cộng giờ; duyệt hai lần bị từ chối (409), không cộng hai lần; ngắt mạng lúc bấm "Con đã xong" thì khi có mạng vẫn gửi được, không trùng | TV1, TV2 |
| NC-8 | Với dữ liệu 7 ngày (nhập thủ công hoặc kịch bản), mở thẻ "Gợi ý" | Gợi ý nói đúng bằng chứng ("trung bình 40 phút/ngày, hạn mức 60"); "Áp dụng" hiện xác nhận rồi mới đổi chính sách, có dòng trong nhật ký kiểm toán; trẻ chưa có dữ liệu thì không hiện gợi ý ảo | TV2 |
| NC-10 | **Chỉ máy ảo, quyền Administrator, snapshot trước.** Chạy `--manage-dns --block-doh`; trong Chrome/Edge bật "Use secure DNS" với nhà cung cấp mặc định; vào tên miền bị chặn. Dừng agent | Với `--block-doh`: tên miền bị chặn **vẫn bị chặn** dù trình duyệt bật DoH (kết nối DoH bị tường lửa chặn nên trình duyệt quay về DNS hệ thống); không có `--block-doh`: ghi lại việc DoH lách được (đối chứng cho báo cáo). Dừng agent: các luật `OGK-DoH-*` biến mất, mạng bình thường (`Get-NetFirewallRule -DisplayName 'OGK-DoH-*'` rỗng). Tài khoản trẻ không tắt được luật. Ghi nhận khả năng lách bằng DoH tới IP chưa biết | TV1 |
| NC-11a | **Gửi thư thật qua Gmail trên máy** (làm `python mailer.py setup` trước, xem `start_project.md` mục "Quên mật khẩu"; chưa cấu hình thì thư nằm ở `backend/outbox/*.txt`). (a) Ở form đăng nhập bấm "Quên mật khẩu?", nhập email thật và email không tồn tại; (b) mở thư **trên chính laptop đang chạy dự án**, bấm nút "Đặt lại mật khẩu"; đặt mật khẩu mới (thử mật khẩu < 10 ký tự, hai ô không khớp); (c) mở lại liên kết đã dùng; chờ hết hạn (hoặc đổi `expires_at` trong DB); (d) yêu cầu hai lần liên tiếp (lần hai trong 60 giây không có thư mới; đặt `OGK_RESET_COOLDOWN_SECONDS=5` để thử lại nhanh); (e) tài khoản bật TOTP; (f) đang đăng nhập ở tab khác rồi đặt lại; (g) nhập sai mật khẩu 5 lần để bị khóa rồi đặt lại; (h) chạy cả hai chế độ `npm run dev` và `npm run dev:https`; (i) tắt mạng rồi gửi để thử thư dự phòng | Hai trường hợp email cho **cùng một thông báo** (không lộ tài khoản); thư tới hộp thư thật, có nút bấm đúng giao diện (cả bản chữ nếu mở bằng ứng dụng chỉ đọc chữ); liên kết là `http://localhost:5173/?reset=...` ở chế độ HTTP và `https://localhost:5173/?reset=...` ở chế độ HTTPS; thanh địa chỉ **không còn token** sau khi mở liên kết; mật khẩu mới đăng nhập được, mật khẩu cũ và tab đăng nhập cũ bị vô hiệu; liên kết dùng lại/hết hạn/bị thay bởi liên kết mới hiện thông báo thân thiện và lối quay về đăng nhập; tài khoản bật TOTP có thêm ô mã 6 số và **không đặt lại được nếu thiếu/sai mã**; sau khi bị khóa vẫn đăng nhập được ngay khi đặt lại xong; gọi dồn dập bị giới hạn tần suất; mất mạng thì web vẫn báo đã gửi và thư nằm trong `backend/outbox` | TV2 (backend) |

**Hồi quy sau mọi thay đổi:** chạy lại toàn bộ test tự động (`python test_backend.py`, `python agent/test_agent_fixes.py`, `python agent/test_child_view.py`, `python agent/e2e_with_backend.py`, `npx eslint .`, `npx vite build`) và các mục 🔴 của 2B-I (I-4, I-5, I-6, I-7) vì chính sách có thêm trường mới (NC-1, NC-4) có thể làm hỏng chữ ký HMAC.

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
| Thứ Tư 04/11, tối | Dựng khung `tools/acceptance/`; chuẩn bị máy ảo (snapshot, tài khoản trẻ thường); đọc hợp đồng backend/readme.md 3.0 |
| Thứ Tư 04/11, sau 20:00 | Lấy bản `main` TV2 vừa đẩy (giao diện mới); **kiểm thử lượt 1**: mục 2B-II (backend), mục 2 và mục 1 (bằng mắt) |
| Thứ Năm 05/11, sáng | Mục 2B-I (máy ảo) cùng TV1; chạy bộ đo (mục 3) |
| Thứ Năm 05/11, 18:00 → tối | **Kiểm thử lượt 2** (mục 2C) các tính năng bậc A và B người viết đã báo xong; làm lại bảng IDOR (II-5) với các endpoint mới |
| Thứ Sáu 06/11, sáng | Lượt 2 phần còn lại (bậc C nếu kịp); kiểm hồi quy; chốt danh sách tính năng thực sự có trong bản nộp |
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
