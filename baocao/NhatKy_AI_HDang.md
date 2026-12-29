# Nhật ký sử dụng AI trong quá trình xây dựng OpenGuardKids

- **Người thực hiện:** Huỳnh Hải Đăng – 25120002, tài khoản git `loserworker123`
- **Vai trò:** Phụ trách backend (máy chủ, cơ sở dữ liệu, bảo mật); nối web với backend, làm lại giao diện web; sửa lỗi agent ở giai đoạn cuối
- **Công cụ:** Claude Code (Claude)
- **Phạm vi:** chỉ phần code tính năng, sửa lỗi và kiểm thử từ 25/10 tới 01/12/2026, không gồm viết báo cáo và ôn vấn đáp

## Tổng quan

| Giai đoạn | Nội dung chính |
|---|---|
| 1. 25/10 | Dựng backend: cơ sở dữ liệu, đăng nhập, ghép đôi, chính sách, lệnh khẩn, web tạm để chạy thử |
| 2. 30/10 – 31/10 | Nối giao diện với backend thật, sửa các lỗi backend BE-01 đến BE-17 |
| 3. 03/11 – 04/11 | Sửa lỗi frontend FE-01 đến FE-10, tách code và làm lại giao diện |
| 4. 07/11 – 10/11 | Tính năng nâng cao NC-1 đến NC-8, NC-11a, chỉnh giao diện lần hai |
| 5. 30/11 – 01/12 | Sửa lỗi agent, chống né chặn, đo hạn mức, lưu lệnh khẩn, trang quản trị |

## Giai đoạn 1: Dựng backend (25/10)

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 25/10 | Cơ sở dữ liệu | Dựng database bằng FastAPI, SQLite, SQLAlchemy với 8 bảng, bật WAL và foreign key. Bảng sự kiện chỉ lưu đúng 7 trường của đề, tên miền cắt về cấp hai, quá 90 ngày thì tự xóa | `models.py`, `database.py`, `PRIVACY.md` | `2e9dde1` |
| 25/10 | Đăng ký, đăng nhập | Mật khẩu tối thiểu 10 ký tự, băm Argon2id, sai 5 lần khóa 15 phút, phiên nằm trong cookie HttpOnly 12 giờ. Phụ huynh này không xem được dữ liệu con của người khác | `routers/auth.py`, `security.py` | `2e9dde1` |
| 25/10 | Ghép đôi thiết bị | Phụ huynh đồng ý rồi mới tạo được mã 8 ký tự, dùng một lần, hết hạn sau 10 phút. Ghép xong máy trẻ nhận access token 15 phút, refresh token và khóa kiểm chữ ký chính sách | `routers/enroll.py` | `2e9dde1` |
| 25/10 | Chính sách có chữ ký | Phụ huynh chỉnh hạn mức, giờ giới nghiêm, lịch tuần 7x48 ô, nhóm web, luật ứng dụng. Mỗi lần lưu tăng phiên bản và ký HMAC-SHA256, nhật ký ghi ai sửa, lúc nào, giá trị cũ và mới | `routers/policy.py` | `2e9dde1` |
| 25/10 | Lệnh khẩn, yêu cầu, báo cáo | Lệnh khóa, mở khóa, cộng giờ tới máy trẻ trong 5 giây. Máy trẻ gửi sự kiện theo lô, gửi lại không ghi trùng. Có báo cáo top 10 và duyệt yêu cầu của trẻ | `ws_manager.py`, `routers/telemetry.py`, `routers/reports.py`, `demo_flow.py` | `2e9dde1` |
| 25/10 | Web tạm để chạy thử | Dựng nhanh một web React đủ các trang cơ bản và giả lập máy trẻ nối WebSocket, để thử backend khi chưa có agent thật | `App.jsx`, `AgentSimulatorWidget.jsx`, các trang trong `pages/` | `26a7ca1` |

## Giai đoạn 2: Nối giao diện và sửa lỗi backend (30/10 – 31/10)

### 2.1. Đưa giao diện DANH-FE vào backend thật

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 30/10 | Đổi giao diện | Dùng giao diện ở nhánh `feature/DANH-FE` thay cho web tạm, nối vào backend thật và chụp màn hình lại. Chỗ nào không khớp thì sửa giao diện theo backend | Bỏ dữ liệu mẫu, thêm `ogkAdapter.js` để đổi dữ liệu máy chủ sang dạng giao diện cần, thêm proxy `/api`, `/ws` trong Vite | `00bfcb5` |

### 2.2. Lỗi xác thực và phân quyền

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 31/10 | BE-01: API agent không kiểm token | Làm BE-01 tới BE-03 trước, bàn cách sửa rồi mới code. Ai biết `device_id` cũng gửi được dữ liệu thay máy trẻ, nên phải bắt có access token | Thiếu hoặc sai token trả 401, máy bị thu hồi trả 403 | `c309847` |
| 31/10 | BE-02: WebSocket nhận mọi kết nối | Kiểm token trước khi chấp nhận kết nối. Sửa xong hỏi thêm còn rủi ro bảo mật nào không, rồi yêu cầu sửa luôn | Token gửi qua header thay vì URL, thu hồi thiết bị thì đóng kết nối ngay | `db5a7da`, `a0048e3` |
| 31/10 | BE-03: ghi sự kiện vào nhà khác | Cả lô sự kiện phải thuộc đúng thiết bị của token và có giới hạn số lượng | Lô sai trả 403 và không ghi gì, tối đa 500 sự kiện mỗi lô | `d469cb1` |
| 31/10 | BE-05: duyệt một yêu cầu hai lần | Mỗi yêu cầu của trẻ chỉ được duyệt một lần, kể cả khi bấm gần như cùng lúc | Lần duyệt sau trả 409, không cộng giờ thêm | `1d4acd7` |
| 31/10 | BE-07: thiếu CSRF token vẫn qua | Đăng nhập bằng cookie thì thao tác ghi nào cũng phải có CSRF token đúng | Thiếu hoặc sai token trả 403 | `599ee53` |
| 31/10 | BE-11: lộ email đã đăng ký | Sai email hay sai mật khẩu đều báo cùng một câu, thời gian trả lời ngang nhau | Đăng nhập không còn lộ email. Trang đăng ký vẫn báo email đã tồn tại | `1b33aa1` |
| 31/10 | BE-13: xác thực hai lớp chưa chạy | Bật TOTP rồi thì đăng nhập phải hỏi mã 6 số, mã đã dùng không dùng lại được | TOTP theo RFC 6238 trong `security.py` | `13116a8` |

### 2.3. Lỗi dữ liệu, cấu hình và vận hành

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 31/10 | BE-04: số phút cộng giờ sai | `minutes` là chữ thì máy chủ lỗi 500, số âm thì lại nhận. Chỉ cho số nguyên từ 1 tới 240 | Dữ liệu lệnh khẩn kiểm theo từng loại lệnh, sai trả 422 | `2d8fdcd` |
| 31/10 | BE-12: tên miền không được kiểm | Kiểm định dạng tên miền, không cho dấu `*` mở cả web, không cho chặn các trang được bảo vệ như `111.vn` | Kiểm cả lúc phụ huynh lưu, lúc trẻ gửi và lúc duyệt | `25eb829` |
| 31/10 | BE-09: khóa bí mật nằm trong code | Chuyển khóa JWT, AES, HMAC ra biến môi trường, thiếu khóa thì máy chủ không chạy | `config.py`, `.env.example` | `d6cdb81` |
| 31/10 | BE-08: dò mã không giới hạn | Giới hạn số lần gọi theo IP cho đăng nhập, đăng ký, ghép đôi và làm mới token | `rate_limit.py`, mã ghép đôi ngẫu nhiên cả 8 ký tự | `1a7f9c5` |
| 31/10 | BE-10: chưa có HTTPS | Máy chủ phải chạy được TLS 1.2 trở lên, chứng chỉ dùng được trong mạng LAN và agent ghim được | `gen_cert.py`, in ra mã SHA-256 của chứng chỉ | `08f3fb1` |
| 31/10 | BE-06: cookie không dùng được qua HTTP | Cookie chỉ gắn cờ Secure khi chạy HTTPS | Đăng nhập chạy được ở cả HTTP và HTTPS | `6d85b62` |
| 31/10 | BE-14, BE-15: mã thiết bị và mã chính sách | `device_id` dài hơn và không trùng. Khóa chính của chính sách giữ cố định khi sửa | `device_id` 96 bit có kiểm trùng, số phiên bản tách thành cột riêng | `4bbe648`, `c204182` |
| 31/10 | BE-16, BE-17: bộ nhớ và đường dẫn | Giới hạn hàng chờ lệnh, dọn phiên hết hạn. Chạy máy chủ ở thư mục nào cũng dùng đúng một file database | Mỗi máy tối đa 50 lệnh chờ, đường dẫn database tuyệt đối | `f442071`, `62acd87` |
| 31/10 | Lỗi ngoài danh sách | Khi sửa hết các lỗi trong readme thì gặp thêm: agent nối lại WebSocket, kết nối cũ đóng trễ làm mất kết nối mới | So đúng kết nối rồi mới xóa trong `ws_manager.py` | `8409eb9` |

## Giai đoạn 3: Sửa lỗi frontend và làm lại giao diện (03/11 – 04/11)

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Phần backend còn sót | Kéo code mới, kiểm backend còn việc gì không trước khi qua frontend | Trang `/demo` chạy lại được, lưu chính sách sai tên trường thì trả 422 | `fa27f20`, `b651af8` |
| 03/11 | FE-02: lưu mà không có tác dụng | Lịch tuần, hạn mức và luật ứng dụng phải lưu thật xuống máy chủ | Lưu qua `PUT /policy`, đã đối chiếu dữ liệu máy chủ sau khi bấm lưu | `04609ff` |
| 03/11 | FE-03: thiếu chức năng bắt buộc | Thêm nút cộng 15 phút, nút xóa dữ liệu hai bước, ô đồng ý trước khi tạo mã, nhật ký có IP và giá trị cũ, mới | `ParentPortal.jsx`, bước một không xóa gì, bước hai mới xóa | `04609ff` |
| 03/11 | FE-04: token trong localStorage | Chỉ dùng cookie HttpOnly, tải lại trang vẫn còn đăng nhập | `services/api.js`, `document.cookie` không đọc được token | `04609ff` |
| 03/11 | Các lỗi FE còn lại | Bỏ tên miền cờ bạc thật khỏi dữ liệu mẫu, không tự bịa mã SHA-256, sửa hết lỗi eslint | eslint 0 lỗi, thư viện biểu đồ chỉ tải khi cần | `04609ff`, `e1255e1` |
| 04/11 | Tách code và đổi giao diện web | Đọc các việc trong readme rồi làm luôn: tách `ParentPortal.jsx` khoảng 2300 dòng, làm lại giao diện khác bản demo | Còn 55 dòng, tách thành `pages/`, `layout/`, `hooks/usePortal.js` | `2eea7ad` |
| 04/11 | Đổi màu giao diện máy trẻ | Bỏ màu đỏ cảnh báo và các chữ nội bộ như NT1, không đụng file logic của thành viên khác | `child_theme.py`, tông xanh ngọc và cam ấm | `9d3e04d` |

## Giai đoạn 4: Tính năng nâng cao và chỉnh giao diện (07/11 – 10/11)

### 4.1. Các tính năng nâng cao

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 07/11 | NC-1: hạn mức khi mất kết nối | Phụ huynh đặt hạn mức riêng khi máy trẻ mất kết nối quá 7 ngày, số này nằm trong chữ ký HMAC | Ô nhập ở `PoliciesPage.jsx`, ngoài khoảng 0 tới 1440 trả 422 | `4098204`, `b9c6576` |
| 07/11 | NC-2: mã QR cho TOTP | Hiện mã QR để quét bằng ứng dụng xác thực, vẫn có khóa để nhập tay | `TotpQr.jsx` | `b9c6576` |
| 07/11 | NC-3: xuất báo cáo | Tải báo cáo CSV mở được tiếng Việt trong Excel, chống dữ liệu bị hiểu thành công thức, PDF thì in từ trình duyệt | `routers/reports.py`, `ActivityPage.jsx` | `4098204`, `b9c6576` |
| 07/11 | NC-4: nhắc nhở, nhắc nghỉ | Phụ huynh tạo nhắc nhở, máy trẻ hiện đếm ngược và nhắc nghỉ khi dùng liên tục | `routers/features.py`, `main_desktop_view.py` | `4098204`, `b9c6576`, `cb0ff28` |
| 07/11 | NC-5: thông báo cho phụ huynh | Chuông thông báo có số chưa đọc, cùng một chuyện không báo lặp liên tục | `notify.py`, `mailer.py`, `NotificationBell.jsx` | `4098204`, `b9c6576` |
| 07/11 | NC-6: giờ tập trung | Phụ huynh bật 15, 30, 60 phút hoặc tự nhập, dừng giữa chừng được | Hai lệnh `FOCUS_START` và `FOCUS_STOP` | `4098204`, `b9c6576`, `cb0ff28` |
| 07/11 | NC-7: nhiệm vụ thưởng giờ | Trẻ báo làm xong, phụ huynh duyệt mới cộng giờ, duyệt hai lần cũng chỉ cộng một | `TasksPage.jsx`, danh sách việc ở máy trẻ | `4098204`, `b9c6576`, `cb0ff28` |
| 07/11 | NC-8: gợi ý chính sách | Gợi ý theo số liệu sử dụng, phụ huynh xác nhận rồi mới áp dụng | Thẻ gợi ý kèm số liệu trên web | `4098204`, `b9c6576` |
| 07/11 | NC-11a: quên mật khẩu | Email nào cũng trả lời giống nhau, token đặt lại dùng một lần và chỉ lưu bản băm | `PasswordRecovery.jsx`, `routers/auth.py` | `4098204`, `b9c6576` |
| 07/11 | Số liệu biểu đồ và IP nhật ký | Trả số liệu theo ngày, theo giờ cho biểu đồ. IP trong nhật ký không giả được bằng `X-Forwarded-For` | Biểu đồ dùng số liệu thật, uvicorn chạy với `--no-proxy-headers` | `4098204`, `b9c6576`, `be11c1b` |

### 4.2. Chỉnh giao diện lần hai

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 10/11 | Thông tin còn thiếu ở máy trẻ | Làm phần máy trẻ trước: hiện hạn mức khi mất kết nối và báo rõ khi máy đã bị gỡ | `main_desktop_view.py`, thẻ riêng kèm cách kết nối lại | `1611ce7` |
| 10/11 | Khung web mới | Nền sáng, một màu nhấn, đồng bộ với máy trẻ, font để sẵn trong ứng dụng | `index.css`, `PortalShell.jsx` | `d871ae9` |
| 10/11 | Làm gọn trang đăng nhập và cả web | Làm lại trang đăng nhập cho gọn rồi áp dụng cho cả web. Sau đó bỏ hết logo, chữ hướng dẫn, và chỉ dùng tiếng Việt trừ tên ứng dụng | `AuthPage.jsx`, `PasswordRecovery.jsx`, các trang bên trong; nhật ký hiện thành câu thay vì mã như `APPROVE_TASK` | `4b8fd09` |

## Giai đoạn 5: Sửa lỗi agent và hoàn thiện (30/11 – 01/12)

### 5.1. Kiểm lại toàn bộ và chống né chặn

| Ngày | Bước | Yêu cầu | Kết quả | Minh chứng |
|---|---|---|---|---|
| 30/11 | Kiểm độ tin cậy của test | Hỏi có chắc ngoài lỗi đã thấy thì không còn lỗi nào khác không, rồi cho chạy lặp và nối agent thật với máy chủ thật | Mỗi bộ test agent chạy 25 lần, backend 10 lần, đều không lỗi; test nối thật đạt 49/49 | `agent/tests/`, `backend/tests/` |
| 30/11 | IPC trả lỗi mất kết nối | Sửa lỗi IPC thỉnh thoảng báo mất kết nối thay vì mã 401, chưa commit và chưa push | Máy chủ IPC đọc hết body trước khi trả lỗi; test gửi 500 yêu cầu sai đều nhận đúng mã | `ipc_server.py`, `17ed63a` |
| 30/11 | D1: đổi tên file để né chặn | Agent nhớ mã băm của ứng dụng bị chặn, đổi tên vẫn nhận ra | Còn giới hạn: ứng dụng phải chạy một lần bằng tên thật thì agent mới nhớ | `classifier.py`, `eed8083` |
| 30/11 | D2: chặn DoH khi cài dịch vụ | Thêm tùy chọn bật chặn DoH lúc cài, dừng hoặc gỡ agent thì dọn sạch luật tường lửa | Tham số `-BlockDoh` | `install_service.ps1`, `612faf9` |
| 30/11 | Đổi múi giờ để thoát giới nghiêm | Trong các nghi vấn ở mục G1 thì sửa lỗi này trước | Múi giờ ghim lúc ghép đôi, có người đổi thì báo phụ huynh | `localclock.py`, `d44f101` |
| 30/11 | Hỏi thẳng DNS ngoài | Làm tiếp lỗi dùng `nslookup` với DNS ngoài để né bộ lọc | Chặn cổng 53 ra ngoài khi bật `-BlockDoh`, trừ DNS agent đang dùng | `doh_firewall.py`, `cca8941` |
| 30/11 | Đo hạn mức 3 phút (F1) | Đo theo thời gian thật nhưng không khóa máy đang dùng | Hết hạn mức ở giây 181,53, lệnh khóa ở giây 242,05; ứng dụng giải trí và hàm khóa là giả | `f1_quota_timing.py`, `1449ed6` |
| 30/11 | Dựng máy ảo để kiểm thật | Xin hướng dẫn từng bước dựng máy ảo Windows để kiểm khóa máy, tường lửa và dịch vụ | **Không hoàn thành**: VirtualBox chạy rất chậm vì Hyper-V đang bật, tôi quyết định dừng ngày 01/12 | Không có commit |

### 5.2. Giao diện máy trẻ, lệnh khẩn và trang quản trị

| Ngày | Bước | Yêu cầu | Kết quả | Minh chứng |
|---|---|---|---|---|
| 01/12 | Banner hết giờ bị sai | Xin xem hình giao diện máy trẻ, thấy banner báo sắp khóa máy dù mới dùng 0/60 phút thì yêu cầu tìm hiểu và sửa | Chỉ hiện đếm ngược khi ân hạn đang chạy thật, có test kèm theo | `status.py`, `6b2b2c1` |
| 01/12 | Làm lại cửa sổ của trẻ | Làm cửa sổ chính và ô nhỏ phẳng, gọn hơn, cho xem trước rồi mới commit | Sửa luôn lỗi ô nhập mã ghép đôi bị xóa mỗi 3 giây | `main_desktop_view.py`, `mini_tray_view.py`, `a8f4277` |
| 01/12 | D3: mất lệnh khẩn khi khởi động lại | Lệnh gửi lúc máy trẻ offline không được mất khi máy chủ khởi động lại | Bảng `pending_commands`, mỗi lệnh giao một lần, quá 7 ngày thì bỏ | `ws_manager.py`, `a50f3a9` |
| 01/12 | D5: trang quản trị | Làm trang web cho vai trò admin, backend đã có API | Xem số liệu tổng, mở khóa tài khoản; tài khoản thường không vào được | `AdminPage.jsx`, `db6394a` |
