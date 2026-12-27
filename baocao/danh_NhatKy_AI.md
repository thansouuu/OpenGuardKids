# Nhật ký sử dụng AI trong quá trình xây dựng OpenGuardKids

- **Người thực hiện:** [Họ tên – MSSV], tài khoản git `toiladanhhaha-afk`
- **Vai trò:** Phụ trách giao diện web giai đoạn đầu và khung giao diện cửa sổ máy trẻ; kiểm thử sản phẩm (tester) trên máy thật và máy ảo
- **Công cụ:** [Điền công cụ dùng giai đoạn 1–3, ví dụ: ChatGPT / Gemini], Antigravity (Gemini)
- **Phạm vi:** chỉ phần dựng giao diện ban đầu và kiểm thử/cài đặt sản phẩm, không gồm viết báo cáo và ôn vấn đáp

## Cách đọc

| Ký hiệu | Nguồn | Độ tin cậy |
|---|---|---|
| **LS** | Lấy từ lịch sử phiên Antigravity còn lưu | Yêu cầu được biên tập lại cho đầy đủ, rõ ý từ câu gốc và log lỗi đã dán, không phải trích nguyên văn; kết quả là nội dung AI hướng dẫn |
| **TD** | Nội suy từ nội dung các commit của `toiladanhhaha-afk`, danh sách lỗi tester đã báo và cách đặt câu hỏi ở phiên còn lưu | Yêu cầu là **nội suy**, không phải prompt thật; commit, file và danh sách lỗi kiểm thử là có thật, nhưng không còn lưu hội thoại gốc |

Ở các mục TD, mỗi việc lớn được tách thành các bước dựa trên nội dung commit và kịch bản kiểm thử thực tế thuộc đúng phần việc của tôi. Số dòng thể hiện khối lượng công việc, không phải số prompt đã gõ thực tế.

## Tổng quan

| Giai đoạn | Nội dung chính | Nguồn |
|---|---|---|
| 1. 25/10 – 30/10 | Khung web phụ huynh giai đoạn đầu, mô phỏng máy trẻ trên web, bảng quy tắc, lưới lịch tuần, biểu đồ | TD |
| 2. 01/11 – 03/11 | Gỡ agent giả khỏi web, dựng cửa sổ máy trẻ (`Desktop_ui/`), chỉnh giao diện sát thực tế, script chạy thử | TD |
| 3. 07/11 – 10/11 | Kiểm thử ghép toàn hệ thống, phát hiện 7 lỗi nghiệp vụ, kiểm lại sau khi nhóm sửa và kiểm tính năng nâng cao | TD |
| 4. 01/12 | Cài đặt, cấu hình và gỡ lỗi môi trường chạy agent trên máy thật và máy ảo Windows | LS |

## Giai đoạn 1: Dựng giao diện giai đoạn đầu (25/10 – 30/10) – TD

### 1.1. Khung cổng phụ huynh và bộ mô phỏng đầu tiên

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 25/10 | Khởi tạo dự án web | Dựng khung ứng dụng React + Vite theo đặc tả trong `frontend/readme.md`, tách sẵn tệp gọi API và dữ liệu mẫu để làm giao diện trước khi máy chủ hoàn chỉnh | `package.json`, `vite.config.js`, `services/api.js`, `mockData.js` | `19a4131` |
| 25/10 | Cổng phụ huynh | Thiết kế các màn hình chính cho cha mẹ: đăng nhập, tổng quan thời gian dùng máy của con, danh sách chặn web/ứng dụng, duyệt yêu cầu xin giờ và xem nhật ký | `ParentPortal.jsx`, `App.css` | `19a4131` |
| 25/10 | Mô phỏng máy trẻ tạm thời | Tạo màn hình giả lập phía trẻ ngay trên web (đồng hồ đếm ngược, nút xin thêm giờ, báo chặn nhầm) và thanh chuyển đổi hai vai để thử luồng tương tác khi chưa nối agent thật | `ChildAgent.jsx`, `App.jsx` | `19a4131` |

### 1.2. Tách component quy tắc, lịch tuần và biểu đồ

| Ngày | Bước | Yêu cầu (nội suy) | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 30/10 | Bảng quy tắc ứng dụng | Tách phần quản lý quy tắc ứng dụng ra component riêng: thêm tên `.exe`, xếp nhóm học tập hay giải trí, đổi trạng thái chặn hoặc cho phép | `components/AppRulesTable.jsx` | `1f5c162` |
| 30/10 | Lưới lịch tuần | Viết component lưới thời gian biểu 7 ngày trong tuần để phụ huynh chọn khung giờ được dùng máy và đặt hạn mức ngày thường, cuối tuần | `components/WeeklyScheduleGrid.jsx` | `1f5c162` |
| 30/10 | Mở rộng dữ liệu mẫu | Bổ sung dữ liệu mẫu cho khớp với bảng quy tắc và lưới lịch tuần vừa tách để kiểm tra đủ các trạng thái hiển thị | `mockData.js` | `a4f83af` |
| 30/10 | Biểu đồ tuần | Thêm biểu đồ thống kê thời lượng học tập và giải trí các ngày trong tuần vào trang tổng quan của phụ huynh | `ParentPortal.jsx` | `f436722` |
| 30/10 | Khớp mã với nhóm | Sửa lỗi xung đột và chỉnh lại `ParentPortal.jsx` cho khớp với phần cập nhật thành viên khác vừa đưa lên | `ParentPortal.jsx` | `6ccaf52` |

## Giai đoạn 2: Chuyển giao diện trẻ xuống máy con (01/11 – 03/11) – TD

### 2.1. Bỏ agent giả trên web và dựng khung `Desktop_ui`

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 01/11 – 02/11 | Gỡ agent giả khỏi web | Theo thống nhất của nhóm, bỏ toàn bộ màn hình giả lập máy trẻ và nút chuyển vai trên web để web chỉ còn đúng chức năng dành cho phụ huynh | Xóa `ChildAgent.jsx`; sửa `App.jsx`, `ParentPortal.jsx` | `e13a7bb`, `aae03a1`, `e57398e` |
| 01/11 – 02/11 | Cửa sổ trẻ trên Windows | Viết ứng dụng cửa sổ trên máy tính cho trẻ bằng Python (`pywebview`) kèm biểu tượng khay hệ thống (`pystray`) để hiển thị giờ còn lại, nhập mã ghép đôi và gửi yêu cầu | `desktop_app.py`, `desktop_ui.py` | `9fd2587`, `704fb50` |
| 02/11 | Chia nhỏ thư mục `Desktop_ui` | Tách file giao diện máy trẻ đang dài thành các module theo trách nhiệm: quản lý cửa sổ, màn hình chính, khung thu gọn ở khay, trạng thái và bộ điều khiển | `tray_ui/Desktop_ui/` (`main_desktop_view.py`, `mini_tray_view.py`, `window_manager.py`, `agent_controller.py`, `agent_state.py`) | `b6c8318`, `1c012ee` |

### 2.2. Chỉnh sát sử dụng thực tế và chuẩn bị chạy thử

| Ngày | Bước | Yêu cầu | Kết quả trong mã | Commit |
|---|---|---|---|---|
| 03/11 | Danh sách ứng dụng mặc định | Tạo danh sách ứng dụng phổ biến trên Windows phân sẵn nhóm học tập, giải trí để phụ huynh chọn nhanh thay vì phải gõ tay từng tệp | `components/defaultAppRules.js`, `App.jsx`, `ParentPortal.jsx` | `45b4940`, `1e04506`, `45a49df` |
| 03/11 | Chỉnh giao diện máy trẻ | Bỏ các nút và số liệu mang tính trình diễn trong `Desktop_ui`, nối bộ điều khiển đọc trạng thái thật từ kênh cục bộ của agent | `Desktop_ui/agent_controller.py`, `main_desktop_view.py`, `window_manager.py` | `df65ada` |
| 03/11 | Script bật nhanh để test | Viết các file `.bat` mở nhanh máy chủ, web và agent trên máy cá nhân để chuẩn bị chuyển sang giai đoạn chạy kiểm thử lặp lại nhiều lần | `start_all.bat`, `start_backend.bat`, `start_frontend.bat`, `start_agent.bat` | `bb08ba0` |

## Giai đoạn 3: Kiểm thử sản phẩm với vai trò Tester (07/11 – 10/11) – TD

### 3.1. Chạy ghép toàn hệ thống và phát hiện 7 lỗi thực tế

| Ngày | Bước | Yêu cầu | Kết quả kiểm thử | Minh chứng |
|---|---|---|---|---|
| 07/11 | Lập tình huống kiểm | Dựa trên file mô tả đề tài, liệt kê các ca kiểm thử biên dễ sai khi ghép thật web – máy chủ – agent (hạn mức rất nhỏ, từ chối/duyệt yêu cầu, cộng giờ, giới nghiêm, thêm rồi xóa luật chặn) | Danh sách kịch bản kiểm tay theo luồng phụ huynh – trẻ | `frontend/readme.md` |
| 07/11 – 08/11 | Phân tích lỗi phát hiện được | Khi chạy thật gặp các hiện tượng bất thường (từ chối yêu cầu báo lỗi `Input should be greater than or equal to 1`, xóa luật chặn `.exe` mà vẫn bị chặn, tới giờ giới nghiêm máy không khóa): hỏi cách khoanh vùng lỗi thuộc web, máy chủ hay agent để báo đúng người phụ trách | Tổng hợp **7 lỗi kèm bước tái hiện** gửi TV1 và TV2 (không tự sửa mã của thành viên khác) | Mục 2D `frontend/readme.md`, commit sửa `2c0e992` |
| 08/11 | Kiểm trên bản clone sạch | Hướng dẫn cách xóa sạch cơ sở dữ liệu máy chủ, thư mục dữ liệu ghép đôi của agent và đọc nhanh trạng thái `policy_version`, `is_paired` qua cổng IPC trước mỗi lượt test mới | Quy trình làm sạch dữ liệu và hàm PowerShell gọi `/ipc/status` | `frontend/readme.md` |

### 3.2. Kiểm lại 7 lỗi đã sửa và kiểm các tính năng nâng cao

| Ngày | Bước | Yêu cầu | Kết quả kiểm thử | Minh chứng |
|---|---|---|---|---|
| 09/11 | Kiểm lại 7 lỗi (mục 2D) | Cách chạy agent với cờ `--enforce` và `--dns-port 53 --manage-dns` an toàn để kiểm khóa máy thật, gỡ quy tắc `.exe` trong 60 giây và xem trang giải thích chặn web qua HTTP/HTTPS | Chạy kiểm lại đủ 7 lỗi trên bản mới của nhánh `main`, đối chiếu với bộ test `test_tester_fixes.py` | Mục 2D `frontend/readme.md` |
| 09/11 – 10/11 | Kiểm tính năng nâng cao (mục 2C) | Giải thích cách thử nhanh hạn mức mất kết nối (`--offline-days 0.001`), cách kiểm tra luật tường lửa `OGK-DoH-*` đã được gỡ sạch sau khi tắt agent và cách đọc thư đặt lại mật khẩu dự phòng trong `backend/outbox/` khi không có mạng | Thực hiện kịch bản kiểm thử các mục NC-1 đến NC-10 và NC-11a, chụp màn hình và gửi bảng kết quả đạt/chưa đạt cho TV1 | Mục 2C `frontend/readme.md` |

## Giai đoạn 4: Cài đặt và gỡ lỗi triển khai trên máy thật & máy ảo (01/12) – LS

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

## Kiểm chứng và những chỗ AI chưa đúng

- **Lệnh mẫu dùng biến giả gây lỗi khi dán thẳng:** ở lần hướng dẫn đầu cho máy ảo (01/12), AI dùng `$env:USERPROFILE\Desktop` (trong khi cửa sổ Admin chạy dưới `admin` còn mã đặt ở Desktop của `test`) và giữ ký hiệu `<IP_MAY_THAT>`, khiến tôi dán thẳng vào PowerShell bị báo lỗi ngay.
- **Chẩn đoán vòng ở lỗi thiếu DLL:** khi `win32api` báo lỗi nạp DLL (01/12), AI đoán máy ảo thiếu Visual C++ Redistributable trước; phải tới lúc chạy `desktop_ui` in ra tên tệp `.cp314-win_amd64.pyd` mới lộ nguyên nhân thật là do chép nhầm `.venv` của máy thật sang máy ảo.
- **Chạy mượt trên dữ liệu mẫu nhưng vỡ khi ghép thật:** giao diện đầu tiên dùng `mockData.js` chạy trơn tru, nhưng khi làm tester ghép ba phần chạy thật (07/11 – 08/11) thì lộ ra 7 lỗi lệch giao kèo dữ liệu và trạng thái (như thanh trượt khóa cứng tối thiểu 15 phút không đặt được hạn mức 3 phút để test, hay từ chối yêu cầu gửi `extra_minutes: 0` bị máy chủ bác bỏ).
- **Quên tác dụng phụ của chính sản phẩm đang test:** khi `pip` không kết nối được `pypi.org` trên máy ảo (01/12), thoạt đầu dễ tưởng máy ảo mất mạng, nhưng thực chất là card mạng vẫn giữ DNS `127.0.0.1` từ lần thử agent trước đó.

## Tự đánh giá

- **AI giúp nhiều nhất:** dựng nhanh khung giao diện React ban đầu và khung cửa sổ `Desktop_ui`, tra cứu lệnh quản trị PowerShell trên Windows và đọc lỗi traceback dài khi cài môi trường trên máy ảo.
- **Phần tôi quyết định:** thiết kế các kịch bản kiểm thử tay đóng vai phụ huynh và trẻ để bắt ra 7 lỗi thực tế báo đúng người phụ trách (không tự ý sửa đè mã của đồng đội), tự dựng máy ảo tách biệt để thử các tính năng khóa máy và đổi DNS thật.
- **Điểm yếu trong cách dùng:** có lúc chép dán nguyên khối lệnh AI đưa mà chưa thay giá trị biến; chép nguyên cả thư mục dự án kèm `.venv` từ máy thật sang máy ảo làm mất nhiều lượt gỡ lỗi thư viện.
- **Bài học:** môi trường `.venv` bắt buộc phải tạo mới trên từng máy chạy thử, và khi kiểm thử phần mềm có can thiệp DNS hay tường lửa hệ thống thì sau mỗi lượt tắt phải kiểm tra trả mạng máy ảo về mặc định.
