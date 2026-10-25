# 🗓️ Dự Kiến Kế Hoạch Các Tuần Tới — Dự Án OpenGuard Kids (OGK)

> **Mục tiêu tổng thể:** Hoàn thiện kết nối End-to-End 3 phân hệ (`agent/` ↔ `backend/` ↔ `frontend/`), làm sạch kiến trúc & bảo mật hệ thống (**Tư duy thiết kế hệ thống & bảo mật chiếm 20% điểm**), hoàn tất Báo cáo kỹ thuật và quay Video Demo thực nghiệm đạt điểm tối đa theo tiêu chí chấm của giảng viên.

---

## 📌 TUẦN 1 (Tuần tới nữa): Kết Nối Agent End-to-End, Định Hình Bản Sắc UI & Viết Report Backend

### 1. Phân công nhiệm vụ chính
- **Thành viên 1 — Lead / Agent (`agent/`):**
  - Kết nối trực tiếp `agent/` (`service.py`, `sync_client/`, `local_cache/`, `tray_ui/`, `dns_proxy/`, `process_monitor/`) với hệ thống `backend/` và `frontend/` đang chạy thực tế.
  - Kiểm tra thông suốt luồng End-to-End: Ghép đôi bằng mã 8 ký tự (`POST /api/v1/enroll/pair`) $\rightarrow$ Nhận & xác thực chữ ký chính sách `HMAC-SHA256` $\rightarrow$ Đẩy lô sự kiện 7 trường F3 (`POST /api/v1/events/batch`) $\rightarrow$ Nhận lệnh khẩn cấp (`LOCK_NOW`, `UNLOCK`, `ADD_TIME`, `WIPE_LOCAL_CACHE`) dưới 5 giây.
- **Thành viên 3 — Frontend (`frontend/`):**
  - **Hiệu chỉnh UI/UX cho mang tính riêng biệt (Độc bản):** Thoát khỏi cảm giác giao diện mẫu chung chung; định hình rõ phong cách thị giác riêng của **OpenGuard Kids – "Người Bạn Đồng Hành"** (tông màu thân thiện gia đình, thẻ trạng thái trực quan, biểu đồ dễ đọc cho phụ huynh Việt Nam, hiệu ứng chuyển trạng thái mượt khi khóa/mở khóa hoặc cộng giờ).
- **Thành viên 2 — Backend (`backend/`):**
  - **Hoàn thành phần viết Báo cáo kỹ thuật (Report) của phân hệ Backend:** Trình bày chi tiết kiến trúc REST API + WebSocket, lược đồ cơ sở dữ liệu SQLite (WAL mode), cơ chế bảo mật mật khẩu `Argon2id`, mã hóa `AES-256-GCM`, ký số chính sách `HMAC-SHA256`, chống đếm trùng sự kiện (`idempotency_key`) và chống lỗi `IDOR` / `CSRF`.

### 2. Gợi ý cân bằng khối lượng công việc & tối ưu điểm số
> **`[ai-note]` Gợi ý chia đều việc trong Tuần 1:**
> - **Cho Backend (để chia sẻ tải với Lead khi nối Agent):** Trong lúc viết Report Backend, Backend tạo sẵn 1 script `seed_demo_data.py` để bơm sẵn dữ liệu mẫu 7 ngày (đúng chuẩn 7 trường F3, tên miền cấp hai, không chứa tên miền nhạy cảm thật) vào SQLite. Nhờ đó, khi **Frontend** tinh chỉnh UI biểu đồ và khi **Lead** test nối Agent, cả nhóm có ngay dữ liệu đẹp và chân thực để nhìn trên Dashboard mà không phải chờ chạy máy đủ 7 ngày.
> - **Cho Frontend (để UI ăn điểm Thiết kế & Đạo đức NT1–NT5):** Khi làm mới UI, nên tạo sự khác biệt rõ rệt giữa **2 không gian màu**:
>   1. *Parent Portal (Cổng Phụ Huynh)*: Tông Xanh Navy / Indigo đĩnh đạc, rõ ràng về số liệu và kiểm soát.
>   2. *Child Corner (Góc Của Con - NT3 & NT5)*: Tông Xanh Ngọc / Cam Ấm thân thiện, ngôn ngữ khích lệ (*"Hôm nay con đã học tập rất chăm chỉ!"*, hiển thị rõ ai đặt quy tắc và nút *"Xin thêm 15 phút"*), tuyệt đối không dùng giao diện màu đỏ cảnh báo kiểu "phần mềm gián điệp / trừng phạt".
> - **Cho Lead (Agent):** Sau khi nối Agent vào Backend xong, ghi lại các thông số đo đạc thực tế (độ trễ phân giải DNS nội bộ $< 5\text{ms}$, RAM tiêu thụ của Agent $< 40\text{MB}$, thời gian thực thi lệnh khẩn $< 2\text{s}$) để tuần sau đưa vào bảng Thực nghiệm & Đo đạc (chiếm **15% tổng điểm**).

---

## 📌 TUẦN 2: Hoàn Thiện Report Tổng, Tạo Điểm Nhấn Độc Đáo & Quay Video Demo

### 1. Phân công nhiệm vụ chính
- **Thành viên 3 — Frontend (`frontend/`):**
  - Hoàn thành toàn bộ phần viết Report của phân hệ Frontend (cập nhật lại toàn bộ ảnh chụp màn hình UI mới đã hiệu chỉnh ở Tuần 1, giải thích cách thiết kế giao diện đáp ứng 6 nguyên tắc đạo đức `NT1`–`NT6`).
  - Tiến hành **quay Video Demo** luồng tương tác trên giao diện Web (Phụ huynh cấu hình lịch tuần $7 \times 48$, bấm khóa máy / cộng giờ nóng, trẻ gửi yêu cầu xin thêm giờ và xem nhật ký kiểm toán).
- **Thành viên 2 — Backend (`backend/`):**
  - Viết nốt các phần tính năng còn dang dở phát sinh trong quá trình ghép nối.
  - **Cải thiện & bổ sung tính năng tạo sự độc đáo ăn điểm cho Web** (xem gợi ý chi tiết ở mục `[ai-note]` bên dưới).
  - Nếu hoàn thành sớm thì phối hợp cùng Frontend quay/dựng Video Demo (đặc biệt là các cảnh demo kỹ thuật: kiểm tra chữ ký `HMAC-SHA256`, chống sửa gói tin, xóa sạch dữ liệu 90 ngày).
- **Thành viên 1 — Lead / Agent (`agent/`):**
  - Viết phần Report kỹ thuật của phân hệ Agent (kiến trúc DNS Proxy cổng 53, ép SafeSearch VIP, chặn DoH Canary, giám sát tiến trình bằng mã băm `SHA-256`, chống chỉnh lùi giờ hệ thống bằng `monotonic clock`, bảo vệ khóa bằng `DPAPI/AES-GCM`, tự dừng khi mất biểu tượng khay hệ thống `Anti-Stealth`).
  - Tiến hành **Review tổng thể toàn bộ dự án** (rà soát code cả 3 thư mục `agent/`, `backend/`, `frontend/` và ghép nối 3 phần báo cáo thành 1 file Báo cáo hoàn chỉnh thống nhất văn phong).

### 2. Gợi ý cân bằng khối lượng công việc & tạo điểm nhấn độc đáo
> **`[ai-note]` Gợi ý các tính năng "ăn điểm sáng tạo" cho Backend & kịch bản quay Demo ở Tuần 2:**
> - **Gợi ý cho Backend (3 tính năng nhỏ gọn nhưng cực kỳ ăn điểm Tư duy Hệ thống & Bảo mật):**
>   1. **Cảnh báo An ninh Thông minh (Tamper & Anomaly Alert Banner):** Khi Agent phát hiện trẻ cố tình chỉnh lùi giờ hệ thống hoặc đổi tên file `.exe` (bị bắt qua mã băm `SHA-256`), Backend đẩy thông báo thời gian thực lên Dashboard Phụ huynh dưới dạng thẻ *"Gợi ý trò chuyện cùng con"* thay vì cảnh báo cứng nhắc.
>   2. **Xuất Báo cáo Minh bạch Định kỳ (Export JSON/CSV chuẩn quyền riêng tư):** Cho phép phụ huynh (và trẻ) tải về bản sao dữ liệu hoạt động 7 ngày gần nhất để kiểm chứng hệ thống chỉ lưu đúng 7 trường mục F3 (chứng minh tuân thủ `NT2` và `PRIVACY.md`).
>   3. **Chế độ "Kỳ Thi / Ôn Tập" (Exam Focus Preset 1-Click):** Bên cạnh Preset 6–11 tuổi bắt buộc, thêm 1 nút kích hoạt nhanh chế độ Ôn thi (tự động mở toàn bộ web/app Giáo dục, tạm khóa Mạng xã hội & Game trong 2 giờ mà không làm mất lịch tuần gốc).
> - **Gợi ý cho Frontend & Backend khi quay Video Demo:**
>   - Nên chia kịch bản Video Demo (khoảng 5–7 phút) bám sát **7 kịch bản kiểm thử bắt buộc trong Mục 3.2 của thầy**:
>     1. *Phút 0:00 – 1:00*: Ghép đôi thiết bị bằng mã 8 ký tự & hiển thị thông báo minh bạch trên Tray UI (`NT1`).
>     2. *Phút 1:00 – 2:00*: Chặn tên miền mô phỏng (`adult-sim-01.example.com`) hiện trang giải thích tiếng Việt (`NT4`), ép Google SafeSearch & chứng minh `0` dương tính giả trên `moet.gov.vn`, `111.vn`, `scratch.mit.edu` (`NT6`).
>     3. *Phút 2:00 – 3:00*: Trẻ đổi tên `notepad.exe` $\rightarrow$ `valorant.exe` bị bắt bằng mã băm `SHA-256`; chỉnh lùi đồng hồ 3 giờ bị bắt bằng `monotonic clock`.
>     4. *Phút 3:00 – 4:30*: Trẻ bấm *"Xin thêm 15 phút"* (`NT3`) $\rightarrow$ Phụ huynh bấm duyệt trên Web $\rightarrow$ Máy trẻ nhận thêm giờ dưới 5 giây qua WebSocket.
>     5. *Phút 4:30 – 6:00*: Demo ngắt mạng (Offline SQLite Queue) + Sửa trộm file chính sách bị `HMAC-SHA256` từ chối + Bấm nút *"Xóa toàn bộ dữ liệu của con tôi"*.

---

## 📌 TUẦN 3: Họp Team, "Dọn Rác Hệ Thống", Tinh Chỉnh & Hoàn Thiện Dự Án

### 1. Phân công nhiệm vụ chính
- **Họp toàn nhóm (All Members):**
  - Cùng xem lại bản ghép nối hoàn chỉnh (Code + Báo cáo Word/PDF + Slide thuyết trình + Video Demo) để đánh giá xem còn điểm nào cần cải thiện không.
  - Thực hiện chiến dịch **"Dọn rác hệ thống" (System Cleanup & Security Hardening)** trên cả 3 thư mục `agent/`, `backend/`, `frontend/` (chi tiết ở mục dưới).
  - Hiệu chỉnh các chi tiết nhỏ lặt vặt (lỗi chính tả trên giao diện, căn chỉnh biểu đồ, đồng bộ thuật ngữ tiếng Việt trong báo cáo) và đóng gói nộp bài.

### 2. Gợi ý chuẩn bị bảo vệ đồ án cho cả nhóm
> **`[ai-note]` Gợi ý ôn tập chéo cho buổi họp Team Tuần 3:**
> - Giảng viên sẽ hỏi vấn đáp từng thành viên về **toàn bộ kiến trúc và các quyết định thiết kế**, đặc biệt là câu hỏi bắt buộc trong đề:
>   - *"Sau $N$ ngày mất kết nối máy chủ, nhóm chọn `Fail-Open` hay `Fail-Closed`? Tại sao?"* $\rightarrow$ Cả 3 thành viên cần thống nhất câu trả lời: Hệ thống hỗ trợ cấu hình cả 3 chế độ, trong đó mặc định chọn **`SAFE_EDUCATIONAL` (Fail-Safe Giáo dục)**: sau 7 ngày mất mạng, Agent vẫn giữ nguyên bộ lọc DNS an toàn & miễn trừ giáo dục/cứu hộ (`NT6`), cho phép dùng ứng dụng học tập bình thường nhưng giới hạn giải trí ở mức an toàn (30 phút/ngày) để vừa bảo vệ trẻ vừa không làm gián đoạn việc học khi máy chủ gặp sự cố.
>   - Mỗi thành viên dành 15 phút đọc qua phần **Take-Note Kỹ Thuật** của 2 bạn còn lại để nếu thầy hỏi bất kỳ ai về `HMAC-SHA256`, `DPAPI`, `WAL mode` hay `DNS SafeSearch` đều trả lời trôi chảy.

---

## 🧹 QUY TRÌNH "DỌN RÁC HỆ THỐNG" & LÀM SẠCH BẢO MẬT (SYSTEM CLEANUP & SECURITY HARDENING)

> **Tại sao bước này cực kỳ quan trọng?**  
> Trong thang điểm của thầy, **Tư duy Thiết kế Hệ thống & Bảo mật chiếm 20%** và **Đạo đức / Quyền riêng tư chiếm 15%**. Một repository gọn gàng, không còn file rác, không lộ khóa bí mật硬 (hardcoded secrets), không còn code thừa hay dữ liệu nhạy cảm sẽ tạo ấn tượng chuyên nghiệp tuyệt đối khi giảng viên mở code chấm bài.

### 1. Dọn rác Mã nguồn & Cấu trúc Thư mục (Code & Repo Hygiene)
- [ ] **Xóa toàn bộ file tạm & bộ đệm sinh ra khi chạy thử:**
  - Xóa các thư mục `__pycache__/`, `.pytest_cache/`, file database nháp (`*.db`, `*.db-wal`, `*.db-shm`), thư mục `dist/` hoặc `node_modules/` nếu vô tình lọt vào Git tracking.
  - Kiểm tra lại file [`.gitignore`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/.gitignore) ở thư mục gốc để đảm bảo mọi file sinh tự động đều bị chặn commit.
- [ ] **Loại bỏ Dead Code & Console Log thừa:**
  - Trong `frontend/`: Xóa các dòng `console.log()` debug tạm thời, các component hoặc biến không sử dụng, và các đoạn dữ liệu giả (mock data) không còn dùng sau khi đã nối API thật (chỉ giữ lại chế độ Fallback Demo có chủ đích và có chú thích rõ ràng).
  - Trong `backend/` và `agent/`: Xóa các đoạn code comment cũ không dùng tới, gom các hằng số cấu hình về đầu file hoặc biến môi trường (`os.getenv`).

### 2. Rà soát An toàn Bảo mật & Quyền riêng tư (Security & Privacy Audit)
- [ ] **Kiểm tra tuyệt đối KHÔNG có tên miền người lớn thật (Quy định Phụ lục Đề bài):**
  - Chạy lệnh tìm kiếm toàn bộ repo để chắc chắn 100% chỉ sử dụng các tên miền mô phỏng an toàn chuẩn RFC 2606 (`adult-sim-01.example.com`, `unsafe-content-01.test`), tuyệt đối không có bất kỳ tên miền nhạy cảm thật nào trong code, database mẫu hay ảnh chụp màn hình.
- [ ] **Kiểm tra tuân thủ Thu nhỏ dữ liệu (NT2 & Mục F3):**
  - Đảm bảo không có bất kỳ trường nào lưu *tiêu đề cửa sổ (window title)*, *URL đầy đủ (full URL path/query)*, *ảnh chụp màn hình* hay *phím gõ* trongทั้ง Database Backend, SQLite Agent và giao diện Frontend.
- [ ] **Kiểm tra bảo mật khóa & cấu hình (Mục F4 & F5):**
  - Đảm bảo các khóa bí mật trên Backend (`OGK_MASTER_SECRET`, `OGK_JWT_SECRET`, `OGK_PEPPER`) đọc qua biến môi trường kèm giá trị mặc định chỉ dành cho môi trường Lab có ghi chú rõ.
  - Đảm bảo CORS trên Backend chỉ mở cho đúng địa chỉ Frontend (`http://localhost:5173`, `http://127.0.0.1:5173`), không để `allow_origins=["*"]` bừa bãi khi chạy chế độ chuẩn.
  - Đảm bảo trên Agent, token thiết bị luôn đi qua lớp mã hóa `DPAPI` / `AES-256-GCM` (`LocalSecretProtector`) và kênh IPC nội bộ luôn kiểm tra `X-Local-IPC-Token`.

### 3. Đồng bộ Tài liệu & Kịch bản Chạy 1-Click (Documentation & Reproducibility)
- [ ] Kiểm tra lại cả 4 file tài liệu chính: [`README.md`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/README.md), [`PRIVACY.md`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/PRIVACY.md), [`backend/readme.md`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/backend/readme.md), [`frontend/readme.md`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/frontend/readme.md) để đảm bảo hướng dẫn cài đặt và chạy thử hoạt động trơn tru ngay từ lần chạy đầu tiên trên máy mới.
