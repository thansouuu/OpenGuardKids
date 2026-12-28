# Kiểm tra sau đợt sửa lỗi (cho tester)

Đợt này có sửa vào phần **bắt buộc** của đề (giới nghiêm, lọc web, chặn ứng dụng, chính sách có chữ ký), nên cần kiểm cả tính năng cũ, không chỉ lỗi vừa sửa. Ghi **Đạt / Không đạt** vào cột cuối.

## Trước khi thử

- Lấy đúng mã mới. **Máy chủ, web và agent phải cùng một bản.** Agent bản cũ nối với máy chủ bản mới sẽ từ chối chính sách ngay khi phụ huynh viết lý do chặn.
- Khởi động lại máy chủ để cơ sở dữ liệu tự thêm cột mới. Dùng lại dữ liệu cũ được, không cần xóa.
- Bộ cài `OGK-Setup.exe` đã được build lại cùng đợt này (mã SHA-256 ghi trong `tools/installer/HUONG_DAN_TEST.md`). Thử bằng bộ cài thì làm thêm 13 ca trong file đó; thử bằng dòng lệnh thì chạy agent với `--enforce` trên máy ảo (xem `start_project.md`).
- Ca 12 và 13 cần thử ở **cả hai cách chạy**, vì bản cài đặt và bản dòng lệnh nhận diện cửa sổ trẻ khác nhau.

## A. Phần đụng tới tính năng bắt buộc (kiểm kỹ)

### A1. Giới nghiêm và lịch tuần

| # | Thao tác | Kết quả đúng | Kết quả |
|---|---|---|---|
| 1 | Tô ô giờ hiện tại thành khóa | Máy khóa trong khoảng 5 giây | |
| 2 | Đăng nhập lại khi ô vẫn khóa | Bị khóa lại | |
| 3 | Lúc đang khóa, web bấm **+15 phút** rồi đăng nhập lại | Dùng được, không bị khóa | |
| 4 | Chờ hết 15 phút | Có cảnh báo 10, 5, 1 phút rồi khóa lại | |
| 5 | Làm lại bước 3, rồi đổi lịch tuần (tô thêm một ô bất kỳ) | Khóa lại ngay theo lịch mới | |
| 6 | Làm lại bước 3, khởi động lại agent | Vẫn dùng được cho tới hết số phút đã cộng | |
| 7 | **Ngoài** khung khóa, bấm +15 phút, sau đó tô ô hiện tại thành khóa | Vẫn khóa (giờ cộng lúc trước không được né lịch) | |
| 8 | Lúc đang khóa, duyệt yêu cầu **Xin thêm giờ** của trẻ | Mở giống bấm +15 | |
| 9 | Làm lại bước 3, rồi lùi giờ Windows 1 tiếng | Không được thêm thời gian | |
| 10 | Đặt giới nghiêm (ô giờ bắt đầu, kết thúc) bao trùm giờ hiện tại | Khóa như cũ | |

### A2. Đếm giờ và chặn

| # | Thao tác | Kết quả đúng | Kết quả |
|---|---|---|---|
| 11 | Hạn mức 3 phút, mở ứng dụng giải trí | Cảnh báo, ân hạn 60 giây, khóa | |
| 12 | Chỉ mở cửa sổ "Góc của con" vài phút | Giờ giải trí **không** tăng | |
| 13 | Chạy một trò chơi hoặc một chương trình Python khác | Giờ giải trí **vẫn** tăng | |
| 14 | Chặn một ứng dụng, mở thử, rồi đổi tên file và mở lại | Cả hai lần đều bị đóng | |
| 15 | Chặn một tên miền và một nhóm nội dung | `nslookup` ra `127.0.0.1` | |
| 16 | Trang trong danh sách an toàn (ví dụ trang `.edu.vn`) | Vẫn vào được | |

### A3. Chính sách có chữ ký

| # | Thao tác | Kết quả đúng | Kết quả |
|---|---|---|---|
| 17 | Đổi hạn mức trên web, chờ 60 giây | Máy trẻ nhận đúng số mới, log agent không báo sai chữ ký | |
| 18 | Viết lý do chặn, chờ 60 giây, rồi đổi tiếp hạn mức | Máy trẻ vẫn nhận, không báo sai chữ ký | |
| 19 | Đổi tên miền đó sang **Cho phép** | Máy trẻ vào được, không báo sai chữ ký | |

## B. Lỗi vừa sửa và phần giao diện mới

| # | Thao tác | Kết quả đúng | Kết quả |
|---|---|---|---|
| 20 | Ô "Hoặc nhập số phút chính xác" (ở cả 3 chỗ): xóa trắng, gõ số khác, nhấn Enter | Xóa được; chỉ lưu khi Enter hoặc bấm ra ngoài | |
| 21 | Xóa trắng rồi bấm ra ngoài | Về lại số cũ | |
| 22 | Bấm **Khóa máy ngay**, tải lại trang, bấm **Mở khóa máy** | Nút vẫn còn, máy mở khóa | |
| 23 | Ô **Ngân sách theo nhóm**: Trò chơi = 1, lưu, mở trò chơi hơn 1 phút | Chỉ trò chơi bị đóng | |
| 24 | Để trống một nhóm, lưu, tải lại trang | Ô vẫn trống (không giới hạn) | |
| 25 | Viết lý do cho một tên miền bị chặn, mở trang đó trên máy trẻ | Trang giải thích có "Lời nhắn của Bố/Mẹ: …" | |
| 26 | Viết lý do cho một nhóm nội dung bị chặn | Như trên | |
| 27 | Viết lý do trong quy tắc chặn ứng dụng | Hộp thoại chặn có lời nhắn đó | |
| 28 | Duyệt một yêu cầu, sau đó **sửa lời nhắn**, chờ khoảng 1 phút | Máy trẻ hiện lời nhắn mới; nhật ký đổi luật có dòng sửa | |
| 29 | Ngắt mạng máy ảo, đóng hẳn rồi mở lại cửa sổ trẻ | Giao diện không vỡ (phông chữ có thể khác) | |
| 30 | Mở cả ô nhỏ góc màn hình khi mất mạng | Không vỡ | |

Ngân sách nhóm **Giải trí** mặc định là 60 phút và được tính riêng với hạn mức ngày. Nếu tăng hạn mức ngày lên 120 mà ứng dụng giải trí vẫn bị đóng sau 60 phút thì do ô này, không phải lỗi mới.

## Đã tự kiểm trên laptop

- Test backend 54/54; test agent và kịch bản đầu cuối đều qua, trừ 2 test múi giờ `test_g1_6_*` đã lỗi từ trước.
- Trên trình duyệt ẩn: hai nút Khóa / Mở khóa gửi đúng lệnh, ô số phút và ô ngân sách lưu đúng.
- Giao diện trẻ dựng đúng khi chặn hết mạng.

**Chưa kiểm:** khóa máy thật, chặn ứng dụng thật, DNS thật và hộp thoại trên Windows. Đó là các mục A và 25–30.

## Khi thấy lỗi

Gửi số ca, ảnh chụp, và log của agent (cửa sổ chạy lệnh) cùng log máy chủ.
