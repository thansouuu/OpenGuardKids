# Nhật ký sử dụng AI trong quá trình xây dựng OpenGuardKids

## 1. Hứa Phước Duy – 25120182

- **Vai trò:** Trưởng nhóm, phụ trách agent trên máy trẻ; gộp mã của cả nhóm
- **Công cụ:** Claude Code (Claude)
- **Tài khoản git:** `thansouuu`

### Tổng quan

| Giai đoạn | Nội dung chính |
|---|---|
| 1. 18/10 – 26/10 | Khung dự án, lọc DNS, theo dõi ứng dụng, service, đồng bộ |
| 2. 30/10 – 31/10 | Review, lập kế hoạch, phân việc, sửa lỗi agent |
| 3. 01/11 – 10/11 | Giao diện trẻ, tính năng nâng cao, gộp mã, HTTPS, email, sửa lỗi tester, tái cấu trúc |
| 4. 29/11 – 01/12 | Vá lỗ hổng theo đề, lời nhắn khẩn, gộp mã, chạy thử, chuẩn bị demo |

### Giai đoạn 1: Dựng nền (18/10 – 26/10)

#### 1.1. Khung dự án và hai lõi của agent

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 18/10 | Phân tích đề | Đọc file mô tả đề tài, liệt kê yêu cầu bắt buộc theo từng phần agent, máy chủ, web và đề xuất cấu trúc thư mục để ba người làm song song ít đụng nhau | Cấu trúc `agent/`, `backend/`, `frontend/`, `README.md` | `d1b74ff` |
| 18/10 | Lõi lọc DNS | Viết máy chủ DNS cục bộ: tên miền bị chặn trỏ về trang giải thích, tên miền còn lại chuyển tiếp lên DNS ngoài; tách luật lọc khỏi phần mạng | `dns_server.py`, `rules.py`, `block_server.py`, `adapter_config.py` | `d1b74ff` |
| 18/10 | Lõi theo dõi ứng dụng | Viết phần nhận biết ứng dụng đang dùng, phân nhóm học tập hay giải trí và đếm thời gian theo hạn mức | `tracker.py`, `classifier.py`, `manager.py`, `models.py` | `d1b74ff` |
| 18/10 | Kiểm thử và chạy thử | Viết test cho hai lõi và script chạy trực tiếp để quan sát kết quả mà không phải cài service | `test_dns.py`, `test_monitor.py`, `run_live*.py` | `d1b74ff` |
| 18/10 | Đặc tả cho thành viên | Viết yêu cầu cho backend và frontend: chức năng, dữ liệu trao đổi với agent, thứ tự làm | 2 readme | `d1b74ff` |

#### 1.2. Đối chiếu lại với yêu cầu của thầy

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 24/10 | Soát khoảng thiếu | So phần đã viết với từng mục trong file đề, chỉ ra mục nào chưa có, mục nào làm chưa đúng | Danh sách việc cần bổ sung | `ba17deb` |
| 24/10 | Mở rộng lọc web | Bổ sung nhóm chặn, danh sách cho phép, tìm kiếm an toàn theo đúng đề; cập nhật test | `rules.py`, `dns_server.py`, `test_dns.py` | `ba17deb` |
| 24/10 | Hoàn thiện thời gian sử dụng | Bổ sung hạn mức ngày thường và cuối tuần, khung giờ, cảnh báo trước khi hết giờ; không trừ giờ khi không thao tác | `manager.py`, `models.py`, `classifier.py`, `test_monitor.py` | `ba17deb` |
| 24/10 | Cập nhật đặc tả | Viết lại yêu cầu của backend và frontend cho khớp với phần agent vừa đổi | 2 readme | `ba17deb` |

#### 1.3. Gộp mã và hoàn thiện agent

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 26/10 | Gộp mã | Gộp phần backend, frontend và `PRIVACY.md` của các thành viên vào main, giữ nguyên phần agent | Gộp 38 file | `fc3384b` |
| 26/10 | Lưu trữ cục bộ | Thiết kế bộ đệm SQLite có mã hóa để agent vẫn chạy khi mất mạng; chỉ lưu tên miền, chống gửi trùng, tự xóa dữ liệu quá 90 ngày | `cache_manager.py` | `1328fcb` |
| 26/10 | Đồng bộ máy chủ | Viết phần ghép đôi bằng mã, nhận chính sách có chữ ký HMAC, lệnh khẩn và ghim chứng chỉ TLS | `sync_client/client.py` | `1328fcb` |
| 26/10 | Service và khay hệ thống | Nối các lõi thành một service, thêm biểu tượng khay và kênh IPC cục bộ có token để trẻ xem giờ, xin thêm giờ | `service.py`, `tray_manager.py` | `1328fcb` |
| 26/10 | Kiểm thử tổng hợp | Viết test cho bộ đệm, hết hạn chính sách, chứng chỉ lạ, IPC và đồng bộ từ đầu đến cuối | `test_agent_full.py` | `1328fcb` |
| 26/10 | Kế hoạch | Lập kế hoạch các tuần còn lại và ghi việc kế tiếp của từng người | File kế hoạch, readme | `1328fcb` |
| 26/10 | Phân việc | Xem lại khối lượng của frontend và backend, chia lại cho cân giữa hai người | Sửa 2 readme | `f3cb3af` |

### Giai đoạn 2: Review và sửa lỗi (30/10 – 31/10)

| Ngày | Mục đích | Yêu cầu của tôi | Kết quả AI trả về | Minh chứng |
|---|---|---|---|---|
| 30/10 | Review mã | Review toàn bộ mã của ba phần agent, backend, frontend, đối chiếu với yêu cầu trong file mô tả đề tài OpenGuardKids | Chỉ ra các module chưa nối nhau: agent chưa có WebSocket client, vòng đếm giờ không chạy | |
| 30/10 | Đánh giá tiến độ | Đánh giá mức hoàn thành của thành viên phụ trách backend và frontend theo từng đầu việc được giao | Bảng đối chiếu từng đầu việc, % ước lượng | |
| 30/10 | Kế hoạch | Đọc file kế hoạch các tuần tới, đánh giá có còn hợp với hiện trạng không; chỉ ra chỗ bất hợp lý, ước lượng khối lượng còn lại và đề xuất kế hoạch 2 tuần để xong khoảng 95% gồm sản phẩm, báo cáo, demo, bám sát file mô tả. Chỉ đề xuất, không sửa file | Kế hoạch cũ quá hạn và sai ưu tiên; đề xuất lại | |
| 30/10 | Thiết kế | Phân tích xem giao diện trẻ trên web có cần giữ khi máy trẻ đã có agent và khay hệ thống; chuyển giao diện đó từ web xuống ứng dụng cài cùng agent | Cần giao diện tối thiểu; bỏ "agent giả" trên web; khay hệ thống + cửa sổ, nối agent qua 127.0.0.1 có token | |
| 30/10 | Kiểm thử | Chạy thử toàn dự án, ghi lỗi phát hiện được vào readme theo từng vai phụ trách | Chạy thật server, agent, web; ghi lỗi vào 3 readme | |
| 31/10 | Phân công | Đề ra lịch đến 02/11: trưởng nhóm hoàn thiện agent và nối backend; người làm backend sửa lỗi tồn đọng và chia lại module để dễ bảo trì, bảo mật, rồi thiết kế lại web; người làm báo cáo viết sườn song song. Góp ý cách chia, không sửa file | Backend và trưởng nhóm quá tải | |
| 31/10 | Tài liệu | Viết lại 3 readme: lỗi chưa sửa của từng phần và phân công theo lịch trên; ghi rõ làm theo thứ tự ưu tiên, sửa lỗi backend bắt buộc xong trước 22h Chủ nhật, tái cấu trúc có thể lùi; đưa việc giao diện về đúng người phụ trách | 3 readme mới | `71c0cfd` |
| 31/10 | Sửa lỗi | Sửa các lỗi thuộc phần agent theo danh sách trong readme | Sửa 9 lỗi (WebSocket, vòng đếm giờ, khóa máy…); test 36/36; chưa thử khóa thật | `15470c2` |
| 31/10 | Sửa lỗi | Sửa tiếp các lỗi còn lại ở mục 5.2 của readme; cho biết bước kế tiếp và việc nào phải chờ hai thành viên kia | Ghi SQLite nhanh hơn, giữ quota qua khởi động lại, TLS, mã hóa khóa; một số phần chưa thử trên Windows thật | `15470c2` |

### Giai đoạn 3: Tính năng và hoàn thiện (01/11 – 10/11)

#### 3.1. Chốt agent

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 01/11 | Rà danh sách lỗi | Đối chiếu từng lỗi AG trong readme với mã hiện tại, phân loại đã xong, còn thiếu và chỉ kiểm được trên Windows thật | Bảng trạng thái AG trong `agent/readme.md` | `15470c2` |
| 01/11 | Sửa nốt và ngân sách nhóm | Sửa các lỗi còn mở; thêm hạn mức riêng cho từng nhóm ứng dụng, chỉ áp dụng khi chính sách đã xác thực chữ ký | `manager.py`, `client.py` (AG-23) | `15470c2` |
| 01/11 | Chạy dạng service | Xử lý việc service chạy ở Session 0 không nhìn thấy màn hình của trẻ; viết script cài và gỡ | `service.py`, `install_service.ps1`, `uninstall_service.ps1` | `15470c2` |
| 01/11 | Test hồi quy | Mỗi lỗi đã sửa phải có test tương ứng; ghi rõ mục nào chưa thử trên máy thật | `test_agent_fixes.py` | `15470c2` |

#### 3.2. Giao diện máy trẻ và chạy đầu cuối

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Nguồn dữ liệu | Cửa sổ "Góc của con" chỉ lấy dữ liệu thật từ agent qua IPC cục bộ; báo rõ khi agent chưa chạy | `child_view.py` | `2b62d12` |
| 03/11 | Giao diện | Hiển thị giờ còn lại, lý do bị chặn, cảnh báo khi phụ huynh khóa; thêm ghép đôi, xin giờ, báo chặn nhầm | `child_window.html` | `2b62d12` |
| 03/11 | Kiểm thử giao diện | Test các trường hợp tệp IPC thiếu hoặc hỏng, agent tắt rồi bật lại, văn bản không tin cậy phải được thoát ký tự | `test_child_view.py` | `2b62d12` |
| 03/11 | Chạy đầu cuối | Viết kịch bản nối agent với backend thật từ ghép đôi đến nhận lệnh; sửa lỗi đồng bộ lộ ra khi chạy | `e2e_with_backend.py`, `ws_client.py` | `2b62d12` |
| 03/11 | Hướng dẫn chạy | Viết hướng dẫn từ cài đặt đến chạy đủ máy chủ, web, agent, cửa sổ trẻ để thành viên mới làm theo được | `start_project.md` | `3250087` |

#### 3.3. Gộp đợt một và kiểm lại

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 04/11 | Gộp mã | Gộp bản sửa lỗi web, backend và thư mục `Desktop_ui/` của các thành viên vào nhánh chính; giữ cửa sổ trẻ vẫn dùng dữ liệu thật | Cửa sổ trẻ chuyển sang `Desktop_ui/` | `1b9edff` |
| 04/11 | Kiểm lại sau gộp | Chạy lại toàn bộ test, sửa chỗ lệch giữa giao diện mới và agent, bổ sung test | `test_child_view.py`, `test_agent_fixes.py` | `1b9edff` |

#### 3.4. Tính năng nâng cao

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 04/11 | Chọn tính năng | Xét các tính năng nâng cao của đề, chỉ ra phần nào thuộc agent và thứ tự làm để không ảnh hưởng chức năng bắt buộc | Phạm vi NC-1, 4, 5, 6, 7, 10 | `e10b9fa` |
| 04/11 | Nhắc nhở và nghỉ | Nhắc trẻ theo mốc thời gian và nhắc nghỉ sau khi dùng liên tục; trẻ không xóa được nhắc nhở của phụ huynh (NC-4) | `reminders.py` | `e10b9fa` |
| 04/11 | Giờ tập trung | Chặn ứng dụng giải trí nhưng giữ ứng dụng học tập, có hạn kết thúc và còn hiệu lực sau khi khởi động lại (NC-6) | `focus.py`, `rules.py`, `manager.py` | `e10b9fa` |
| 04/11 | Nhiệm vụ thưởng giờ | Trẻ báo hoàn thành, gửi lại được khi mất mạng, giờ chỉ cộng sau khi phụ huynh duyệt (NC-7) | `cache_manager.py`, `client.py` | `e10b9fa` |
| 04/11 | Mất kết nối | Cho phụ huynh đặt trước mức giải trí khi mất kết nối lâu, các trường mới phải nằm trong chữ ký HMAC (NC-1) | `cache_manager.py`, `service.py` | `e10b9fa` |
| 04/11 | Báo agent dừng | Gửi tín hiệu lên máy chủ trước khi agent tự dừng để phụ huynh biết (NC-5) | `service.py` | `e10b9fa` |
| 04/11 | Đưa lên giao diện | Bổ sung dữ liệu và thao tác IPC cho các tính năng mới để cửa sổ trẻ và khay hiển thị được | `child_view.py`, `agent_controller.py`, `tray_manager.py` | `e10b9fa` |
| 04/11 | Kiểm thử | Test từng tính năng bằng đối tượng giả; ghi rõ phần chưa thử máy thật và chưa ghép backend | `test_advanced_features.py` (12 test tại thời điểm đó) | `e10b9fa` |
| 04/11 | Chia phần còn lại | Phân việc máy chủ và web cho thành viên, ghi rõ giao kèo sự kiện với agent; chuyển kiểm thử tay sang readme frontend | 2 readme | `de442af` |
| 04/11 | Gộp giao diện mới | Gộp giao diện web mới của thành viên 2 và bảng màu giao diện trẻ với phần agent, không làm mất chức năng | Gộp 24 file | `fe142e6` |

#### 3.5. HTTPS, email và gộp đợt hai

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | HTTPS | Bật HTTPS cho web và máy chủ, thêm header bảo mật; vẫn chạy được trong mạng nội bộ khi demo | `vite.config.js`, `_headers`, `main.py` | `da9e7dd` |
| 08/11 | Gửi thư thật | Gửi thư qua SMTP, cấu hình bằng biến môi trường, không đưa mật khẩu vào mã | `mailer.py`, `.env.example` | `da9e7dd` |
| 08/11 | Quên mật khẩu | Đặt lại bằng liên kết dùng một lần, giới hạn số lần thử, không để lộ email nào đã đăng ký | `auth.py`, `PasswordRecovery.jsx` | `da9e7dd` |
| 08/11 | Kiểm thử bảo mật | Viết test cho đăng nhập, khóa tài khoản, truy cập chéo dữ liệu giữa phụ huynh và luồng đặt lại mật khẩu | `test_backend.py` | `da9e7dd` |
| 08/11 | Gộp nhánh | Gộp với tính năng nâng cao của thành viên 2: quên mật khẩu và gửi thư lấy bản mới, còn lại giữ bản của bạn ấy | Bỏ endpoint trùng, nâng cấp bảng CSDL cũ | `8a97149` |
| 08/11 | Sửa sau gộp | Không để SMTP chậm làm treo yêu cầu từ máy trẻ; sửa test cho khớp mailer mới | Gửi thư ở luồng nền | `8a97149` |

#### 3.6. Lỗi do tester báo

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | Gỡ quy tắc không tác dụng | Phụ huynh đã xóa hoặc đổi sang cho phép mà ứng dụng vẫn bị chặn: tìm nguyên nhân và sửa | `classifier.py`, `manager.py` | `2c0e992` |
| 08/11 | Thiếu giải thích khi chặn ứng dụng | Hiện lý do một lần, không lặp mỗi 2 giây, không làm đứng vòng đếm giờ | `manager.py`, `events.py` | `2c0e992` |
| 08/11 | Thiếu trang chặn web | Chạy trang giải thích mặc định, hỗ trợ HTTPS, đa luồng; cổng bận thì báo chứ không sập | `block_server.py` | `2c0e992` |
| 08/11 | Giờ giới nghiêm | Chế độ thử không khóa máy mà không ai biết: báo trạng thái lên máy chủ và giao diện trẻ | `status.py`, `child_view.py` | `2c0e992` |
| 08/11 | Test hồi quy | Viết test cho cả bốn lỗi, không khóa máy và không đổi DNS thật | `test_tester_fixes.py` | `2c0e992` |

#### 3.7. Tái cấu trúc

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | Lập phương án | Chỉ ra các file quá dài hoặc ôm nhiều trách nhiệm, đề xuất cách chia mà không đổi hành vi | Phương án chia module | `2c0e992` |
| 08/11 | Agent | Chia `service.py`, `cache_manager.py`, `client.py`, `tray_manager.py` thành module; gom test vào một thư mục | `agent_core/`, `local_cache/`, `sync_client/`, `tests/` | `2c0e992` |
| 08/11 | Backend và web | Xếp backend theo lớp API, lõi, dịch vụ; chia component web theo chức năng | `backend/app/`, `components/` | `2c0e992` |
| 08/11 | Dọn và kiểm lại | Xóa file thừa, gom tài liệu, cập nhật đường dẫn trong hướng dẫn chạy và chạy lại test | `docs/`, `start_project.md` | `2c0e992` |

### Giai đoạn 4: Kiểm tra theo đề, gộp mã, demo (29/11 – 01/12)

| Ngày | Mục đích | Yêu cầu của tôi | Kết quả AI trả về | Minh chứng |
|---|---|---|---|---|
| 29/11 | Soát thiết kế | Làm rõ chính sách khi mất mạng là fail-open hay fail-closed; giao diện trẻ có bắt buộc theo đề không; còn thiếu gì; có nên cho phụ huynh gọi mà trẻ không tắt được | Giao diện trẻ bắt buộc phải tự chạy (đang là lỗ hổng); không nên làm cuộc gọi cưỡng bức | |
| 29/11 | Vá lỗ hổng | Sửa toàn bộ phần thiếu liên quan đến mã; phần không thuộc mã thì liệt kê những thứ tôi cần chuẩn bị | Giao diện trẻ tự chạy, thêm thống kê cho trẻ; test 148/148, đầu cuối 44/44 | `a0a551a` |
| 29/11 | Tính năng mới | Làm tính năng "lời nhắn khẩn"; đánh giá việc bỏ quyền admin xem dữ liệu mọi trẻ có ảnh hưởng chức năng nào không | Làm xong; không ảnh hưởng chức năng đang dùng; test 153/153 | `a0a551a` |
| 29/11 | Quyết định | Giải thích vì sao không sửa lỗ hổng vượt lọc bằng IP hoặc VPN; nếu sửa lớn để tách tiến trình SYSTEM thì có rủi ro gì; tôi muốn điểm cao nhưng không muốn ôm quá sức | Không nên sửa lớn vì rủi ro hỏng chức năng cốt lõi | |
| 29/11 | Sửa hạn chế | Hạn chế nào đáng sửa về mã thì sửa; chỗ nghi ngờ lỗi cần xác minh thì ghi vào file ghi chú; lỗi đã hiện hữu thì sửa luôn | Sửa gán nhóm ứng dụng, chỉnh giờ rồi khởi động lại…; test 159/159, đầu cuối 49/49 | `a0a551a` |
| 29/11 | Gộp mã | Xử lý xung đột với giao diện mới của đồng đội ở trang Nhiệm vụ và `usePortal`: so tác dụng hai bên rồi viết lại phần giao nhau, không tạo bản phụ | Cảnh báo không dùng `push --force`; gộp giữ cả tính năng lẫn giao diện | `48989a3` |
| 29/11 | Chạy thử | Hướng dẫn cách chạy, xóa database khi quên tài khoản, mở lại cửa sổ trẻ, và danh sách việc cần kiểm thử | Hướng dẫn 4 cửa sổ lệnh, danh sách kiểm thử | |
| 01/12 | Phương án demo | Làm rõ demo một hay hai máy, có cần chung mạng, điều khiển bằng điện thoại và khóa máy thật có gỡ được không; hướng dẫn từng bước cấu hình khi điện thoại phát 4G | Demo bằng 1 laptop và điện thoại phát 4G | |
| 01/12 | Cấu hình demo | Đưa địa chỉ IP thành một biến dùng chung để dễ đổi; hướng dẫn pull mã mới, xóa database và chạy lại | `ogk-lab.ps1`, hướng dẫn chạy | `ogk-lab.ps1` |
| 01/12 | Gỡ lỗi | Tìm nguyên nhân máy trẻ vẫn vào được facebook.com dù đã cấu hình chặn | Không phải lỗi: agent ở chế độ thử, chưa đổi DNS | |
| 01/12 | Dọn máy | Tắt toàn bộ thành phần demo và đưa máy về trạng thái bình thường | Kiểm DNS, dịch vụ, tường lửa | |
| 01/12 | Kiểm tra lỗ hổng | Kiểm tra giả thuyết IPv6 làm lọt trang bị chặn; nếu đúng thì có nên chặn và đề có yêu cầu không | Nguyên nhân chính là chế độ thử; `--block-doh` đã chặn đường vòng | |
| 01/12 | Quyết định | Đánh giá đề xuất của bạn cùng nhóm: bỏ quy tắc ngừng trừ giờ giải trí khi không chạm chuột, bàn phím 5 phút | Không nên bỏ, đây là yêu cầu bắt buộc F1 | |

## 2. Trương Lâm Thành Danh – 25120174

- **Vai trò:** Phụ trách giao diện web giai đoạn đầu và khung giao diện cửa sổ máy trẻ; nghiệm thu lọc DNS, chặn DoH và phát hiện lách trong agent; kiểm thử sản phẩm (tester) trên máy thật và máy ảo
- **Công cụ:** Antigravity
- **Tài khoản git:** `toiladanhhaha-afk`

### Tổng quan

| Giai đoạn | Nội dung chính |
|---|---|
| 1. 25/10 – 30/10 | Khung web phụ huynh giai đoạn đầu, mô phỏng máy trẻ trên web, bảng quy tắc, lưới lịch tuần, biểu đồ |
| 2. 01/11 – 04/11 | Gỡ agent giả khỏi web, dựng cửa sổ máy trẻ (`Desktop_ui/`), chỉnh giao diện sát thực tế, script chạy thử; nghiệm thu lọc DNS, chặn DoH |
| 3. 07/11 – 10/11 | Kiểm thử ghép toàn hệ thống, phát hiện 7 lỗi nghiệp vụ, kiểm lại sau khi nhóm sửa và kiểm tính năng nâng cao; phát hiện các cách lách |
| 4. 01/12 | Cài đặt, cấu hình và gỡ lỗi môi trường chạy agent trên máy thật và máy ảo Windows |

### Giai đoạn 1: Dựng giao diện giai đoạn đầu (25/10 – 30/10)

#### 1.1. Khung cổng phụ huynh và bộ mô phỏng đầu tiên

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 25/10 | Khởi tạo dự án web | Dựng khung ứng dụng React + Vite theo đặc tả trong `frontend/readme.md`, tách sẵn tệp gọi API và dữ liệu mẫu để làm giao diện trước khi máy chủ hoàn chỉnh | `package.json`, `vite.config.js`, `services/api.js`, `mockData.js` | `19a4131` |
| 25/10 | Cổng phụ huynh | Thiết kế các màn hình chính cho cha mẹ: đăng nhập, tổng quan thời gian dùng máy của con, danh sách chặn web/ứng dụng, duyệt yêu cầu xin giờ và xem nhật ký | `ParentPortal.jsx`, `App.css` | `19a4131` |
| 25/10 | Mô phỏng máy trẻ tạm thời | Tạo màn hình giả lập phía trẻ ngay trên web (đồng hồ đếm ngược, nút xin thêm giờ, báo chặn nhầm) và thanh chuyển đổi hai vai để thử luồng tương tác khi chưa nối agent thật | `ChildAgent.jsx`, `App.jsx` | `19a4131` |

#### 1.2. Tách component quy tắc, lịch tuần và biểu đồ

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 30/10 | Bảng quy tắc ứng dụng | Tách phần quản lý quy tắc ứng dụng ra component riêng: thêm tên `.exe`, xếp nhóm học tập hay giải trí, đổi trạng thái chặn hoặc cho phép | `components/AppRulesTable.jsx` | `1f5c162` |
| 30/10 | Lưới lịch tuần | Viết component lưới thời gian biểu 7 ngày trong tuần để phụ huynh chọn khung giờ được dùng máy và đặt hạn mức ngày thường, cuối tuần | `components/WeeklyScheduleGrid.jsx` | `1f5c162` |
| 30/10 | Mở rộng dữ liệu mẫu | Bổ sung dữ liệu mẫu cho khớp với bảng quy tắc và lưới lịch tuần vừa tách để kiểm tra đủ các trạng thái hiển thị | `mockData.js` | `a4f83af` |
| 30/10 | Biểu đồ tuần | Thêm biểu đồ thống kê thời lượng học tập và giải trí các ngày trong tuần vào trang tổng quan của phụ huynh | `ParentPortal.jsx` | `f436722` |
| 30/10 | Khớp mã với nhóm | Sửa lỗi xung đột và chỉnh lại `ParentPortal.jsx` cho khớp với phần cập nhật thành viên khác vừa đưa lên | `ParentPortal.jsx` | `6ccaf52` |

### Giai đoạn 2: Chuyển giao diện trẻ xuống máy con, lọc DNS và chặn DoH (01/11 – 04/11)

#### 2.1. Bỏ agent giả trên web và dựng khung `Desktop_ui`

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 01/11 – 02/11 | Gỡ agent giả khỏi web | Theo thống nhất của nhóm, bỏ toàn bộ màn hình giả lập máy trẻ và nút chuyển vai trên web để web chỉ còn đúng chức năng dành cho phụ huynh | Xóa `ChildAgent.jsx`; sửa `App.jsx`, `ParentPortal.jsx` | `e13a7bb`, `aae03a1`, `e57398e` |
| 01/11 – 02/11 | Cửa sổ trẻ trên Windows | Viết ứng dụng cửa sổ trên máy tính cho trẻ bằng Python (`pywebview`) kèm biểu tượng khay hệ thống (`pystray`) để hiển thị giờ còn lại, nhập mã ghép đôi và gửi yêu cầu | `desktop_app.py`, `desktop_ui.py` | `9fd2587`, `704fb50` |
| 02/11 | Chia nhỏ thư mục `Desktop_ui` | Tách file giao diện máy trẻ đang dài thành các module theo trách nhiệm: quản lý cửa sổ, màn hình chính, khung thu gọn ở khay, trạng thái và bộ điều khiển | `tray_ui/Desktop_ui/` (`main_desktop_view.py`, `mini_tray_view.py`, `window_manager.py`, `agent_controller.py`, `agent_state.py`) | `b6c8318`, `1c012ee` |

#### 2.2. Chỉnh sát sử dụng thực tế và chuẩn bị chạy thử

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Danh sách ứng dụng mặc định | Tạo danh sách ứng dụng phổ biến trên Windows phân sẵn nhóm học tập, giải trí để phụ huynh chọn nhanh thay vì phải gõ tay từng tệp | `components/defaultAppRules.js`, `App.jsx`, `ParentPortal.jsx` | `45b4940`, `1e04506`, `45a49df` |
| 03/11 | Chỉnh giao diện máy trẻ | Bỏ các nút và số liệu mang tính trình diễn trong `Desktop_ui`, nối bộ điều khiển đọc trạng thái thật từ kênh cục bộ của agent | `Desktop_ui/agent_controller.py`, `main_desktop_view.py`, `window_manager.py` | `df65ada` |
| 03/11 | Script bật nhanh để test | Viết các file `.bat` mở nhanh máy chủ, web và agent trên máy cá nhân để chuẩn bị chuyển sang giai đoạn chạy kiểm thử lặp lại nhiều lần | `start_all.bat`, `start_backend.bat`, `start_frontend.bat`, `start_agent.bat` | `bb08ba0` |

#### 2.3. Nghiệm thu lọc DNS và chặn DoH

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 04/11 | Nghiệm thu lọc DNS | Viết bộ kiểm thử với danh sách tên miền bị chặn, tên miền học tập và điểm cuối DoH; xuất kết quả ra file làm minh chứng | `tools/acceptance/` | `1b9edff` |
| 04/11 | Chặn DoH | Chặn đường vòng DoH bằng luật tường lửa, chỉ bật khi được yêu cầu và luôn gỡ đúng luật của mình khi dừng (NC-10) | `doh_firewall.py`, script gỡ service | `e10b9fa` |

### Giai đoạn 3: Kiểm thử sản phẩm và phát hiện lách (07/11 – 10/11)

#### 3.1. Chạy ghép toàn hệ thống và phát hiện 7 lỗi thực tế

| Ngày | Bước | Yêu cầu | Kết quả kiểm thử | Minh chứng |
|---|---|---|---|---|
| 07/11 | Lập tình huống kiểm | Dựa trên file mô tả đề tài, liệt kê các ca kiểm thử biên dễ sai khi ghép thật web – máy chủ – agent (hạn mức rất nhỏ, từ chối/duyệt yêu cầu, cộng giờ, giới nghiêm, thêm rồi xóa luật chặn) | Danh sách kịch bản kiểm tay theo luồng phụ huynh – trẻ | `frontend/readme.md` |
| 07/11 – 08/11 | Phân tích lỗi phát hiện được | Khi chạy thật gặp các hiện tượng bất thường (từ chối yêu cầu báo lỗi `Input should be greater than or equal to 1`, xóa luật chặn `.exe` mà vẫn bị chặn, tới giờ giới nghiêm máy không khóa): hỏi cách khoanh vùng lỗi thuộc web, máy chủ hay agent để báo đúng người phụ trách | Tổng hợp **7 lỗi kèm bước tái hiện** gửi TV1 và TV2 (không tự sửa mã của thành viên khác) | Mục 2D `frontend/readme.md`, commit sửa `2c0e992` |
| 08/11 | Kiểm trên bản clone sạch | Hướng dẫn cách xóa sạch cơ sở dữ liệu máy chủ, thư mục dữ liệu ghép đôi của agent và đọc nhanh trạng thái `policy_version`, `is_paired` qua cổng IPC trước mỗi lượt test mới | Quy trình làm sạch dữ liệu và hàm PowerShell gọi `/ipc/status` | `frontend/readme.md` |

#### 3.2. Kiểm lại 7 lỗi đã sửa và kiểm các tính năng nâng cao

| Ngày | Bước | Yêu cầu | Kết quả kiểm thử | Minh chứng |
|---|---|---|---|---|
| 09/11 | Kiểm lại 7 lỗi (mục 2D) | Cách chạy agent với cờ `--enforce` và `--dns-port 53 --manage-dns` an toàn để kiểm khóa máy thật, gỡ quy tắc `.exe` trong 60 giây và xem trang giải thích chặn web qua HTTP/HTTPS | Chạy kiểm lại đủ 7 lỗi trên bản mới của nhánh `main`, đối chiếu với bộ test `test_tester_fixes.py` | Mục 2D `frontend/readme.md` |
| 09/11 – 10/11 | Kiểm tính năng nâng cao (mục 2C) | Giải thích cách thử nhanh hạn mức mất kết nối (`--offline-days 0.001`), cách kiểm tra luật tường lửa `OGK-DoH-*` đã được gỡ sạch sau khi tắt agent và cách đọc thư đặt lại mật khẩu dự phòng trong `backend/outbox/` khi không có mạng | Thực hiện kịch bản kiểm thử các mục NC-1 đến NC-10 và NC-11a, chụp màn hình và gửi bảng kết quả đạt/chưa đạt cho TV1 | Mục 2C `frontend/readme.md` |

#### 3.3. Phát hiện lách

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 10/11 | Phân tích cách lách | Liệt kê các cách trẻ có thể vượt kiểm soát và dấu hiệu agent phát hiện được | VPN, proxy, đổi DNS, tài khoản admin (NC-9) | `f4b7ad3` |
| 10/11 | Cài đặt | Phát hiện và báo cho phụ huynh lẫn trẻ, không tự can thiệp mạng; mỗi dấu hiệu chỉ báo một lần | `bypass_detector.py`, `events.py`, thông báo trên web | `f4b7ad3` |
| 10/11 | Kiểm thử và giới hạn | Test bằng dữ liệu giả, không báo nhầm card ảo hợp lệ; ghi rõ những trường hợp không phát hiện được | `test_advanced_features.py` | `f4b7ad3` |

### Giai đoạn 4: Cài đặt và gỡ lỗi triển khai trên máy thật & máy ảo (01/12)

| Ngày | Mục đích | Yêu cầu của tôi | Kết quả AI trả về | Minh chứng |
|---|---|---|---|---|
| 01/12 | Lệnh cài đặt | Xin bộ lệnh cài đặt và chạy dự án cho cả máy thật và máy ảo | Tổng hợp lệnh tạo `.venv`, chạy máy chủ và web (HTTP hoặc HTTPS qua LAN kèm `gen_cert.py`) trên máy thật; lệnh cài dịch vụ Windows hoặc chạy tay chế độ thực thi thật trên máy ảo | `start_project.md`, `install_service.ps1` |
| 01/12 | Đường dẫn Desktop | Thư mục dự án trên máy ảo đang để ở Desktop, yêu cầu chỉnh lại lệnh cài cho đúng | Đổi đường dẫn sang Desktop, thêm cờ `-AllowWritableInstallDir` vì script mặc định chặn thư mục người dùng thường ghi được; lưu ý nếu tách tài khoản trẻ riêng thì nên chép sang `C:\Program Files` | |
| 01/12 | Gỡ lỗi lệnh cài dịch vụ | Dán lỗi PowerShell không tìm thấy `C:\Users\admin\Desktop\OpenGuardKids\...` và lỗi cú pháp `The '<' operator is reserved` khi chạy `install_service.ps1` | Chỉ ra lỗi do để nguyên dấu `< >` ở chỗ điền IP, vân tay và lệch thư mục Desktop giữa các tài khoản; kiểm tra luôn `backend/certs/cert.pem` trên máy thật, phát hiện chứng chỉ cũ cấp cho `172.20.10.2` lệch với IP hiện tại `192.168.1.5` nên hướng dẫn sinh lại chứng chỉ | `certs/cert.pem`, `gen_cert.py` |
| 01/12 | Quy trình trên máy ảo | Yêu cầu gom gọn lại các bước thao tác chỉ dành riêng cho máy ảo | Đưa lệnh tự tìm đường dẫn thư mục `agent` trên máy ảo, hai lựa chọn cài dịch vụ hoặc chạy tay và lệnh `Get-Service OGKAgentService` kiểm tra | |
| 01/12 | Cài thư viện máy ảo | Hỏi cách tải các thư viện Python cho agent trên máy ảo khi thư mục để ở Desktop | Hướng dẫn mở PowerShell trực tiếp từ thanh địa chỉ thư mục `agent`, tạo `.venv`, cài `requirements.txt` và lệnh `import` kiểm tra một lượt 8 thư viện bắt buộc | `agent/requirements.txt` |
| 01/12 | Lỗi thiếu DLL `pywin32` | Dán lỗi `ImportError: DLL load failed while importing win32api` và lỗi tương tự với `pywintypes` khi chạy `pywin32_postinstall.py -install` | Chẩn đoán máy ảo Windows mới thiếu gói Visual C++ Redistributable; đưa lệnh tải và cài `vc_redist.x64.exe` rồi chạy lại hậu cài đặt `pywin32` | |
| 01/12 | Chặn chạy script `.ps1` | Dán lỗi `Activate.ps1 cannot be loaded because running scripts is disabled on this system`, sau đó xin lại trọn bộ lệnh cài thư viện trên máy ảo | Đưa lệnh mở quyền `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force` và gộp toàn bộ bước cài đặt thành một khối lệnh liền mạch | |
| 01/12 | Lệch phiên bản `.venv` | Dán traceback khi mở `desktop_ui`: báo thiếu `_cffi_backend` dù tìm thấy tệp `_cffi_backend.cp314-win_amd64.pyd`, kéo theo lỗi không nạp được `.NET runtime` | Tìm ra nguyên nhân gốc là thư mục `.venv` của máy thật (Python 3.14) bị chép nguyên sang máy ảo khác phiên bản Python; hướng dẫn xóa hẳn `.venv` cũ và tạo mới | |
| 01/12 | Thiếu `python` trong PATH | Dán lỗi `Python was not found` sau khi đã xóa `.venv` cũ trên máy ảo | Hướng dẫn kiểm tra qua `py --version` (kèm lệnh tải cài Python 3.12 cho mọi người dùng nếu máy ảo chưa cài) | Máy ảo có sẵn Python 3.15.2 (`py -m venv .venv`) |
| 01/12 | Máy ảo mất phân giải DNS | Dán lỗi `Failed to resolve 'pypi.org'` khi chạy `pip install -r requirements.txt` trong `.venv` mới tạo | Phát hiện lần chạy agent trước đã đổi DNS card mạng máy ảo về `127.0.0.1`, khi agent dừng thì máy mất phân giải tên miền; đưa lệnh `Set-DnsClientServerAddress -ResetServerAddresses` và `ipconfig /flushdns` | `Resolve-DnsName pypi.org` thông mạng, cài đủ thư viện |

## 3. Huỳnh Hải Đăng – 25120002

- **Vai trò:** Phụ trách backend (máy chủ, cơ sở dữ liệu, bảo mật); nối web với backend, làm lại giao diện web; sửa lỗi agent ở giai đoạn cuối
- **Công cụ:** Antigravity
- **Tài khoản git:** `loserworker123`

### Tổng quan

| Giai đoạn | Nội dung chính |
|---|---|
| 1. 25/10 | Dựng backend: cơ sở dữ liệu, đăng nhập, ghép đôi, chính sách, lệnh khẩn, web tạm để chạy thử |
| 2. 30/10 – 31/10 | Nối giao diện với backend thật, sửa các lỗi backend BE-01 đến BE-17 |
| 3. 03/11 – 04/11 | Sửa lỗi frontend FE-01 đến FE-10, tách code và làm lại giao diện |
| 4. 07/11 – 10/11 | Tính năng nâng cao NC-1 đến NC-8, NC-11a, chỉnh giao diện lần hai |
| 5. 30/11 – 01/12 | Sửa lỗi agent, chống né chặn, đo hạn mức, lưu lệnh khẩn, trang quản trị |

### Giai đoạn 1: Dựng backend (25/10)

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 25/10 | Cơ sở dữ liệu | Dựng database bằng FastAPI, SQLite, SQLAlchemy với 8 bảng, bật WAL và foreign key. Bảng sự kiện chỉ lưu đúng 7 trường của đề, tên miền cắt về cấp hai, quá 90 ngày thì tự xóa | `models.py`, `database.py`, `PRIVACY.md` | `2e9dde1` |
| 25/10 | Đăng ký, đăng nhập | Mật khẩu tối thiểu 10 ký tự, băm Argon2id, sai 5 lần khóa 15 phút, phiên nằm trong cookie HttpOnly 12 giờ. Phụ huynh này không xem được dữ liệu con của người khác | `routers/auth.py`, `security.py` | `2e9dde1` |
| 25/10 | Ghép đôi thiết bị | Phụ huynh đồng ý rồi mới tạo được mã 8 ký tự, dùng một lần, hết hạn sau 10 phút. Ghép xong máy trẻ nhận access token 15 phút, refresh token và khóa kiểm chữ ký chính sách | `routers/enroll.py` | `2e9dde1` |
| 25/10 | Chính sách có chữ ký | Phụ huynh chỉnh hạn mức, giờ giới nghiêm, lịch tuần 7x48 ô, nhóm web, luật ứng dụng. Mỗi lần lưu tăng phiên bản và ký HMAC-SHA256, nhật ký ghi ai sửa, lúc nào, giá trị cũ và mới | `routers/policy.py` | `2e9dde1` |
| 25/10 | Lệnh khẩn, yêu cầu, báo cáo | Lệnh khóa, mở khóa, cộng giờ tới máy trẻ trong 5 giây. Máy trẻ gửi sự kiện theo lô, gửi lại không ghi trùng. Có báo cáo top 10 và duyệt yêu cầu của trẻ | `ws_manager.py`, `routers/telemetry.py`, `routers/reports.py`, `demo_flow.py` | `2e9dde1` |
| 25/10 | Web tạm để chạy thử | Dựng nhanh một web React đủ các trang cơ bản và giả lập máy trẻ nối WebSocket, để thử backend khi chưa có agent thật | `App.jsx`, `AgentSimulatorWidget.jsx`, các trang trong `pages/` | `26a7ca1` |

### Giai đoạn 2: Nối giao diện và sửa lỗi backend (30/10 – 31/10)

#### 2.1. Đưa giao diện DANH-FE vào backend thật

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 30/10 | Đổi giao diện | Dùng giao diện ở nhánh `feature/DANH-FE` thay cho web tạm, nối vào backend thật và chụp màn hình lại. Chỗ nào không khớp thì sửa giao diện theo backend | Bỏ dữ liệu mẫu, thêm `ogkAdapter.js` để đổi dữ liệu máy chủ sang dạng giao diện cần, thêm proxy `/api`, `/ws` trong Vite | `00bfcb5` |

#### 2.2. Lỗi xác thực và phân quyền

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 31/10 | BE-01: API agent không kiểm token | Làm BE-01 tới BE-03 trước, bàn cách sửa rồi mới code. Ai biết `device_id` cũng gửi được dữ liệu thay máy trẻ, nên phải bắt có access token | Thiếu hoặc sai token trả 401, máy bị thu hồi trả 403 | `c309847` |
| 31/10 | BE-02: WebSocket nhận mọi kết nối | Kiểm token trước khi chấp nhận kết nối. Sửa xong hỏi thêm còn rủi ro bảo mật nào không, rồi yêu cầu sửa luôn | Token gửi qua header thay vì URL, thu hồi thiết bị thì đóng kết nối ngay | `db5a7da`, `a0048e3` |
| 31/10 | BE-03: ghi sự kiện vào nhà khác | Cả lô sự kiện phải thuộc đúng thiết bị của token và có giới hạn số lượng | Lô sai trả 403 và không ghi gì, tối đa 500 sự kiện mỗi lô | `d469cb1` |
| 31/10 | BE-05: duyệt một yêu cầu hai lần | Mỗi yêu cầu của trẻ chỉ được duyệt một lần, kể cả khi bấm gần như cùng lúc | Lần duyệt sau trả 409, không cộng giờ thêm | `1d4acd7` |
| 31/10 | BE-07: thiếu CSRF token vẫn qua | Đăng nhập bằng cookie thì thao tác ghi nào cũng phải có CSRF token đúng | Thiếu hoặc sai token trả 403 | `599ee53` |
| 31/10 | BE-11: lộ email đã đăng ký | Sai email hay sai mật khẩu đều báo cùng một câu, thời gian trả lời ngang nhau | Đăng nhập không còn lộ email. Trang đăng ký vẫn báo email đã tồn tại | `1b33aa1` |
| 31/10 | BE-13: xác thực hai lớp chưa chạy | Bật TOTP rồi thì đăng nhập phải hỏi mã 6 số, mã đã dùng không dùng lại được | TOTP theo RFC 6238 trong `security.py` | `13116a8` |

#### 2.3. Lỗi dữ liệu, cấu hình và vận hành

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

### Giai đoạn 3: Sửa lỗi frontend và làm lại giao diện (03/11 – 04/11)

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Phần backend còn sót | Kéo code mới, kiểm backend còn việc gì không trước khi qua frontend | Trang `/demo` chạy lại được, lưu chính sách sai tên trường thì trả 422 | `fa27f20`, `b651af8` |
| 03/11 | FE-02: lưu mà không có tác dụng | Lịch tuần, hạn mức và luật ứng dụng phải lưu thật xuống máy chủ | Lưu qua `PUT /policy`, đã đối chiếu dữ liệu máy chủ sau khi bấm lưu | `04609ff` |
| 03/11 | FE-03: thiếu chức năng bắt buộc | Thêm nút cộng 15 phút, nút xóa dữ liệu hai bước, ô đồng ý trước khi tạo mã, nhật ký có IP và giá trị cũ, mới | `ParentPortal.jsx`, bước một không xóa gì, bước hai mới xóa | `04609ff` |
| 03/11 | FE-04: token trong localStorage | Chỉ dùng cookie HttpOnly, tải lại trang vẫn còn đăng nhập | `services/api.js`, `document.cookie` không đọc được token | `04609ff` |
| 03/11 | Các lỗi FE còn lại | Bỏ tên miền cờ bạc thật khỏi dữ liệu mẫu, không tự bịa mã SHA-256, sửa hết lỗi eslint | eslint 0 lỗi, thư viện biểu đồ chỉ tải khi cần | `04609ff`, `e1255e1` |
| 04/11 | Tách code và đổi giao diện web | Đọc các việc trong readme rồi làm luôn: tách `ParentPortal.jsx` khoảng 2300 dòng, làm lại giao diện khác bản demo | Còn 55 dòng, tách thành `pages/`, `layout/`, `hooks/usePortal.js` | `2eea7ad` |
| 04/11 | Đổi màu giao diện máy trẻ | Bỏ màu đỏ cảnh báo và các chữ nội bộ như NT1, không đụng file logic của thành viên khác | `child_theme.py`, tông xanh ngọc và cam ấm | `9d3e04d` |

### Giai đoạn 4: Tính năng nâng cao và chỉnh giao diện (07/11 – 10/11)

#### 4.1. Các tính năng nâng cao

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

#### 4.2. Chỉnh giao diện lần hai

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 10/11 | Thông tin còn thiếu ở máy trẻ | Làm phần máy trẻ trước: hiện hạn mức khi mất kết nối và báo rõ khi máy đã bị gỡ | `main_desktop_view.py`, thẻ riêng kèm cách kết nối lại | `1611ce7` |
| 10/11 | Khung web mới | Nền sáng, một màu nhấn, đồng bộ với máy trẻ, font để sẵn trong ứng dụng | `index.css`, `PortalShell.jsx` | `d871ae9` |
| 10/11 | Làm gọn trang đăng nhập và cả web | Làm lại trang đăng nhập cho gọn rồi áp dụng cho cả web. Sau đó bỏ hết logo, chữ hướng dẫn, và chỉ dùng tiếng Việt trừ tên ứng dụng | `AuthPage.jsx`, `PasswordRecovery.jsx`, các trang bên trong; nhật ký hiện thành câu thay vì mã như `APPROVE_TASK` | `4b8fd09` |

### Giai đoạn 5: Sửa lỗi agent và hoàn thiện (30/11 – 01/12)

#### 5.1. Kiểm lại toàn bộ và chống né chặn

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

#### 5.2. Giao diện máy trẻ, lệnh khẩn và trang quản trị

| Ngày | Bước | Yêu cầu | Kết quả | Minh chứng |
|---|---|---|---|---|
| 01/12 | Banner hết giờ bị sai | Xin xem hình giao diện máy trẻ, thấy banner báo sắp khóa máy dù mới dùng 0/60 phút thì yêu cầu tìm hiểu và sửa | Chỉ hiện đếm ngược khi ân hạn đang chạy thật, có test kèm theo | `status.py`, `6b2b2c1` |
| 01/12 | Làm lại cửa sổ của trẻ | Làm cửa sổ chính và ô nhỏ phẳng, gọn hơn, cho xem trước rồi mới commit | Sửa luôn lỗi ô nhập mã ghép đôi bị xóa mỗi 3 giây | `main_desktop_view.py`, `mini_tray_view.py`, `a8f4277` |
| 01/12 | D3: mất lệnh khẩn khi khởi động lại | Lệnh gửi lúc máy trẻ offline không được mất khi máy chủ khởi động lại | Bảng `pending_commands`, mỗi lệnh giao một lần, quá 7 ngày thì bỏ | `ws_manager.py`, `a50f3a9` |
| 01/12 | D5: trang quản trị | Làm trang web cho vai trò admin, backend đã có API | Xem số liệu tổng, mở khóa tài khoản; tài khoản thường không vào được | `AdminPage.jsx`, `db6394a` |
