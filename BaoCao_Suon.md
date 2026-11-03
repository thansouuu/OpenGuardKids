# SƯỜN BÁO CÁO ĐỒ ÁN: OPENGUARD KIDS

*Công cụ đồng hành, không phải phần mềm theo dõi lén: hỗ trợ quản lý việc sử dụng máy tính của trẻ em*

> Cách dùng sườn: mỗi mục có **Ý chính** (nội dung cần viết) và **Cần có** (bằng chứng, hình, số đo cần đính kèm).
> Chỗ ghi `[ĐIỀN]` là số liệu hoặc thông tin nhóm phải tự bổ sung. Không điền số khi chưa đo thật.
> Phân công gợi ý: TV1 (Agent) viết chương 5 và 6.1; TV2 (Backend) viết 6.2 và 7.2; TV3 (Frontend, giao diện trẻ, kiểm thử) viết 6.3 và chương 8.

---

## Trang bìa và mục lục

- Tên đề tài, môn học, nhóm (3 thành viên, mã số sinh viên), giảng viên hướng dẫn, ngày nộp.
- Lời cam đoan: sản phẩm không có chế độ ẩn, chỉ thử nghiệm trên máy của nhóm và có sự đồng ý.
- Bảng phân công và đóng góp của từng thành viên (khớp với vấn đáp cá nhân).

---

## CHƯƠNG 1. MỞ ĐẦU

### 1.1. Bối cảnh và lý do chọn đề tài
- **Ý chính:** trẻ em dùng máy tính nhiều hơn, phụ huynh cần công cụ quản lý nhưng nhiều phần mềm hiện có hoạt động như phần mềm theo dõi lén (ghi phím, chụp màn hình, đọc nội dung).
- **Ý chính:** đặt vấn đề giữa hai thái cực: kiểm soát quá mức xâm phạm riêng tư và không kiểm soát thì trẻ gặp rủi ro.
- **Cần có:** 2–3 nguồn tham khảo về thời gian trẻ dùng thiết bị hoặc các sản phẩm tương tự (ghi nguồn đầy đủ, không tự bịa số liệu).

### 1.2. Mục tiêu đề tài
- Mục tiêu chung: xây dựng hệ thống quản lý thời gian, ứng dụng và website cho trẻ, **minh bạch với trẻ**.
- Mục tiêu cụ thể: liệt kê 4–5 gạch đầu dòng gắn với F1–F5 trong đề.

### 1.3. Phạm vi và giới hạn
- Phạm vi: Windows 10/11 (x64), chạy trong LAN hoặc máy chủ phòng lab.
- **Ngoài phạm vi (danh mục cấm):** đọc nội dung tin nhắn, email, tài liệu; ẩn tiến trình hoặc rootkit; gửi dữ liệu cho bên thứ ba; thử nghiệm trên trẻ em thật hoặc máy người khác khi chưa có đồng ý.
- Phạm vi sử dụng hợp pháp: nêu rõ (đề yêu cầu tài liệu phải ghi).

### 1.4. Bố cục báo cáo
- Một đoạn ngắn tóm tắt từng chương.

---

## CHƯƠNG 2. TỔNG QUAN VÀ ĐIỂM MỚI

### 2.1. Tổng quan giải pháp
- **Ý chính:** ba thành phần: OGK-Agent (máy trẻ), OGK-Server (máy chủ), Dashboard phụ huynh (web) cùng một giao diện cho trẻ.
- **Cần có:** sơ đồ tổng thể (vẽ lại từ mục 2.1 của đề, bản Việt hóa).

### 2.2. Khảo sát nhanh giải pháp hiện có
- **Ý chính:** so sánh 3–4 sản phẩm (ví dụ các ứng dụng giám sát của hệ điều hành và phần mềm thương mại) theo bảng.
- **Cần có:** bảng so sánh các tiêu chí: minh bạch với trẻ, dữ liệu thu thập, mã nguồn mở, lọc DNS cục bộ, hoạt động ngoại tuyến, ghi nhận sự đồng ý của cha mẹ. `[ĐIỀN]` sau khi nhóm khảo sát thật.

### 2.3. Điểm mới và đóng góp của đề tài
Gợi ý các điểm có thật trong sản phẩm (kiểm tra lại từng điểm trước khi đưa vào báo cáo):
1. **Minh bạch hai chiều:** trẻ xem được báo cáo giống phụ huynh và nhật ký đổi luật của phụ huynh (NT5).
2. **Mọi lần chặn đều có lý do và người đặt luật** (NT4), không giả vờ lỗi mạng.
3. **Tối thiểu dữ liệu:** lược đồ sự kiện chỉ 7 trường, không lưu URL đầy đủ, tiêu đề cửa sổ, phím gõ, ảnh chụp màn hình (NT2).
4. **Chống lạm dụng bằng thiết kế:** agent tự dừng nếu không hiển thị được biểu tượng khay hệ thống (F5).
5. **Trẻ có tiếng nói:** nút "Xin thêm giờ" và "Con nghĩ trang này bị chặn nhầm" (NT3).
6. **Danh sách miễn chặn vĩnh viễn:** cổng trường học, tổng đài 111, cứu hộ khẩn cấp (NT6).
7. **Hoạt động ngoại tuyến an toàn:** đệm sự kiện, khóa chống trùng, chọn chính sách khi mất kết nối lâu.

---

## CHƯƠNG 3. CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ

*(Mỗi mục 1/2–1 trang, tập trung vào lý do chọn, không chép tài liệu.)*

- 3.1. DNS và cơ chế phân giải; lọc bằng DNS proxy cục bộ; SafeSearch qua bản ghi DNS; DNS-over-HTTPS và canary domain.
- 3.2. Dịch vụ Windows (SCM), phiên người dùng và tài khoản SYSTEM; khóa máy bằng API hệ thống.
- 3.3. Giao tiếp thời gian thực: HTTP + heartbeat, WebSocket.
- 3.4. Mật mã học dùng trong hệ thống: Argon2id, HMAC-SHA256, AES-GCM, JWT, TLS 1.2+ và ghim chứng chỉ.
- 3.5. Công nghệ: Python, FastAPI, SQLAlchemy, SQLite (WAL), dnslib, psutil, pywin32, React/Vite, pywebview.
- 3.6. Cơ sở pháp lý và đạo đức: Nghị định 13/2023 về bảo vệ dữ liệu cá nhân (sự đồng ý của cha mẹ khi ghép đôi).

---

## CHƯƠNG 4. PHÂN TÍCH YÊU CẦU

### 4.1. Nguyên tắc thiết kế NT1–NT6
- Bảng: nguyên tắc ↔ biểu hiện trong sản phẩm ↔ nơi hiện thực (module, màn hình).

### 4.2. Yêu cầu chức năng (F1–F4)
- Bảng theo mức BẮT BUỘC / NÊN CÓ / CÓ THÌ TỐT, cột "Đã làm / Chưa làm" (xem chương 8).

### 4.3. Yêu cầu phi chức năng (F5)
- Bảo mật, hiệu năng (RAM agent mục tiêu dưới 40 MB, độ trễ DNS), độ chính xác đếm giờ (sai số ±30 giây/giờ), độ trễ lệnh khẩn dưới 5 giây, chính sách có hiệu lực dưới 60 giây.

### 4.4. Tác nhân và ca sử dụng
- **Cần có:** sơ đồ use case: phụ huynh, trẻ, quản trị, hệ thống.

---

## CHƯƠNG 5. THIẾT KẾ HỆ THỐNG

### 5.1. Kiến trúc tổng thể
- Sơ đồ thành phần và luồng dữ liệu; ranh giới tin cậy (máy trẻ, mạng, máy chủ).

### 5.2. Thiết kế OGK-Agent
- Service (SYSTEM): đếm giờ, áp chính sách, kiểm soát ứng dụng, DNS proxy, bộ đệm cục bộ.
- Tray UI (quyền người dùng) và cửa sổ cho trẻ; giao tiếp qua HTTP `127.0.0.1` kèm token cục bộ (`X-Local-IPC-Token`).
- **Cần có:** sơ đồ lớp/mô-đun của agent.

### 5.3. Thiết kế OGK-Server
- Các router: auth, enroll/pairing, policy, events, commands, reports, audit.
- Mô hình dữ liệu **1 phụ huynh : n trẻ : m thiết bị**; mỗi trẻ có một chính sách.
- **Cần có:** sơ đồ quan hệ thực thể (ERD) từ `models.py`.

### 5.4. Thiết kế dashboard phụ huynh và giao diện trẻ
- Màn hình chính, lưới lịch tuần 7×48 (độ phân giải 30 phút), duyệt yêu cầu, báo cáo.
- **Cần có:** ảnh chụp màn hình thật (không dùng mockData).

### 5.5. Giao thức giữa các thành phần (bắt buộc đặc tả)
Mỗi mục: mô tả, sơ đồ trình tự, ví dụ gói tin (đã che bí mật).
1. **Ghép đôi:** mã 8 ký tự, hạn 10 phút, device fingerprint, trả `device_id` + access token (15 phút) + refresh token.
2. **Heartbeat 60 giây:** trạng thái, quota đã dùng, `policy_version` → phiên bản mới nhất + lệnh chờ → `GET /policy` khi lệch.
3. **Lệnh khẩn qua WebSocket:** `LOCK_NOW`, `UNLOCK`, `ADD_TIME`, `SYNC_POLICY`, `WIPE_LOCAL_CACHE`, `REQUEST_REJECTED`; xác thực bằng header `Authorization`.
4. **Chế độ ngoại tuyến:** đệm sự kiện, lô tối đa 500 sự kiện, `idempotency_key`.
5. **Chính sách hết hạn:** nêu rõ lựa chọn **fail-open / fail-closed / an toàn giáo dục** và **lý do chọn** (đề yêu cầu bảo vệ khi vấn đáp). `[ĐIỀN: quyết định của nhóm]`
- **Cần có:** mã lỗi và xử lý lỗi cho từng bước.

---

## CHƯƠNG 6. HIỆN THỰC CHI TIẾT

### 6.1. Agent *(TV1)*
1. **Đếm thời gian thực:** chỉ tính khi máy mở khóa và có thao tác trong 5 phút; chống chỉnh đồng hồ (neo đồng hồ đơn điệu).
2. **Cảnh báo và khóa:** cảnh báo 10/5/1 phút, ân hạn 60 giây, khóa ngoài khung giờ trong 5 giây, ngân sách theo nhóm ứng dụng.
3. **Kiểm soát ứng dụng:** nhận diện bằng tên tiến trình + SHA-256 (ví dụ đổi tên `notepad.exe` thành `game.exe`); kết thúc tiến trình và giải thích lý do.
4. **DNS proxy cục bộ:** chặn theo tên miền và tên miền con; phân loại 6 nhóm (bảng phân loại ≥ 200 mục); SafeSearch; xử lý DoH; danh sách miễn chặn; trang giải thích chặn.
5. **Đồng bộ:** heartbeat, WebSocket với tự kết nối lại, xác minh HMAC và chống hạ cấp phiên bản chính sách.
6. **Bộ đệm cục bộ:** SQLite WAL, ACL chỉ SYSTEM/Administrators ghi, xóa 90 ngày, `WIPE_LOCAL_CACHE`.
7. **Chạy như dịch vụ Windows:** cài/gỡ, chạy trong phiên của trẻ, tự khởi động lại; **chống chạy ẩn (F5)**.
8. **Đóng gói và chạy:** `--run`, `--enforce`, `--manage-dns`, `--strict-acl` (chế độ an toàn là mặc định).
- **Cần có:** đoạn mã tiêu biểu (không quá 15 dòng mỗi đoạn) và giải thích.

### 6.2. Server *(TV2)*
1. Xác thực phụ huynh: Argon2id, tối thiểu 10 ký tự, khóa tạm 15 phút sau 5 lần sai, giới hạn tần suất theo IP, TOTP (điểm cộng).
2. Phiên: cookie HttpOnly/Secure/SameSite=Lax, hạn 12 giờ, đăng xuất hủy phiên, chống CSRF.
3. Xác thực thiết bị: token 15 phút + refresh, danh sách thu hồi, thu hồi thiết bị.
4. Phân quyền ba vai trò (parent, child-view, admin) và chống IDOR ở tầng truy vấn.
5. Chính sách: đánh số phiên bản, ký HMAC, phát hành tới agent.
6. Nhật ký kiểm toán: ai, lúc nào, từ IP nào, giá trị cũ và mới; trẻ xem được.
7. Báo cáo, lưu 90 ngày và tác vụ xóa tự động, "xóa toàn bộ dữ liệu của con tôi".
8. TLS 1.2+ và chứng chỉ tự ký.

### 6.3. Dashboard và giao diện trẻ *(TV3)*
1. Dashboard: biểu đồ theo ngày/tuần, top 10 ứng dụng, top 10 tên miền, số lần chặn, danh sách yêu cầu của trẻ.
2. Lưới lịch tuần 7×48, hạn mức ngày thường/cuối tuần.
3. Giao diện cho trẻ: "Hôm nay em đã dùng gì", đồng hồ còn lại, lý do bị chặn, nhật ký đổi luật, nút xin thêm giờ và báo chặn nhầm.
4. Biểu tượng khay hệ thống và thông báo khi agent khởi động (NT1).

---

## CHƯƠNG 7. BẢO MẬT VÀ QUYỀN RIÊNG TƯ

### 7.1. Mô hình đe dọa
- Bảng: mối đe dọa ↔ biện pháp. Ví dụ: trẻ kết thúc agent, chỉnh đồng hồ, sửa chính sách trên đường truyền, đổi DNS thủ công, dùng DoH, đọc bộ đệm cục bộ, tấn công IDOR.
- **Cần có:** nêu thẳng các hạn chế còn lại (ví dụ trẻ có quyền admin thì vượt được), không né tránh.

### 7.2. Biện pháp bảo mật đã hiện thực
- Kênh truyền (TLS, ghim chứng chỉ), định danh thiết bị, mã hóa trường nhạy cảm (AES-GCM), khóa lấy từ biến môi trường (không ghi cứng), ACL cục bộ.

### 7.3. Quyền riêng tư và tuân thủ
- **Bảng PRIVACY.md:** trường dữ liệu ↔ mục đích ↔ thời hạn lưu ↔ ai xem được. Trường nào không giải thích được mục đích thì loại.
- Ghi nhận sự đồng ý của cha mẹ khi ghép đôi (Nghị định 13/2023); quyền xóa dữ liệu.

### 7.4. Chống lạm dụng
- Không có chế độ ẩn; agent tự dừng nếu không hiện được biểu tượng; phạm vi sử dụng hợp pháp.

---

## CHƯƠNG 8. KIỂM THỬ VÀ ĐÁNH GIÁ

### 8.1. Phương pháp và môi trường
- Máy ảo Windows 10/11, tài khoản trẻ là tài khoản thường, máy chủ `[ĐIỀN: cấu hình]`.
- Quy ước dữ liệu kiểm thử: chỉ dùng tên miền công khai và an toàn, **không dùng nội dung người lớn thật**.

### 8.2. Kiểm thử tự động
- Liệt kê bộ test của từng phần và kết quả `[ĐIỀN: số test đạt/tổng chạy lại ngày nộp]`: test agent, test backend, test cửa sổ trẻ, kiểm thử đầu-cuối agent + server thật.

### 8.3. Kiểm thử nghiệm thu theo tiêu chí của đề
Bảng: tiêu chí ↔ cách đo ↔ kết quả `[ĐIỀN]` ↔ đạt/không đạt.

| Tiêu chí | Cách đo |
|---|---|
| Đặt quota 3 phút, hệ thống khóa đúng hạn | Máy ảo, `--enforce` |
| Ngoài khung giờ, khóa trong 5 giây | Tắt một ô 30 phút |
| Sai số đếm giờ ≤ ±30 giây/giờ | Bấm giờ tay 1 giờ |
| Lùi đồng hồ 3 giờ: quota không tăng, có ghi sự kiện | Chỉnh đồng hồ máy ảo |
| Đổi tên `notepad.exe` thành `game.exe` vẫn nhận diện | Thử trực tiếp |
| Chặn ≥ 95% trong bộ 50 tên miền | Chạy `dnsq.py` |
| 0 dương tính giả trên 20 tên miền giáo dục | Chạy `dnsq.py` |
| SafeSearch kiểm chứng bằng nslookup và trình duyệt | Máy ảo, đổi DNS thật |
| Lệnh khẩn dưới 5 giây | Đo độ trễ |
| Chính sách có hiệu lực dưới 60 giây | Đo độ trễ |
| RAM agent dưới 40 MB | Task Manager |

### 8.4. Kịch bản demo
- D1: cảnh báo 10/5/1 phút và ân hạn 60 giây. D2: chặn tên miền và trang giải thích. D3: lệnh khẩn từ web. D4: mất mạng rồi có lại. D5: xóa dữ liệu của trẻ.

### 8.5. Đánh giá kết quả và thảo luận
- Đạt gì, chưa đạt gì, vì sao.

---

## CHƯƠNG 9. HẠN CHẾ VÀ HƯỚNG PHÁT TRIỂN

### 9.1. Hạn chế (ghi trung thực)
- Một trẻ thuộc một tài khoản phụ huynh (đúng đề: 1 phụ huynh : n trẻ : m thiết bị); chưa hỗ trợ hai phụ huynh cùng quản lý.
- Chưa có chức năng quên mật khẩu.
- Phản hồi của phụ huynh với yêu cầu của trẻ chưa hiển thị đầy đủ ở giao diện trẻ `[kiểm tra trạng thái khi nộp]`.
- Những mục chưa kiểm chứng trên máy thật `[ĐIỀN theo kết quả chương 8]`.

### 9.2. Hướng phát triển
- Đồng quản lý nhiều phụ huynh; quên mật khẩu; thưởng giờ khi hoàn thành nhiệm vụ; hỗ trợ hệ điều hành khác; phân loại bằng danh sách cập nhật được.

---

## CHƯƠNG 10. KẾT LUẬN
- Tóm tắt 1/2 trang: bài toán, giải pháp, điểm mới, kết quả đo, bài học.

---

## TÀI LIỆU THAM KHẢO
- Nghị định 13/2023/NĐ-CP; RFC 6238 (TOTP), RFC 8484 (DoH), RFC 6455 (WebSocket), RFC 8446/5246 (TLS); tài liệu Windows API (LockWorkStation, dịch vụ); tài liệu FastAPI, dnslib, OWASP.
- `[ĐIỀN]` các nguồn khảo sát ở mục 2.2.

## PHỤ LỤC
- A. Bảng phân loại ≥ 200 tên miền (6 nhóm).
- B. Bộ 50 tên miền chặn và 20 tên miền giáo dục dùng để kiểm thử, kèm kết quả.
- C. PRIVACY.md.
- D. Hướng dẫn cài đặt và chạy (backend, agent, web, cửa sổ trẻ).
- E. Danh sách API và lược đồ sự kiện 7 trường (`ts, device_id, child_id, type, subject, duration_sec, policy_id`).
- F. Bảng phân công và nhật ký đóng góp (git log).
