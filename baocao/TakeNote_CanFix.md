# Ghi chú nội bộ: việc cần kiểm và cần sửa (KHÔNG nộp tệp này)

Tệp này giữ những điểm đã lược khỏi `BaoCao_OpenGuardKids_v2.tex`. Các **hạn chế chính** vẫn nằm trong mục 7.1 của báo cáo.
Làm xong mục nào thì đánh dấu `[x]` và cập nhật báo cáo nếu cần.

## Cách đọc tệp này (không phải mục nào cũng là lỗi)

| Mục | Loại | Cần làm gì |
|---|---|---|
| A, E | Số liệu chưa khớp hoặc cần đối chiếu | Đo / kiểm lại, chưa biết có lỗi hay không |
| B | Đã làm, mới kiểm bằng test hoặc đọc mã | Chạy thử trên thiết bị thật |
| C | Việc kiểm thử còn thiếu; 1 test từng lỗi một lần **chưa rõ nguyên nhân** | Chạy thêm |
| D | Điểm yếu **do thiết kế**, không phải lỗi | Cải tiến nếu còn thời gian |
| F | Việc nhóm tự quyết hoặc điền | Quyết định / điền |
| G0 | Lỗi **đã xác nhận và đã sửa** | Kiểm lại trên máy ảo |
| G1 | **Nghi vấn** hoặc cải tiến tùy chọn | Kiểm trước, đúng là lỗi mới sửa |
| H | Hướng dẫn chụp ảnh | Làm theo |

Đến hết ngày 29/11, **không còn lỗi nào đã tái hiện được mà chưa sửa**. Điều này không có nghĩa dự án hết lỗi: chưa chạy trên máy ảo với bản mới.

**Cập nhật 30/11:** đã xử lý C, D1, D2, G1 #3, #4, #6 (commit `17ed63a`, `eed8083`, `612faf9`, `d44f101`, `cca8941`) và kiểm thêm G0 bằng thành phần thật trên máy phát triển. Toàn bộ test chạy lại trên `cca8941`: agent đều đạt, e2e 49/49, backend 50/50. Việc còn lại của C/D/G0/G1 chủ yếu phải làm **trên máy ảo**.

## A. Ưu tiên cao: tiêu chí BẮT BUỘC của đề chưa có số đo khớp

Hai dòng này đã **bỏ khỏi Bảng 5.2**. Bảng đối chiếu ghi là "Có". Thầy vẫn có thể yêu cầu làm ngay trong demo (D1, D2).

- [ ] **F1, đặt quota 3 phút, khóa đúng hạn.** Số đã ghi: **1 phút 1,63 giây** (bật `--enforce`, dùng trình duyệt liên tục). Có thể số này được đo từ lúc hết quota (60 giây ân hạn + 1,63 giây). Nếu đúng, ghi lại phương pháp; nếu không, đo lại. Sau đó thêm lại dòng vào Bảng 5.2 và đổi trạng thái trong bảng đối chiếu thành "Đã đo".
  - **Đo lại 30/11** bằng `tools/acceptance/f1_quota_timing.py` (agent thật, thời gian thật, hàm khóa giả nên không khóa máy thật). Kết quả `tools/acceptance/results/f1_quota_20261130_160215.md`. Tính từ lúc bắt đầu dùng: cảnh báo còn 1 phút ở 121,01 s; **hết hạn mức ở 181,53 s**; **lệnh khóa ở 242,05 s** (kỳ vọng 180 + 60 = 240 s, sai số do chu kỳ tick 2 s) → **ĐẠT**. Khoảng hết hạn mức → khóa là **60,52 s**, khớp với số cũ 1 phút 1,63 giây ⇒ **giả thuyết đúng**: số cũ được bấm giờ từ lúc HẾT hạn mức. Ghi phương pháp này vào báo cáo (khóa sau 3 phút + 60 giây ân hạn). Với hạn mức 3 phút, cảnh báo 10 và 5 phút hiện ngay khi bắt đầu (bình thường).
  - [ ] Còn lại: khóa máy THẬT (`LockWorkStation`) với `--enforce` trên máy ảo, rồi thêm lại dòng vào Bảng 5.2.
- [ ] **F2, SafeSearch kiểm bằng `nslookup` và trình duyệt.** Số đã ghi: **127.0.0.1, có ảnh**. `www.google.com` phải trả `216.239.38.120`. Có thể đã chép dòng `Server/Address` ở đầu kết quả; cần xem dòng `Address` nằm dưới `Name:`. Hiện báo cáo chỉ dẫn kết quả script ngày 03/11.
  - **Đo lại 30/11** qua DNS proxy THẬT của agent (UDP, `dns_acceptance.py --mode proxy`): `www.google.com` → **216.239.38.120**, `mail.google.com` → IP thật (không bị ép); chặn 50/50, 0/20 chặn nhầm, DoH 5/5 → **ĐẠT**. Kết quả `tools/acceptance/results/dns_proxy_20261130_160234.md` (mới hơn số liệu 03/11). Điều này cho thấy số cũ "127.0.0.1" gần như chắc chắn là dòng `Server/Address` (địa chỉ của chính agent), không phải kết quả.
  - [ ] Còn lại: `nslookup www.google.com` và tìm ảnh trên trình duyệt khi DNS máy trỏ về agent (cần cổng 53 + Admin → máy ảo); chụp màn hình làm bằng chứng.

## B. Phần ghi "Có" trong báo cáo nhưng chưa thử thực tế

- [ ] Dịch vụ cài thật tự mở giao diện trẻ trên máy ảo; tắt giao diện thì tự mở lại; chạy hơn 3 phút không tự khởi động lại. (Lược ở mục 3.1: "đã qua test tự động, chưa kiểm trên máy ảo với dịch vụ cài thật".)
- [ ] Cảnh báo khi tài khoản trẻ thuộc Administrators: mới kiểm bằng test giả lập.
- [ ] Dashboard trên **điện thoại**: mới có bố cục co giãn, chưa thử trên điện thoại. Chụp màn hình làm bằng chứng.
- [ ] Màn hình thống kê và hộp lời nhắn khẩn trên **cửa sổ ứng dụng thật** (mới xem trên Edge với dữ liệu thử).
- [ ] Trang "Lời nhắn khẩn" của phụ huynh: mới qua `eslint` và `vite build`, chưa xem trên trình duyệt.
- [ ] Việc đưa cửa sổ lời nhắn lên trên khi đang dùng chương trình khác.
- [ ] Chống chỉnh đồng hồ: chụp bằng chứng **sự kiện được ghi** trên máy ảo (mới đo phần quota).
- [ ] Mã QR của TOTP: kiểm tay bằng ứng dụng xác thực. (Lược ở Bảng 6.1.)
- [ ] Tính năng dùng Windows Firewall (NC-10) và email: kiểm tay trên máy ảo trước khi trình diễn. (Lược ở cuối mục 6.4.)
- [ ] Đổi múi giờ trong khi agent chạy: chưa kiểm thử. (Lược ở mục 7.1.)

## C. Kiểm thử tự động

- [x] `test_agent_full`: ghi chú "cần Administrator" đã cũ. Chạy bằng tài khoản thường **đạt 5/5** (test không mở cổng 53, không khóa máy).
- [x] Test IPC của `test_advanced_features` lỗi ngẫu nhiên (khoảng 3/45 lần chạy cả bộ): **đã tìm ra nguyên nhân và sửa** (`17ed63a`). IPC server trả 401/403/404/413 cho POST mà chưa đọc body rồi đóng socket; Windows gửi RST nên khoảng 3% client nhận `WinError 10053` thay vì mã HTTP. Nay đọc bỏ body trước khi trả lỗi; phép thử 2000 lần POST sai token: 2000/2000 nhận 401. Có test hồi quy.
- Test giới nghiêm trong `test_tester_fixes` từng phụ thuộc giờ chạy (lỗi từ 22:00 đến 06:00). **Đã sửa** ngày 29/11.
- [x] Thay đổi chưa commit ngày 29/11 đã vào commit `a0a551a`. Chạy lại toàn bộ trên commit mới nhất **`cca8941`**: agent (`test_agent_fixes` 44, `test_tester_fixes` 10, `test_child_view` 13, `test_requirement_gaps` 26, `test_advanced_features` 21, `test_monitor`, `test_dns`, `test_agent_full`) đều đạt, `e2e_with_backend` 49/49, backend 50/50.
- [x] Chạy lặp mỗi bộ test agent 25 lần, backend 10 lần (trên `48989a3`): không thấy lỗi ngẫu nhiên nào khác.
- [x] `eslint` chạy trên **toàn bộ** frontend: 0 lỗi, 0 cảnh báo.
- [x] DNS proxy thật qua UDP (agent chạy với dữ liệu tạm): chặn 50/50, 0/20 chặn nhầm, DoH 5/5, SafeSearch đúng, 1000 truy vấn không mất gói. **Ghi nhận:** proxy **không có cache**; tên miền được phép đi 1.1.1.1 mỗi lần (trung vị khoảng 57 ms, p95 khoảng 213 ms; tên miền bị chặn khoảng 2,7 ms). Khi dùng thật Windows có cache DNS riêng nên ảnh hưởng nhỏ; nên biết khi được hỏi về độ trễ.

## D. Điểm yếu nhỏ, có thể sửa sau

| Nơi đã lược | Điểm yếu | Hướng sửa gợi ý |
|---|---|---|
| Mục 3.2 | Trang bị chặn dùng HTTPS thì trình duyệt cảnh báo chứng chỉ; trang bật HSTS không bỏ qua được (mục 7.1 chỉ nhắc ý chung) | Giữ giải thích qua thông báo và giao diện trẻ; không cài CA giả |
| Mục 3.3 | Luật chỉ có tên, không có mã băm, thì đổi tên tệp vẫn vượt được. Mã băm do phụ huynh nhập tay, không bắt buộc | **D1 – ĐÃ SỬA 30/11 (`eed8083`):** luật chỉ có tên khớp tiến trình thì agent tự ghi nhớ mã băm (lưu CSDL, còn sau khởi động lại), bản đổi tên vẫn bị chặn. Chỉ có hiệu lực khi tên gốc còn bị chặn; luật mã băm của phụ huynh thắng; không ghi nhớ tệp trong `%SystemRoot%`. **Giới hạn:** ứng dụng phải chạy một lần theo tên thật trước |
| Mục 3.4 | Sự kiện chưa kịp ghi sẽ mất nếu tiến trình bị tắt đột ngột | **Đã giảm thiểu sẵn:** `AsyncEventWriter` ghi mỗi 0,25 giây và ghi nốt khi dừng; chỉ mất tối đa khoảng 0,25 giây khi bị kill cứng |
| Bảng 4.1 (cột "Phần còn hở") | Trẻ có quyền Administrator tắt được agent; bản cập nhật ứng dụng làm đổi mã băm; chưa chặn được máy chủ DoH, VPN chưa biết; người đọc được khóa HMAC có thể giả chính sách; chạy HTTP hoặc chưa đặt mã ghim thì dễ bị nghe lén; cần rà soát quyền khi thêm API | Bắt buộc ghim chứng chỉ khi triển khai. **Hiện trạng:** `install_service.ps1` đã từ chối HTTP tới máy chủ ở máy khác (trừ `-AllowInsecureHttp`), nhưng ghim chứng chỉ chưa bắt buộc |
| Mục 4.2 | Tài khoản khác trên cùng máy giải mã được khóa DPAPI phạm vi máy nếu đọc được tệp khóa | Giữ ACL chặt. **Hiện trạng:** chế độ dịch vụ dùng `--strict-acl`, nhóm Users không còn quyền gì trên thư mục dữ liệu (trừ `public`); chạy tay khi phát triển thì chưa |
| Mục 4.4 | Lệnh **khẩn** (khóa, cộng giờ) đang chờ nằm trong RAM, mất khi máy chủ khởi động lại (lệnh xóa dữ liệu đã sửa, xem G0) | Lưu hàng chờ lệnh vào CSDL. **D3 – ĐÃ SỬA 01/12:** bảng `pending_commands`; vẫn giới hạn 50 lệnh/máy, bỏ lệnh quá 7 ngày, mỗi lệnh chỉ giao một lần, thu hồi máy thì xóa hàng chờ. Test `test_d3_urgent_commands_survive_server_restart`; backend 51/51, E2E 49/49. Đã sửa báo cáo (mục 4.4, 7.1, hướng phát triển) và `BAOCAO_SERVER.md` |
| Mục 4.4 | Gửi email qua SMTP (ví dụ Gmail) có thể bị coi là gửi dữ liệu cho bên thứ ba | Hỏi giảng viên; mặc định đang tắt (không đặt `OGK_SMTP_HOST` thì thư chỉ ghi vào `backend/outbox/`) |
| Mục 6.1 | Ngân sách nhóm phụ thuộc việc gán nhóm đúng | |
| Mục 6.1, NC-7 | Việc hoàn thành nhiệm vụ do phụ huynh tự xác nhận | |
| Mục 6.1, NC-6 | Giờ tập trung chặn web theo danh sách đã phân loại | |
| Mục 6.1, NC-1 | Máy phải nhận chính sách trước khi mất mạng | |
| Mục 6.2, NC-10 | Không phủ được máy chủ DoH chưa biết; chưa bật trong lệnh khởi chạy mặc định của dịch vụ | **D2 – ĐÃ SỬA 30/11 (`612faf9`):** `install_service.ps1 -BlockDoh` (đặt `OGK_BLOCK_DOH=1`, dịch vụ chạy agent kèm `--block-doh`). Dịch vụ tắt agent bằng `TerminateProcess` nên agent không kịp gỡ luật; nay **dịch vụ tự gỡ** luật `OGK-DoH-*` mỗi khi agent dừng. Gỡ cài đặt xóa biến. Máy chủ DoH chưa biết vẫn không phủ được |
| Mục 6.2, NC-9 | Chỉ nhận ra dấu hiệu đã biết; có thể không thấy VPN trong tiện ích trình duyệt | |
| Mục 6.3, lời nhắn | Cần giao diện trẻ đang chạy; trò chơi toàn màn hình độc quyền có thể che cửa sổ | |
| Mục 7.1 | Trẻ có thể tự xác nhận lời nhắn qua IPC vì đọc được token | Tách kênh IPC hoặc ghi thêm dấu vết. **Chưa sửa** (D4; giao diện trẻ chính là trẻ nên không chặn hẳn được, lợi ích thấp) |
| Mục 7.1 | Vai trò `admin` chưa có giao diện web | **D5 – ĐÃ SỬA 01/12:** trang web "Quản trị hệ thống" (`/admin`, chỉ hiện với vai trò admin): 4 số liệu tổng hợp và danh sách tài khoản bị khóa tạm kèm nút "Mở khóa"; không có dữ liệu của trẻ. Đã thử trên trình duyệt với CSDL tạm (máy tính + khổ điện thoại). Cấp quyền admin vẫn bằng `backend/scripts/set_role.py` |

## E. Số liệu cần đối chiếu (báo cáo đang ghi "Đạt")

- [ ] **RAM agent 12,9 MB:** khá thấp với tiến trình Python. Xác nhận đã đo đúng `pythonw.exe` chạy agent. Đề bài không thấy nêu ngưỡng RAM; báo cáo ghi "ngưỡng 40 MB".
- [ ] **DNS 1000 truy vấn (1,24 / 41,29 ms):** chưa thấy script trong dự án. Lưu script và kết quả vào `tools/acceptance/results/`.
- [ ] Xác định các số đo thủ công được đo trên **phiên bản mã nào**. Nếu trước thay đổi ngày 29/11, đo lại mục bị ảnh hưởng.
- [ ] `shool.vnedu.vn` trong phụ lục có thể là gõ nhầm của `school`; đối chiếu với log.
- [ ] Phần mô tả trong `main-test.tex` nhắc tên miền mô phỏng, `111.vn` và Classroom nhưng hai bảng không có.

## F. Nội dung nhóm phải tự quyết hoặc điền

- [ ] Ba ô **[Nhóm điền]** tỷ lệ đóng góp (mục 7.3) và đối chiếu phần việc từng người.
- [ ] Lý do chọn mốc **7 ngày** (mục 2.1.5) do Claude viết: nhóm xác nhận hoặc sửa.
- [ ] Ảnh `dashboard.png`, `child.png`, `block.png` trong `baocao/images/` (xem mục H); biên dịch lại và kiểm số trang.
- [ ] Báo cáo hiện 27 trang (có 4 phụ lục số liệu), vượt giới hạn 25: hỏi xem giới hạn có tính phụ lục không.
- [ ] Pháp lý: kiểm quy định hiện hành về dữ liệu trẻ em (báo cáo viện dẫn Nghị định 13/2023 theo đề bài; theo hiểu biết của Claude có thể đã được thay thế, chưa tra cứu) và yêu cầu về sự đồng ý của trẻ.
- [ ] Đọc lại bảng phân loại ở Phụ lục C trước khi nộp (chỉ nộp 1 tệp; tệp CSV giữ trên GitHub).
- [ ] `password_resets.requested_ip` được lưu nhưng không chỗ nào đọc lại. Đề yêu cầu bỏ trường không giải thích được mục đích: giữ (để tra soát lạm dụng) hay bỏ?

## G0. Đã sửa ngày 29/11 (kiểm bằng test tự động, CHƯA thử trên máy ảo)

- [x] Phụ huynh gán nhóm cho ứng dụng không có mã băm thì agent bỏ qua nhóm: **đã sửa** (`classifier.py`). Giới hạn theo giờ giải trí luôn tính vào nhóm bị trừ giờ.
- [x] Chỉnh giờ **tới** rồi khởi động lại: **đã sửa khi có mạng** (agent dùng `server_time` ở nhịp tim, cộng trả bộ đếm của đúng ngày). Mất mạng thì vẫn còn (đã ghi ở mục 7.1).
- [x] Đồng hồ lệch kéo dài làm agent ghi sự kiện và báo trẻ **mỗi 2 giây** (đã tái hiện: 30 lần sau 30 chu kỳ): **đã sửa**, còn 1 lần.
- [x] Web phụ huynh chỉ nghe `127.0.0.1`: **thêm tùy chọn** `OGK_WEB_HOST` (mặc định không đổi; cách dùng ở `start_project.md`). Chưa thử bằng điện thoại.

- [x] **F3:** máy con tắt lúc phụ huynh "Xóa toàn bộ dữ liệu", máy chủ khởi động lại thì lệnh xóa mất và **dữ liệu cũ hiện lại trên máy chủ** (đã tái hiện): **đã sửa** (mốc xóa lấy từ CSDL, gửi ở nhịp tim).
- [x] **F5:** agent tự dừng vì không hiện được biểu tượng nhưng dịch vụ chạy lại mãi (đã tái hiện: 10/10 lần): **đã sửa** (thử 3 lần, dừng, trả DNS, thử lại sau 30 phút hoặc khi đăng nhập). Agent thật chạy chế độ thử thoát đúng mã 42; **phần dịch vụ mới kiểm bằng API giả**.

Đã kiểm thêm bằng **thành phần thật trên máy phát triển** ngày 30/11 (không cần máy ảo):
- [x] F5: chạy thật `service.py --run` không mở giao diện trẻ (dữ liệu tạm, watchdog 10 giây): agent tự dừng sau 11 giây, **mã thoát 42**, đã trả cổng DNS. Phần dịch vụ (3 lần / 30 phút / đăng nhập) vẫn phải kiểm trên máy ảo.
- [x] F3: backend thật + agent thật. Máy con có dữ liệu đã gửi và dữ liệu ngoại tuyến chưa gửi; phụ huynh xóa; **tắt hẳn rồi bật lại tiến trình backend**; máy con có mạng lại: nhịp tim mang mốc xóa từ CSDL, bộ đệm máy con không còn bản ghi cũ (kể cả bản đã gửi), báo cáo không hiện lại dữ liệu cũ, dữ liệu mới vẫn lên (9/9). Đối chứng: tắt cơ chế xóa ở agent thì phép thử báo lỗi (bộ đệm còn 4 sự kiện cũ), nhưng báo cáo vẫn sạch vì **máy chủ cũng tự loại sự kiện cũ hơn mốc xóa** – F3 có hai lớp bảo vệ, nên nói khi vấn đáp.
- [x] Chỉnh giờ: e2e có bước "đồng hồ tin cậy bị đẩy tới 26 giờ được nhịp tim kéo về giờ máy chủ" và "giờ đúng thì không báo nhầm" (đều đạt). Chỉnh đồng hồ Windows thật rồi khởi động lại vẫn cần máy ảo.
- [x] Dashboard khổ điện thoại (375 px, trình duyệt giả lập): đăng nhập được; 7 trang Tổng quan, Yêu cầu, Lời nhắn, Báo cáo, Luật dùng máy, Nhật ký, Thiết bị **không tràn ngang**, console không lỗi. Lưới lịch tuần 7x48 cuộn ngang trong khung riêng (trang không vỡ, nhưng tô bằng ngón tay hơi khó).
- [x] `OGK_WEB_HOST=0.0.0.0`: web nghe `0.0.0.0:5173`, mở được qua IP Wi-Fi của máy. **Lưu ý:** mở trên MỌI card mạng (kể cả Tailscale/ZeroTier nếu có); dùng `npm run dev:https` và tắt ngay khi xong. Chưa thử bằng điện thoại thật (tường lửa).

Việc kiểm trên máy ảo sau khi sửa:
- [ ] F5: làm giao diện trẻ không tạo được biểu tượng (ví dụ tạm gỡ `pystray` trong bản sao thử). Sau 3 lần (khoảng 9–10 phút) agent dừng hẳn, mạng vẫn dùng được (DNS đã trả lại), phụ huynh có thông báo; log `agent-service.log` ghi dòng "F5: ...".
- [ ] F5: để máy ở **màn hình đăng nhập** hơn 15 phút rồi đăng nhập: bộ lọc phải chạy ngay.
- [ ] F5: dùng bình thường hơn 30 phút: agent không khởi động lại.
- [ ] F3: tắt mạng máy trẻ, dùng vài phút, bấm "Xóa toàn bộ dữ liệu", khởi động lại máy chủ, bật mạng: báo cáo không hiện lại dữ liệu cũ, bộ đệm máy trẻ cũng sạch.
- [ ] Xếp một ứng dụng vào nhóm "Trò chơi" (không nhập mã băm), đặt ngân sách nhóm 2 phút: hết 2 phút chỉ ứng dụng đó bị đóng.
- [ ] Chỉnh giờ tới 1 ngày, khởi động lại máy ảo, **có mạng tới máy chủ**: trong khoảng 1 phút số phút đã dùng quay về như cũ, phụ huynh có thông báo chỉnh đồng hồ.
- [ ] Khởi động máy ảo bình thường: **không** có cảnh báo chỉnh đồng hồ. Đồng hồ máy chủ phải đúng giờ, vì agent tin giờ máy chủ.
- [ ] Mở dashboard bằng điện thoại, thử đăng nhập và các trang chính.

## G1. CẦN KIỂM TRA xem có đúng là lỗi không, rồi mới quyết định sửa

| # | Cần kiểm | Cách kiểm trên máy ảo | Nếu đúng là lỗi thì hướng sửa |
|---|---|---|---|
| 2 | Tài khoản trẻ có **treo (suspend)** được giao diện không, để làm agent dừng tới 30 phút | Dùng tài khoản thường thử treo tiến trình giao diện nhiều lần; xem agent có bị để dừng không | Rút thời gian chờ, hoặc dịch vụ tự kill và mở lại giao diện bị treo. **Đọc mã 30/11:** treo 1 lần chỉ làm agent thoát (mã 42) sau 3 phút; dịch vụ **tắt giao diện bị treo và mở bản mới** (`on_tray_failure`). Muốn agent dừng 30 phút phải treo 3 bản liên tiếp (khoảng 9–10 phút), trong lúc đó bộ lọc vẫn chạy và phụ huynh nhận thông báo "agent dừng" (NC-5). Ảnh hưởng thấp; chưa sửa, chỉ cần xác nhận trên máy ảo tài khoản thường treo được |
| 3 | `--block-doh` khi chạy dạng dịch vụ (chưa bật mặc định) | Bật thử trên máy ảo có snapshot; thử Chrome/Edge/Firefox bật DoH, rồi lướt web bình thường; dừng agent và xem luật `OGK-DoH-*` đã gỡ chưa | **ĐÃ SỬA (D2, `612faf9`)**: có `-BlockDoh`, dịch vụ tự gỡ luật khi agent dừng. Còn kiểm trên máy ảo |
| 4 | Ứng dụng tự dùng DNS ngoài qua cổng 53 có vượt được bộ lọc không | `nslookup facebook.com 8.8.8.8` bằng tài khoản trẻ | **XÁC NHẬN LÀ LỖ HỔNG (theo mã) VÀ ĐÃ SỬA 30/11 (`cca8941`)**: khi bật `-BlockDoh` và DNS của máy đã trỏ về agent, thêm luật `OGK-DoH-DNS53-UDP/TCP` chặn ra cổng 53 tới mọi địa chỉ trừ DNS thượng nguồn (`1.1.1.1`) và vòng lặp, viết thành dải bù. Bịt luôn DNS IPv6 của router (agent chỉ đổi DNS IPv4). Chạy tay không đổi DNS thì không tạo luật này (kẻo mất DNS). Định dạng dải đã được Windows Firewall chấp nhận (kiểm bằng đối tượng luật COM, không tạo luật thật). Còn kiểm trên máy ảo |
| 5 | Tài khoản thường có tự thêm được **VPN có sẵn của Windows**, tiện ích VPN, proxy trong trình duyệt không; NC-9 có phát hiện không | Thử trên máy ảo, xem thông báo bên phụ huynh | Bổ sung dấu hiệu phát hiện. **Kiểm 30/11 trên máy phát triển:** NC-9 bắt đúng ZeroTier và Tailscale (card mạng + tiến trình `tailscaled.exe`). Chưa biết: VPN có sẵn của Windows khi kết nối, proxy riêng của Firefox; VPN dạng tiện ích trình duyệt gần như chắc chắn không thấy (đã là giới hạn đã nêu) |
| 6 | Tài khoản thường đổi được **múi giờ** không, và đổi múi giờ ảnh hưởng lịch, hạn mức ra sao (Windows thường cho phép đổi múi giờ) | Đổi múi giờ khi agent đang chạy, xem lịch tuần và số phút đã dùng | **XÁC NHẬN LÀ LỖI (mô phỏng) VÀ ĐÃ SỬA 30/11 (`d44f101`)**. Trước khi sửa: 23:30 giới nghiêm ở UTC+7, đổi sang UTC−10 thì agent thấy 06:30 (hết giới nghiêm); đổi sang UTC+14 thì thành "ngày mai" và **hạn mức được reset**; kiểm chỉnh đồng hồ không phát hiện. Nay agent **ghim độ lệch UTC lúc ghép đôi** (bản cài cũ: lần chạy đầu) và tính mọi giờ địa phương theo đó; múi giờ Windows khác thì báo trẻ và phụ huynh (`timezone_change_detected`), mỗi múi giờ lạ một lần. Ghép đôi lại để ghim múi giờ mới. **Giới hạn:** không theo giờ mùa hè (Việt Nam không dùng). Còn kiểm trên máy ảo |
| 7 | Hộp thoại chặn do tiến trình SYSTEM mở | Không phải lỗi chức năng. Chỉ làm khi các mục khác đã ổn | Chuyển sang giao diện trẻ; giữ hộp thoại cũ làm dự phòng; ưu tiên đưa cửa sổ lên. **Chưa làm** |

Việc kiểm trên máy ảo cho các bản sửa ngày 30/11:
- [ ] D1: chặn một ứng dụng chỉ theo tên, chạy nó một lần theo tên thật, rồi chép và đổi tên tệp: bản đổi tên vẫn bị chặn; khởi động lại máy vẫn bị chặn; phụ huynh gỡ luật thì chạy được.
- [ ] D2 / #3: cài với `-BlockDoh`; Chrome/Edge/Firefox bật DoH vẫn bị lọc; lướt web bình thường; dừng dịch vụ thì `Get-NetFirewallRule -DisplayName "OGK-DoH-*"` không còn luật nào.
- [ ] #4: cài với `-BlockDoh`, bằng tài khoản trẻ chạy `nslookup facebook.com 8.8.8.8`: phải **hết thời gian chờ**; `nslookup facebook.com` (DNS mặc định) vẫn trả lời; lướt web bình thường.
- [ ] #6: bằng tài khoản trẻ đổi múi giờ Windows (ví dụ sang UTC+14) rồi đăng xuất, đăng nhập lại: giới nghiêm, lịch tuần, số phút đã dùng không đổi; trẻ thấy thông báo "đổi múi giờ"; phụ huynh có thông báo. Xác nhận thêm: agent đang chạy có nhận múi giờ mới ngay hay chỉ sau khi khởi động lại.

**Chủ động không sửa:** tách quyền SYSTEM (sửa lớn, dễ hỏng chức năng cốt lõi); chống người có quyền quản trị (đề cấm chống gỡ kiểu mã độc, hãy dùng tài khoản thường); chặn IP trực tiếp và VPN ở tầng gói tin; lưu phiên đăng nhập vào CSDL (hàng chờ lệnh đã lưu CSDL từ 01/12, D3).

**Điểm yếu nhỏ mới:** nhóm gán theo tên (không có mã băm) có thể bị vượt bằng cách đổi tên một tệp thành tên được xếp "Học tập". Nhập mã băm để tránh. (D1 chỉ áp dụng cho ứng dụng bị **chặn**: game bị chặn đã chạy một lần thì đổi tên vẫn bị chặn; còn ngân sách theo nhóm thì vẫn tính theo tên.)

## G. Chuẩn bị vấn đáp

- Trình duyệt bị trừ giờ giải trí, kể cả khi học trực tuyến: giải thích vì sao và hướng cải thiện.
- Chống chạy ẩn: vì sao dịch vụ thử 3 lần rồi mới để agent dừng, và vì sao chỉ dừng 30 phút (đánh đổi giữa yêu cầu "tự dừng" và việc không để trẻ tắt bộ lọc). Các con số 3 lần / 30 phút do Claude chọn, nhóm xác nhận.
- Mỗi người đọc kỹ mục 2.1.5 (SAFE_EDUCATIONAL), 3.1 (Session 0) và 7.1.

---

## H. Hướng dẫn chụp ảnh cho báo cáo (việc của thành viên phụ trách ảnh)

Cần **3 ảnh**, đặt trong `baocao/images/`, đúng tên, viết thường. Đặt xong rồi biên dịch lại thì ảnh tự chèn vào mục 3.5.

| Tên tệp | Chụp gì |
|---|---|
| `dashboard.png` | Web của phụ huynh |
| `child.png` | Cửa sổ OGK trên máy trẻ |
| `block.png` | Trang hiện ra khi vào web bị chặn |

Mọi lệnh dưới đây chạy trong PowerShell, tại **thư mục gốc của dự án**.

### H1. Chuẩn bị
1. `git pull` để lấy mã mới nhất.
2. Máy mới hoặc thiếu thư viện: làm mục "0. Cài đặt lần đầu" trong `start_project.md`.
3. Mở 4 cửa sổ theo thứ tự **A → B → C → D** trong `start_project.md` (đổi đường dẫn thư mục cho đúng máy bạn): A máy chủ, B agent, C web, D cửa sổ của trẻ. Nếu đang chạy sẵn thì tắt hết rồi chạy lại. Phải mở D **trong 3 phút** sau B, nếu không agent tự dừng. Cửa sổ của trẻ cần có Internet để hiện đúng giao diện.
4. Mở `http://localhost:5173`, đăng ký **tài khoản thử** (email và tên giả), tạo mã ghép đôi, nhập vào cửa sổ của trẻ.

### H2. Tạo dữ liệu
1. Dùng vài ứng dụng 5–10 phút, chuyển qua lại (Notepad, trình duyệt...).
2. Trên web phụ huynh, thêm `casino-sim-01.example.com` vào danh sách chặn, chờ máy trẻ đồng bộ (tối đa khoảng 1 phút).
3. Chạy:

```powershell
& ".\agent\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python tools\acceptance\dnsq.py 10053 casino-sim-01.example.com wikipedia.org moet.gov.vn
```

Tên miền bị chặn phải trả `127.0.0.1`. Ở chế độ thử, agent không khóa máy và không đổi DNS. Chỉ dùng tên miền mô phỏng; **không** truy cập trang người lớn để thử.

### H3. Chụp từng ảnh
**`dashboard.png`:** mở trang **Báo cáo & Biểu đồ** (hoặc **Tổng quan** nếu nhiều số liệu hơn). Lấy menu và nội dung, không lấy thanh địa chỉ hay thanh tác vụ.

**`child.png`:** trong cửa sổ của trẻ, mở tab **Nhật ký & Báo cáo chung**, bấm "Đã hiểu" để ẩn khung chào, rồi chụp phần thống kê.

**`block.png`:** ở chế độ thử, trình duyệt chưa dùng DNS của agent. Mở cửa sổ Edge riêng, chỉ trỏ tên miền thử về máy mình (không đổi cài đặt Windows):

```powershell
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --user-data-dir="$env:TEMP\ogk-edge" --host-resolver-rules="MAP casino-sim-01.example.com 127.0.0.1" http://casino-sim-01.example.com
```

- Trang phải hiện **tên miền, lý do chặn, người đặt quy tắc**.
- Nếu Edge chuyển sang `https` và cảnh báo chứng chỉ: **Nâng cao → Tiếp tục**.
- Trang không mở: xem cửa sổ agent có báo cổng 80 đang bận không.
- Lệnh Edge này chưa được chạy thử; lỗi thì chụp thông báo lỗi gửi trưởng nhóm.
- Nếu dùng máy ảo đã cài dịch vụ, chỉ cần mở tên miền bị chặn như bình thường.

### H4. Lưu và kiểm tra
1. **Win + Shift + S** → chọn vùng chữ nhật → mở thông báo → lưu **PNG**.
2. Bật hiện đuôi tệp trong File Explorer, tránh thành `dashboard.png.png`.
3. Ảnh trong PDF cao tối đa **5,5 cm**: chụp **ảnh ngang** (gần 16:9), phóng trang khoảng 125% hoặc cắt sát nội dung để chữ đọc được.
4. Không để lộ email thật, họ tên trẻ thật hay thông tin cá nhân.
5. Biên dịch: `cd baocao` rồi chạy `pdflatex BaoCao_OpenGuardKids_v2.tex` **3 lần** (cần TeX Live hoặc MiKTeX). Mở PDF, kiểm ảnh ở mục 3.5 và số trang. Không có LaTeX thì chỉ cần commit 3 ảnh.

Bằng chứng nghiệm thu (`nslookup`, đồng hồ bấm giờ, điện thoại...) lưu riêng trong `tools/acceptance/results/`, không dùng chung 3 ảnh trên.
