# Nhật ký sử dụng AI trong quá trình xây dựng OpenGuardKids

- **Người thực hiện:** [Họ tên – MSSV], tài khoản git `thansouuu`
- **Vai trò:** Trưởng nhóm, phụ trách agent trên máy trẻ; gộp mã của cả nhóm
- **Công cụ:** Claude Code (Claude Sonnet 5.5)
- **Phạm vi:** chỉ phần xây dựng sản phẩm, không gồm viết báo cáo và ôn vấn đáp

## Cách đọc

| Ký hiệu | Nguồn | Độ tin cậy |
|---|---|---|
| **LS** | Lấy từ lịch sử phiên Claude Code còn lưu | Yêu cầu được biên tập lại cho đầy đủ, rõ ý từ câu gốc, không phải trích nguyên văn; kết quả và số test là do AI báo cáo |
| **TD** | Nội suy từ nội dung các commit và cách đặt câu hỏi ở các phiên còn lưu | Yêu cầu là **nội suy**, không phải prompt thật; commit và file là có thật, nhưng không phải commit nào cũng còn bằng chứng có AI tham gia |

Ở các mục TD, mỗi việc lớn được tách thành các bước dựa trên nội dung commit. Số dòng thể hiện khối lượng công việc, không phải số prompt đã gõ thực tế.

## Tổng quan

| Giai đoạn | Nội dung chính | Nguồn |
|---|---|---|
| 1. 18/10 – 26/10 | Khung dự án, lọc DNS, theo dõi ứng dụng, service, đồng bộ | TD |
| 2. 30/10 – 31/10 | Review, lập kế hoạch, phân việc, sửa lỗi agent | LS |
| 3. 01/11 – 10/11 | Giao diện trẻ, kiểm thử nghiệm thu, tính năng nâng cao, gộp mã, HTTPS, email, sửa lỗi tester, tái cấu trúc, chống lách | TD |
| 4. 29/11 – 01/12 | Vá lỗ hổng theo đề, lời nhắn khẩn, gộp mã, chạy thử, chuẩn bị demo | LS |

## Giai đoạn 1: Dựng nền (18/10 – 26/10) – TD

### 1.1. Khung dự án và hai lõi của agent

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 18/10 | Phân tích đề | Đọc file mô tả đề tài, liệt kê yêu cầu bắt buộc theo từng phần agent, máy chủ, web và đề xuất cấu trúc thư mục để ba người làm song song ít đụng nhau | Cấu trúc `agent/`, `backend/`, `frontend/`, `README.md` | `d1b74ff` |
| 18/10 | Lõi lọc DNS | Viết máy chủ DNS cục bộ: tên miền bị chặn trỏ về trang giải thích, tên miền còn lại chuyển tiếp lên DNS ngoài; tách luật lọc khỏi phần mạng | `dns_server.py`, `rules.py`, `block_server.py`, `adapter_config.py` | `d1b74ff` |
| 18/10 | Lõi theo dõi ứng dụng | Viết phần nhận biết ứng dụng đang dùng, phân nhóm học tập hay giải trí và đếm thời gian theo hạn mức | `tracker.py`, `classifier.py`, `manager.py`, `models.py` | `d1b74ff` |
| 18/10 | Kiểm thử và chạy thử | Viết test cho hai lõi và script chạy trực tiếp để quan sát kết quả mà không phải cài service | `test_dns.py`, `test_monitor.py`, `run_live*.py` | `d1b74ff` |
| 18/10 | Đặc tả cho thành viên | Viết yêu cầu cho backend và frontend: chức năng, dữ liệu trao đổi với agent, thứ tự làm | 2 readme | `d1b74ff` |

### 1.2. Đối chiếu lại với yêu cầu của thầy

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 24/10 | Soát khoảng thiếu | So phần đã viết với từng mục trong file đề, chỉ ra mục nào chưa có, mục nào làm chưa đúng | Danh sách việc cần bổ sung | `ba17deb` |
| 24/10 | Mở rộng lọc web | Bổ sung nhóm chặn, danh sách cho phép, tìm kiếm an toàn theo đúng đề; cập nhật test | `rules.py`, `dns_server.py`, `test_dns.py` | `ba17deb` |
| 24/10 | Hoàn thiện thời gian sử dụng | Bổ sung hạn mức ngày thường và cuối tuần, khung giờ, cảnh báo trước khi hết giờ; không trừ giờ khi không thao tác | `manager.py`, `models.py`, `classifier.py`, `test_monitor.py` | `ba17deb` |
| 24/10 | Cập nhật đặc tả | Viết lại yêu cầu của backend và frontend cho khớp với phần agent vừa đổi | 2 readme | `ba17deb` |

### 1.3. Gộp mã và hoàn thiện agent

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 26/10 | Gộp mã | Gộp phần backend, frontend và `PRIVACY.md` của các thành viên vào main, giữ nguyên phần agent | Gộp 38 file | `fc3384b` |
| 26/10 | Lưu trữ cục bộ | Thiết kế bộ đệm SQLite có mã hóa để agent vẫn chạy khi mất mạng; chỉ lưu tên miền, chống gửi trùng, tự xóa dữ liệu quá 90 ngày | `cache_manager.py` | `1328fcb` |
| 26/10 | Đồng bộ máy chủ | Viết phần ghép đôi bằng mã, nhận chính sách có chữ ký HMAC, lệnh khẩn và ghim chứng chỉ TLS | `sync_client/client.py` | `1328fcb` |
| 26/10 | Service và khay hệ thống | Nối các lõi thành một service, thêm biểu tượng khay và kênh IPC cục bộ có token để trẻ xem giờ, xin thêm giờ | `service.py`, `tray_manager.py` | `1328fcb` |
| 26/10 | Kiểm thử tổng hợp | Viết test cho bộ đệm, hết hạn chính sách, chứng chỉ lạ, IPC và đồng bộ từ đầu đến cuối | `test_agent_full.py` | `1328fcb` |
| 26/10 | Kế hoạch | Lập kế hoạch các tuần còn lại và ghi việc kế tiếp của từng người | File kế hoạch, readme | `1328fcb` |
| 26/10 | Phân việc | Xem lại khối lượng của frontend và backend, chia lại cho cân giữa hai người | Sửa 2 readme | `f3cb3af` |

## Giai đoạn 2: Review và sửa lỗi (30/10 – 31/10) – LS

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

## Giai đoạn 3: Tính năng và hoàn thiện (01/11 – 10/11) – TD

### 3.1. Chốt agent

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 01/11 | Rà danh sách lỗi | Đối chiếu từng lỗi AG trong readme với mã hiện tại, phân loại đã xong, còn thiếu và chỉ kiểm được trên Windows thật | Bảng trạng thái AG trong `agent/readme.md` | `15470c2` |
| 01/11 | Sửa nốt và ngân sách nhóm | Sửa các lỗi còn mở; thêm hạn mức riêng cho từng nhóm ứng dụng, chỉ áp dụng khi chính sách đã xác thực chữ ký | `manager.py`, `client.py` (AG-23) | `15470c2` |
| 01/11 | Chạy dạng service | Xử lý việc service chạy ở Session 0 không nhìn thấy màn hình của trẻ; viết script cài và gỡ | `service.py`, `install_service.ps1`, `uninstall_service.ps1` | `15470c2` |
| 01/11 | Test hồi quy | Mỗi lỗi đã sửa phải có test tương ứng; ghi rõ mục nào chưa thử trên máy thật | `test_agent_fixes.py` | `15470c2` |

### 3.2. Giao diện máy trẻ và chạy đầu cuối

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Nguồn dữ liệu | Cửa sổ "Góc của con" chỉ lấy dữ liệu thật từ agent qua IPC cục bộ; báo rõ khi agent chưa chạy | `child_view.py` | `2b62d12` |
| 03/11 | Giao diện | Hiển thị giờ còn lại, lý do bị chặn, cảnh báo khi phụ huynh khóa; thêm ghép đôi, xin giờ, báo chặn nhầm | `child_window.html` | `2b62d12` |
| 03/11 | Kiểm thử giao diện | Test các trường hợp tệp IPC thiếu hoặc hỏng, agent tắt rồi bật lại, văn bản không tin cậy phải được thoát ký tự | `test_child_view.py` | `2b62d12` |
| 03/11 | Chạy đầu cuối | Viết kịch bản nối agent với backend thật từ ghép đôi đến nhận lệnh; sửa lỗi đồng bộ lộ ra khi chạy | `e2e_with_backend.py`, `ws_client.py` | `2b62d12` |
| 03/11 | Hướng dẫn chạy | Viết hướng dẫn từ cài đặt đến chạy đủ máy chủ, web, agent, cửa sổ trẻ để thành viên mới làm theo được | `start_project.md` | `3250087` |

### 3.3. Gộp đợt một và kiểm thử nghiệm thu

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 04/11 | Gộp mã | Gộp bản sửa lỗi web, backend và thư mục `Desktop_ui/` của các thành viên vào nhánh chính; giữ cửa sổ trẻ vẫn dùng dữ liệu thật | Cửa sổ trẻ chuyển sang `Desktop_ui/` | `1b9edff` |
| 04/11 | Kiểm lại sau gộp | Chạy lại toàn bộ test, sửa chỗ lệch giữa giao diện mới và agent, bổ sung test | `test_child_view.py`, `test_agent_fixes.py` | `1b9edff` |
| 04/11 | Nghiệm thu lọc DNS | Viết bộ kiểm thử với danh sách tên miền bị chặn, tên miền học tập và điểm cuối DoH; xuất kết quả ra file làm minh chứng | `tools/acceptance/` | `1b9edff` |

### 3.4. Tính năng nâng cao

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 04/11 | Chọn tính năng | Xét các tính năng nâng cao của đề, chỉ ra phần nào thuộc agent và thứ tự làm để không ảnh hưởng chức năng bắt buộc | Phạm vi NC-1, 4, 5, 6, 7, 10 | `e10b9fa` |
| 04/11 | Nhắc nhở và nghỉ | Nhắc trẻ theo mốc thời gian và nhắc nghỉ sau khi dùng liên tục; trẻ không xóa được nhắc nhở của phụ huynh (NC-4) | `reminders.py` | `e10b9fa` |
| 04/11 | Giờ tập trung | Chặn ứng dụng giải trí nhưng giữ ứng dụng học tập, có hạn kết thúc và còn hiệu lực sau khi khởi động lại (NC-6) | `focus.py`, `rules.py`, `manager.py` | `e10b9fa` |
| 04/11 | Nhiệm vụ thưởng giờ | Trẻ báo hoàn thành, gửi lại được khi mất mạng, giờ chỉ cộng sau khi phụ huynh duyệt (NC-7) | `cache_manager.py`, `client.py` | `e10b9fa` |
| 04/11 | Mất kết nối | Cho phụ huynh đặt trước mức giải trí khi mất kết nối lâu, các trường mới phải nằm trong chữ ký HMAC (NC-1) | `cache_manager.py`, `service.py` | `e10b9fa` |
| 04/11 | Báo agent dừng | Gửi tín hiệu lên máy chủ trước khi agent tự dừng để phụ huynh biết (NC-5) | `service.py` | `e10b9fa` |
| 04/11 | Chặn DoH | Chặn đường vòng DoH bằng luật tường lửa, chỉ bật khi được yêu cầu và luôn gỡ đúng luật của mình khi dừng (NC-10) | `doh_firewall.py`, script gỡ service | `e10b9fa` |
| 04/11 | Đưa lên giao diện | Bổ sung dữ liệu và thao tác IPC cho các tính năng mới để cửa sổ trẻ và khay hiển thị được | `child_view.py`, `agent_controller.py`, `tray_manager.py` | `e10b9fa` |
| 04/11 | Kiểm thử | Test từng tính năng bằng đối tượng giả; ghi rõ phần chưa thử máy thật và chưa ghép backend | `test_advanced_features.py` (12 test tại thời điểm đó) | `e10b9fa` |
| 04/11 | Chia phần còn lại | Phân việc máy chủ và web cho thành viên, ghi rõ giao kèo sự kiện với agent; chuyển kiểm thử tay sang readme frontend | 2 readme | `de442af` |
| 04/11 | Gộp giao diện mới | Gộp giao diện web mới của thành viên 2 và bảng màu giao diện trẻ với phần agent, không làm mất chức năng | Gộp 24 file | `fe142e6` |

### 3.5. HTTPS, email và gộp đợt hai

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | HTTPS | Bật HTTPS cho web và máy chủ, thêm header bảo mật; vẫn chạy được trong mạng nội bộ khi demo | `vite.config.js`, `_headers`, `main.py` | `da9e7dd` * |
| 08/11 | Gửi thư thật | Gửi thư qua SMTP, cấu hình bằng biến môi trường, không đưa mật khẩu vào mã | `mailer.py`, `.env.example` | `da9e7dd` * |
| 08/11 | Quên mật khẩu | Đặt lại bằng liên kết dùng một lần, giới hạn số lần thử, không để lộ email nào đã đăng ký | `auth.py`, `PasswordRecovery.jsx` | `da9e7dd` * |
| 08/11 | Kiểm thử bảo mật | Viết test cho đăng nhập, khóa tài khoản, truy cập chéo dữ liệu giữa phụ huynh và luồng đặt lại mật khẩu | `test_backend.py` | `da9e7dd` * |
| 08/11 | Gộp nhánh | Gộp với tính năng nâng cao của thành viên 2: quên mật khẩu và gửi thư lấy bản mới, còn lại giữ bản của bạn ấy | Bỏ endpoint trùng, nâng cấp bảng CSDL cũ | `8a97149` * |
| 08/11 | Sửa sau gộp | Không để SMTP chậm làm treo yêu cầu từ máy trẻ; sửa test cho khớp mailer mới | Gửi thư ở luồng nền | `8a97149` * |

### 3.6. Lỗi do tester báo

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | Gỡ quy tắc không tác dụng | Phụ huynh đã xóa hoặc đổi sang cho phép mà ứng dụng vẫn bị chặn: tìm nguyên nhân và sửa | `classifier.py`, `manager.py` | `2c0e992` |
| 08/11 | Thiếu giải thích khi chặn ứng dụng | Hiện lý do một lần, không lặp mỗi 2 giây, không làm đứng vòng đếm giờ | `manager.py`, `events.py` | `2c0e992` |
| 08/11 | Thiếu trang chặn web | Chạy trang giải thích mặc định, hỗ trợ HTTPS, đa luồng; cổng bận thì báo chứ không sập | `block_server.py` | `2c0e992` |
| 08/11 | Giờ giới nghiêm | Chế độ thử không khóa máy mà không ai biết: báo trạng thái lên máy chủ và giao diện trẻ | `status.py`, `child_view.py` | `2c0e992` |
| 08/11 | Test hồi quy | Viết test cho cả bốn lỗi, không khóa máy và không đổi DNS thật | `test_tester_fixes.py` | `2c0e992` |

### 3.7. Tái cấu trúc

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 08/11 | Lập phương án | Chỉ ra các file quá dài hoặc ôm nhiều trách nhiệm, đề xuất cách chia mà không đổi hành vi | Phương án chia module | `2c0e992` |
| 08/11 | Agent | Chia `service.py`, `cache_manager.py`, `client.py`, `tray_manager.py` thành module; gom test vào một thư mục | `agent_core/`, `local_cache/`, `sync_client/`, `tests/` | `2c0e992` |
| 08/11 | Backend và web | Xếp backend theo lớp API, lõi, dịch vụ; chia component web theo chức năng | `backend/app/`, `components/` | `2c0e992` |
| 08/11 | Dọn và kiểm lại | Xóa file thừa, gom tài liệu, cập nhật đường dẫn trong hướng dẫn chạy và chạy lại test | `docs/`, `start_project.md` | `2c0e992` |

### 3.8. Chống lách

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 10/11 | Phân tích cách lách | Liệt kê các cách trẻ có thể vượt kiểm soát và dấu hiệu agent phát hiện được | VPN, proxy, đổi DNS, tài khoản admin (NC-9) | `f4b7ad3` |
| 10/11 | Cài đặt | Phát hiện và báo cho phụ huynh lẫn trẻ, không tự can thiệp mạng; mỗi dấu hiệu chỉ báo một lần | `bypass_detector.py`, `events.py`, thông báo trên web | `f4b7ad3` |
| 10/11 | Kiểm thử và giới hạn | Test bằng dữ liệu giả, không báo nhầm card ảo hợp lệ; ghi rõ những trường hợp không phát hiện được | `test_advanced_features.py` | `f4b7ad3` |

\* Commit có dòng `Co-Authored-By: Claude Sonnet 5.5`, tức có bằng chứng AI tham gia dù không còn hội thoại.

## Giai đoạn 4: Kiểm tra theo đề, gộp mã, demo (29/11 – 01/12) – LS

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

## Kiểm chứng và những chỗ AI chưa đúng

- **AI tự đính chính:** hướng dẫn tắt IPv6 được đưa ra khi chưa đọc phần tường lửa trong mã mới (01/12).
- **Giải thích chưa đạt:** câu "Không sửa" cho lỗ hổng VPN/IP quá ngắn và chưa đúng, tôi phải hỏi lại (29/11).
- **Mã gây hiểu nhầm:** đoạn AI viết in cả traceback khi chạy tay, khiến tôi tưởng lỗi (29/11).
- **Test đạt chưa đủ:** ngày 30/10 test có sẵn đạt hết nhưng chạy thật vẫn lộ nhiều lỗi, vì test dùng đối tượng giả.
- **Chưa thử:** tại các thời điểm ghi trong nhật ký, chưa thử service cài thật, khóa máy thật và demo bằng điện thoại.

## Tự đánh giá

- **AI giúp nhiều nhất:** review đối chiếu với đề, viết và sửa mã, viết test, gộp xung đột, hướng dẫn chạy.
- **Phần tôi quyết định:** phân công và hạn cho nhóm, chuyển giao diện trẻ xuống máy trẻ, không tách tiến trình SYSTEM, giữ quy tắc 5 phút.
- **Điểm yếu trong cách dùng:** nhiều lần giao trọn việc ("tiến hành sửa hết") và dựa vào số test do AI báo, ít tự kiểm lại.
- **Bài học:** test tự động đạt chưa có nghĩa là chạy đúng trên máy thật; cần tự thử trước khi tin.
