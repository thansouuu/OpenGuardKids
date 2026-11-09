# SƯỜN BÁO CÁO TIỂU LUẬN: OPENGUARD KIDS (OGK)
> **Đề tài:** Hệ thống hỗ trợ quản lý việc sử dụng máy tính của trẻ em trên nền tảng Windows  
> **Triết lý:** *"Công cụ đồng hành, không phải phần mềm theo dõi lén"*  
> **Quy mô báo cáo:** ~22 trang hoàn thiện (chuẩn biên dịch LaTeX/Overleaf)  
> **Giảng viên hướng dẫn:** ThS. Đỗ Hoàng Cường  
> **Lớp:** 25CNTN — Khoa CNTT, Trường ĐH Khoa học Tự nhiên (ĐHQG-HCM)  
> **Nhóm thực hiện:**  
> - Hứa Phước Duy (MSSV: 25120182) — Trưởng nhóm, phụ trách Agent & Kỹ thuật Hệ thống/Mạng  
> - Huỳnh Hải Đăng (MSSV: 25120002) — Phụ trách Backend Server, Mật mã & Bảo mật  
> - Trương Lâm Thành Danh (MSSV: 23120174) — Phụ trách Web Dashboard, Giao diện Trẻ & Kiểm thử  

---

## MỤC LỤC TỔNG THỂ

- [PHẦN ĐẦU (Trang 1 – 2)](#phần-đầu-trang-1--2)
- [CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI & TRIẾT LÝ THIẾT KẾ (Trang 3 – 4)](#chương-1-tổng-quan-đề-tài--triết-lý-thiết-kế-trang-3--4)
- [CHƯƠNG 2. ĐẶC TẢ 5 LUỒNG GIAO THỨC CỐT LÕI & MÔ HÌNH DỮ LIỆU (Trang 5 – 8)](#chương-2-đặc-tả-5-luồng-giao-thức-cốt-lõi--mô-hình-dữ-liệu-trang-5--8)
- [CHƯƠNG 3. HIỆN THỰC KỸ THUẬT HỆ THỐNG & MẠNG CHUYÊN SÂU (Trang 9 – 13)](#chương-3-hiện-thực-kỹ-thuật-hệ-thống--mạng-chuyên-sâu-trang-9--13)
- [CHƯƠNG 4. AN NINH, MẬT MÃ HỌC & QUYỀN RIÊNG TƯ (Trang 14 – 16)](#chương-4-an-ninh-mật-mã-học--quyền-riêng-tư-trang-14--16)
- [CHƯƠNG 5. THỰC NGHIỆM ĐO ĐẠC, NGHIỆM THU & KỊCH BẢN DEMO (Trang 17 – 19)](#chương-5-thực-nghiệm-đo-đạc-nghiệm-thu--kịch-bản-demo-trang-17--19)
- [CHƯƠNG 6. CÁC ĐIỂM MỚI SO VỚI ĐỀ BÀI (Trang 20 – 21)](#chương-6-các-điểm-mới-so-với-đề-bài-trang-20--21)
- [CHƯƠNG 7. HẠN CHẾ, HƯỚNG PHÁT TRIỂN & KẾT LUẬN (Trang 22)](#chương-7-hạn-chế-hướng-phát-triển--kết-luận-trang-22)

---

## CHI TIẾT CÁC MỤC VÀ TIỂU MỤC

### PHẦN ĐẦU (Trang 1 – 2)
1. **Trang bìa học thuật (Title Page):**
   - Khung viền kép TikZ chuẩn luận văn, họa tiết 4 góc cổ điển.
   - Quốc hiệu, Trường ĐH Khoa học Tự nhiên, Khoa CNTT, Bộ môn Mạng máy tính.
   - Tên đề tài, thông tin GVHD, lớp và danh sách 3 thành viên thực hiện.
2. **Mục lục tự động (Table of Contents)**
3. **Bảng thuật ngữ và ký hiệu viết tắt:**
   - `SCM` (*Service Control Manager*), `DoH` (*DNS-over-HTTPS*), `SLD` (*Second-Level Domain*), `VIP` (*Virtual IP - SafeSearch*), `HMAC` (*Hash-based Message Authentication Code*), `DPAPI` (*Data Protection API*), `WAL` (*Write-Ahead Logging*), `IDOR` (*Insecure Direct Object References*).
4. **Cam kết tuân thủ đạo đức & Danh mục cấm:**
   - Tuyệt đối không chạy ẩn, không cài rootkit/anti-kill kiểu mã độc.
   - Không đọc trộm văn bản, phím gõ, không chụp màn hình.
   - Không gửi dữ liệu cho bên thứ ba; tuân thủ Nghị định 13/2023/NĐ-CP.

---

### CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI & TRIẾT LÝ THIẾT KẾ (Trang 3 – 4)
* **1.1. Bối cảnh kỹ thuật & Đặt vấn đề**
  * Sự đánh đổi giữa hai thái cực: *Kiểm soát xâm phạm (Stalkerware/Keylogger/MITM TLS)* và *Buông lỏng kỹ thuật*.
  * Giải pháp *OpenGuard Kids*: Bạn đồng hành kỹ thuật số minh bạch (*Transparent Digital Companion*).
* **1.2. Ánh xạ 6 Nguyên tắc Thiết kế Đạo đức (NT1–NT6)**
  * **NT1 (Trẻ biết mình được hỗ trợ):** Icon khay nhấp nháy, banner khởi động, đếm ngược 10-5-1 phút + ân hạn 60s (`tray_ui/`, `process_monitor/`).
  * **NT2 (Tối thiểu hóa dữ liệu):** Chỉ lưu 7 trường siêu dữ liệu, rút gọn SLD, không URL đầy đủ, không tiêu đề cửa sổ (`backend/app/schemas.py`, `agent/local_cache/`).
  * **NT3 (Trẻ có tiếng nói):** Nút *"Xin thêm giờ"* và *"Báo chặn nhầm"* gửi thẳng lên dashboard phụ huynh (`agent/tray_ui/child_view.py`, `backend/app/api/reports.py`).
  * **NT4 (Mọi hành động giải thích được):** Trang giải thích tiếng Việt nêu rõ lý do và người đặt luật, không giả vờ đứt mạng (`agent/dns_proxy/block_server.py`).
  * **NT5 (Minh bạch hai chiều):** Trẻ xem chung báo cáo *"Hôm nay em đã dùng gì"* và nhật ký đổi luật của phụ huynh (`GET /ipc/my-day`, `GET /ipc/audit`).
  * **NT6 (An toàn có ưu tiên tuyệt đối):** Miễn chặn vĩnh viễn tên miền giáo dục (`*.edu.vn`) và Tổng đài Quốc gia 111 (`agent/dns_proxy/rules.py`).
* **1.3. Kiến trúc Tổng thể & 4 Ranh giới Tin cậy (Trust Boundaries)**
  * Sơ đồ khối 3 phân hệ: *OGK-Agent* ↔ *OGK-Server* ↔ *Web Dashboard*.
  * Cấu trúc mã theo module (tái cấu trúc 08/11): `agent/{agent_core, dns_proxy, process_monitor, local_cache, sync_client, tray_ui, features}`, `backend/app/{core, api, services}`, `frontend/src/{components, layout, pages}`. Mỗi gói một trách nhiệm; vẽ sơ đồ phụ thuộc (không vòng).
  * Phân định 4 ranh giới:
    1. *SYSTEM Boundary:* Dịch vụ Windows LocalSystem, quản lý DNS Proxy, đếm giờ, khóa quyền NTFS ACL.
    2. *User Session Boundary:* Giao diện khay hệ thống của trẻ, giao tiếp IPC nội bộ `127.0.0.1:18153`.
    3. *Untrusted Network Boundary:* Kênh truyền LAN/Internet bảo vệ bằng TLS 1.2+ Pinning và HMAC.
    4. *Server Boundary:* Máy chủ FastAPI, SQLite WAL, phân quyền RBAC và kiểm tra IDOR.

---

### CHƯƠNG 2. ĐẶC TẢ 5 LUỒNG GIAO THỨC CỐT LÕI & MÔ HÌNH DỮ LIỆU (Trang 5 – 8)
* **2.1. Đặc tả chi tiết 5 luồng giao thức tương tác (Bắt buộc theo Mục 2.3 đề bài)**
  * **2.1.1. Giao thức 1: Ghép đôi thiết bị & Ghi nhận đồng ý pháp lý (Enrollment)**
    - Phụ huynh sinh mã OTP 8 ký tự (hạn 10 phút) trên Dashboard.
    - Agent gửi OTP + device fingerprint; Server trả `device_id`, cặp JWT (access 15p, refresh dài hạn) và `hmac_secret`.
    - Xác lập sự đồng thuận cha mẹ theo Điều 20 Nghị định 13/2023/NĐ-CP; bảo vệ khóa bằng DPAPI/AES-256-GCM.
  * **2.1.2. Giao thức 2: Nhịp tim chu kỳ 60 giây & Đồng bộ chính sách**
    - Luồng `ogk-heartbeat` gửi trạng thái, quota đã dùng, `policy_version`.
    - Server đối chiếu phiên bản mới nhất; Agent gọi `GET /policy` khi có luật mới.
    - Ký số $\text{Signature} = \text{HMAC-SHA256}(\texttt{hmac\_secret}, \text{CanonicalJSON}(\text{PolicyBody}))$; cơ chế *Anti-Rollback* chống hạ cấp phiên bản.
  * **2.1.3. Giao thức 3: Đẩy lệnh khẩn cấp qua WebSocket ($< 5\text{ giây}$)**
    - Kết nối thường trực `wss://.../ws/device/{id}`; các lệnh: `LOCK_NOW`, `UNLOCK`, `ADD_TIME`, `WIPE_LOCAL_CACHE`.
    - Độ trễ phản hồi thực tế đạt **1.2s – 3.47s** (đáp ứng tiêu chuẩn $< 5\text{s}$).
  * **2.1.4. Giao thức 4: Vận hành ngoại tuyến & Đồng bộ lô lũy đẳng**
    - Mất mạng: Agent áp dụng chính sách đệm cục bộ trong SQLite WAL, xếp sự kiện vào `offline_events`.
    - Gắn mã duy nhất `idempotency_key` (UUIDv4); khi có mạng đẩy lô tối đa 500 sự kiện, đảm bảo không bao giờ đếm trùng thời gian.
  * **2.1.5. Giao thức 5: Cơ chế chính sách hết hạn khi mất kết nối dài ngày**
    - Phân tích và loại bỏ hai thái cực *Fail-Closed* (tước quyền học tập) và *Fail-Open* (trẻ rút mạng để chơi game).
    - Bảo vệ lựa chọn chế độ *Fail-Safe Giáo dục (`SAFE_EDUCATIONAL`)* sau 7 ngày mất kết nối: duy trì 100% lọc DNS an toàn, mở học tập không giới hạn, trần game mặc định 30–45 phút.
* **2.2. Mô hình Dữ liệu Quan hệ & Thu nhỏ Dữ liệu (NT2)**
  * CSDL máy chủ 12 bảng quan hệ $1\text{ Phụ huynh} : n\text{ Trẻ} : m\text{ Thiết bị}$ (`users`, `children`, `devices`, `enrollment_codes`, `policies`, `events`, `unlock_requests`, `audit_logs` là phần lõi; `reminders`, `tasks`, `notifications`, `password_resets` là phần mở rộng). **[Lấy tên bảng thật từ `backend/app/models.py`; luật miền/ứng dụng hiện nằm trong cột của `policies`, không còn là bảng riêng.]**
  * Máy chủ: 6 router, 41 endpoint (`auth`, `enroll`, `policy`, `telemetry`, `reports`, `features`).
  * Lược đồ sự kiện 7 trường siêu dữ liệu tối thiểu: `ts, device_id, child_id, type, subject, duration_sec, policy_id`.

---

### CHƯƠNG 3. HIỆN THỰC KỸ THUẬT HỆ THỐNG & MẠNG CHUYÊN SÂU (Trang 9 – 13)
* **3.1. Dịch vụ Windows, Cô lập Session 0 & Kênh IPC Cục bộ**
  * Tiến trình `OGKWindowsService` chạy quyền `LocalSystem`, `SCM Recovery` tự khởi động lại sau 5s, chống tắt qua Task Manager thường.
  * Vượt rào cản *Session 0 Isolation*: Dùng `WTSQueryUserToken` + `CreateProcessAsUser` nạp UI vào phiên đồ họa của trẻ.
  * Kênh IPC `127.0.0.1:18153` xác thực mã ngẫu nhiên 256-bit `X-Local-IPC-Token`, kiểm tra header `Host` chống *DNS Rebinding*.
  * Phân quyền thư mục `data/` qua `icacls ACL`: chỉ cho phép `SYSTEM` và `Administrators` toàn quyền.
* **3.2. DNS Proxy Song công UDP/TCP & Kiểm soát Mạng Đa tầng**
  * Lắng nghe đồng thời UDP và TCP cổng 53, ThreadPool trần 32 workers, hàng đợi 512 gói.
  * **Bộ quy tắc 5 tầng ưu tiên:**
    - Tầng 1: Miễn trừ vĩnh viễn (`*.edu.vn`, `111.vn`).
    - Tầng 2: Cưỡng chế SafeSearch VIP (`216.239.38.120`).
    - Tầng 3: Chặn DoH công cộng & trả `NXDOMAIN` cho Canary domain `use-application-dns.net`; bổ sung chặn ở tầng mạng bằng Windows Firewall (NC-10, luật `OGK-DoH-*`).
    - Tầng 4: Danh sách chặn & DNS Sinkhole về `127.0.0.1`.
    - Tầng 5: Chuyển tiếp tên miền hợp lệ tới Upstream DNS (`8.8.8.8`).
  * Mini Block Server tại `127.0.0.1` cổng 80 (HTTP) và 443 (HTTPS, chứng chỉ tự ký) trả trang giải thích tiếng Việt nêu rõ lý do và người đặt luật.
* **3.3. Giám sát Tiến trình, Nhận diện SHA-256 & Neo Đồng hồ Đơn điệu**
  * Trích xuất tệp `.exe`, băm nhị phân `SHA-256` kết hợp bộ đệm RAM theo khóa `(exe_path, mtime, file_size)` chống đổi tên `notepad.exe` thành `game.exe`.
  * `GetLastInputInfo()` phát hiện trạng thái nghỉ (Idle $\ge 5$ phút không tính thời gian).
  * **Kỹ thuật Neo đồng hồ đơn điệu:** Đo độ trễ $\Delta_{\text{drift}} = |(\tau_k - \tau_{k-1}) - (m_k - m_{k-1})|$. Khi lùi giờ $> 90\text{s}$, tự động bù `_clock_tamper_offset_sec`; lưu mốc giờ tin cậy vào bảng `usage_state` mỗi 30s chống thủ thuật lùi giờ rồi reboot.
* **3.4. Bộ Ghi Sự kiện Bất đồng bộ Gom lô SQLite WAL**
  * Lớp `AsyncEventWriter`: Đẩy sự kiện vào hàng đợi RAM phi chặn, luồng nền gom tối đa 200 sự kiện vào 1 giao dịch WAL duy nhất, giảm hơn 98% thao tác ghi đĩa vật lý.

---

### CHƯƠNG 4. AN NINH, MẬT MÃ HỌC & QUYỀN RIÊNG TƯ (Trang 14 – 16)
* **4.1. Mô hình Đe dọa (Threat Modeling) & Giới hạn Trung thực**
  * Ma trận 7 kịch bản đe dọa và biện pháp giảm thiểu đa tầng (Task Manager kill, lùi đồng hồ, đổi tên file, DoH, giả mạo chính sách, MITM, IDOR/CSRF).
  * Thẳng thắn thừa nhận giới hạn: quyền Local Administrator, kết nối qua IP trần, VPN/proxy chỉ được *phát hiện và báo* (NC-9) chứ không chặn tuyệt đối, DoH chỉ giảm thiểu (NC-10), cơ chế *Anti-Stealth* tự dừng khi icon khay bị ẩn.
* **4.2. Mật mã học Ứng dụng trong Hệ thống**
  * Băm mật khẩu bằng `Argon2id` (muối ngẫu nhiên 16 bytes), xác thực hai lớp `2FA TOTP` (RFC 6238).
  * Kênh truyền `TLS 1.2+` với lớp `PinnedHTTPSConnection` ghim dấu vân tay SHA-256 chứng chỉ máy chủ.
  * Bảo vệ khóa cục bộ bằng Windows DPAPI (`CryptProtectData`) hoặc AES-256-GCM.
* **4.2b. Phiên làm việc & Phân quyền (bắt buộc theo F5)**
  * Cookie `HttpOnly`, `SameSite=Lax` (`Secure` khi HTTPS), phiên 12 giờ, đăng xuất hủy phiên phía máy chủ, CSRF cho mọi thao tác ghi, khóa tạm 15 phút sau 5 lần sai, giới hạn tần suất theo IP.
  * Ba vai trò `parent`, `child-view`, `admin`; kiểm tra quyền sở hữu ở tầng truy vấn (chống IDOR); token thiết bị 15 phút + refresh, danh sách thu hồi khi gỡ thiết bị. **[Nêu rõ vai trò `admin` hiện thực ở đâu; nếu chưa có thì ghi trung thực.]**
* **4.3. Kiểm soát Quyền Riêng tư & Bảng PRIVACY.md (NT2, F3)**
  * Bảng đối chiếu 7 trường dữ liệu chuẩn hóa, nguyên tắc thu nhỏ cực hạn (chỉ lưu SLD và tên `.exe`).
  * Tác vụ tự động dọn dẹp sau 90 ngày (`purge_expired_events_90d`).
  * Quyền được lãng quên: Nút *"Xóa toàn bộ dữ liệu của con tôi"* (`wipe_all_activity_data`) làm sạch đồng thời CSDL máy chủ và bộ đệm máy con.

---

### CHƯƠNG 5. THỰC NGHIỆM ĐO ĐẠC, NGHIỆM THU & KỊCH BẢN DEMO (Trang 17 – 19)
* **5.1. Môi trường Kiểm thử & Kết quả 127 Phép thử Tự động**
  * Cấu hình máy chủ (Ryzen 7 8745HS, 16GB RAM) và máy ảo trẻ (VM Windows 11 26H2, 4 vCPU, 4GB RAM).
  * Kết quả chuỗi hồi quy: **[ghi số chạy lại lúc đóng băng mã 12:00 T3 10/11]** gồm test backend, 6 bộ test agent (`test_agent_fixes`, `test_advanced_features`, `test_tester_fixes`, `test_child_view`, `test_dns`, `test_monitor`), e2e agent thật với backend thật (44 kiểm tra) và `eslint`/`vite build`. Số 127/127 cũ không còn đúng sau khi thêm tính năng.
* **5.2. Bảng Số liệu Đo đạc Nghiệm thu Định lượng (F1–F5)**
  * Đặt quota 3 phút: Khóa đúng hạn sau **1 phút 1.63 giây** (thời gian test). **[Cần giải thích: quota 3 phút nhưng khóa sau ~1 phút là gì? Nếu là kịch bản có tăng tốc thì nói rõ; nếu không thì đo lại.]**
  * Khóa ngoài khung giờ lịch tuần $7\times 48$: **2.16 giây** (chuẩn $\le 5\text{s}$).
  * Sai số đếm giờ thực tế: **$\pm 9.5$ giây / giờ** (chuẩn $\le \pm 30\text{s}$).
  * Lùi đồng hồ 3 giờ: Quota giữ nguyên, tự động bù offset độ lệch.
  * Đổi tên `notepad.exe` thành `game.exe`: Vẫn bị chặn chính xác theo mã băm SHA-256.
  * Tỷ lệ chặn DNS: **50 / 50 (100%)**.
  * Dương tính giả tên miền giáo dục: **0 / 20** bị chặn nhầm.
  * SafeSearch VIP: Ánh xạ chuẩn IP `216.239.38.120`.
  * Độ trễ lệnh khẩn WebSocket: **1.20s** (Lock) và **3.47s** (Add time).
  * Hiệu lực chính sách mới: **9.10 giây** (chuẩn $< 60\text{s}$).
  * Bộ nhớ RAM Agent: **12.90 MB** (chuẩn $< 40\text{ MB}$).
  * Độ trễ phân giải DNS nội bộ: Trung vị **1.24 ms**, p95 **41.29 ms**.
* **5.2b. Lưu ý trung thực:** số F1–F5 phải có tệp kết quả đi kèm trong `tools/acceptance/results/` (hiện chỉ có kết quả DNS ngày 03/11); số chưa đo lại thì ghi "chưa đo" thay vì giữ số cũ.
* **5.3. Thống kê Bộ Phân loại 6 Nhóm & Dữ liệu Kiểm thử**
  * Thống kê 234 tên miền theo 6 nhóm (Giáo dục 42, Giải trí 35, Mạng xã hội 31, Game 48, Không phù hợp 52, DoH 26).
  * Kết quả kiểm nghiệm bộ 50 tên miền kiểm thử và 20 tên miền giáo dục.
* **5.4. Mô tả 5 Kịch bản Trình diễn Thực nghiệm (Demo D1–D5)**
  * D1: Đếm ngược minh bạch & Ân hạn lưu bài 60s.
  * D2: Lọc tên miền, SafeSearch VIP & Trang giải thích tiếng Việt.
  * D3: Đối thoại hai chiều Xin - Duyệt giờ qua WebSocket.
  * D4: Chịu lỗi đứt mạng & Chống giả mạo chính sách.
  * D5: Minh bạch kiểm toán hai chiều & Quyền xóa sạch dữ liệu.

---

### CHƯƠNG 6. CÁC ĐIỂM MỚI SO VỚI ĐỀ BÀI (Trang 20 – 21)
> Mục đích: nêu rõ nhóm làm thêm gì ngoài yêu cầu BẮT BUỘC / NÊN CÓ, và mỗi điểm giải quyết vấn đề gì. Mỗi điểm viết 3–5 dòng theo khuôn: *vấn đề, cách làm, giới hạn, bằng chứng (test / ảnh)*. Chỉ ghi điểm có mã và test thật.
* **6.1. Mở rộng quản lý thời gian (đề chỉ ghi "CÓ THÌ TỐT: thưởng giờ")**
  * **NC-7 Nhiệm vụ + thưởng giờ:** trẻ báo "đã xong", phụ huynh duyệt mới cộng phút; chống duyệt hai lần bằng câu lệnh cập nhật có điều kiện.
  * **NC-6 Giờ tập trung:** chặn game / mạng xã hội / giải trí trong một khoảng, vẫn dùng được ứng dụng học tập và danh sách miễn chặn NT6; trẻ không dừng được phiên do phụ huynh đặt.
  * **NC-4 Nhắc nhở và nhắc nghỉ mắt:** phụ huynh và trẻ cùng đặt; nhắc nhở trẻ tự đặt chỉ lưu trên máy (tôn trọng NT2).
  * **NC-1 Mức an toàn khi mất kết nối:** phụ huynh đặt trước số phút giải trí (ngày thường / cuối tuần) áp dụng khi chính sách hết hạn (làm sâu hơn câu hỏi fail-open / fail-closed của đề).
* **6.2. Chống lách luật (đề chỉ yêu cầu xử lý DoH ở mức phân loại)**
  * **NC-10 Chặn DoH/DoT bằng Windows Firewall** (luật `OGK-DoH-*`, gỡ sạch khi dừng agent). Giới hạn: giảm thiểu theo danh sách điểm cuối đã biết.
  * **NC-9 Phát hiện VPN / proxy / đổi DNS:** ba tín hiệu (card ảo + tiến trình VPN, proxy hệ thống / PAC, DNS không còn là 127.0.0.1), báo một lần mỗi lần bật, thông báo cho phụ huynh và cho trẻ biết (NT1). Chỉ báo, không tự gỡ. Giới hạn: theo dấu hiệu đã biết, VPN trong tiện ích trình duyệt không thấy.
* **6.3. Thông báo và hỗ trợ phụ huynh**
  * **NC-5 Chuông thông báo + email:** trẻ xin giờ, báo xong việc, máy mất kết nối, lùi đồng hồ, agent dừng, chính sách hết hạn, phát hiện lách luật; chống lặp 1 lần/giờ cho mỗi loại.
  * **NC-3 Xuất CSV (mở được tiếng Việt trong Excel) và in / lưu PDF** báo cáo.
  * **NC-8 Gợi ý chính sách từ số liệu 7 ngày, không dùng AI;** phụ huynh bấm "Áp dụng" mới đổi và có dòng trong nhật ký kiểm toán.
* **6.4. Bảo mật vượt mức tối thiểu**
  * **NC-2 TOTP có mã QR** (đề chỉ ghi "điểm cộng"); **NC-11a Quên mật khẩu qua Gmail SMTP** (token chỉ lưu băm, dùng một lần, hạn 30 phút, không tin header `Host`/`Origin`, có thư dự phòng khi SMTP lỗi).
  * HTTPS đầy đủ: ghim chứng chỉ SHA-256, TLS ≥ 1.2, ép HTTPS, HSTS (không gửi cho `localhost`), CSP / `X-Frame-Options` / `nosniff` / `no-store`; không tin `X-Forwarded-For` trong nhật ký kiểm toán.
  * Thiết bị bị thu hồi: agent tự nhận biết, ngừng đồng bộ, báo trẻ, ghép đôi lại được; lấy lại kết quả duyệt yêu cầu bị lỡ lúc ngoại tuyến (`GET /device/requests`).
* **6.5. Minh bạch với trẻ làm sâu hơn NT1 / NT4**
  * Hộp thoại giải thích luôn nổi lên trên cùng khi chặn ứng dụng; trang giải thích chặn web chạy cả HTTP và HTTPS; cờ "chế độ thử" hiện rõ để không ai nhầm là lỗi.
* **6.6. Chất lượng kỹ thuật**
  * Tái cấu trúc thành module (08/11), bộ kiểm thử nhiều tầng gồm e2e agent thật + backend thật, công cụ đo nghiệm thu DNS (`tools/acceptance/`), `PRIVACY.md` cập nhật theo các bảng mới.
* **6.7. Bảng tóm tắt "Đề yêu cầu / Nhóm làm thêm / Bằng chứng"** (một bảng 1 trang để giảng viên tra nhanh).
* **6.8. Phần chủ động không làm:** NC-11b (nhiều phụ huynh cho một trẻ) tạm hoãn vì đề ghi 1 phụ huynh : n trẻ : m thiết bị và để tránh làm lệch nguyên tắc ghi nhận đồng ý (Nghị định 13/2023).

---

### CHƯƠNG 7. HẠN CHẾ, HƯỚNG PHÁT TRIỂN & KẾT LUẬN (Trang 22)
* **7.1. Hạn chế Kỹ thuật Trung thực & Hướng Phát triển**
  * Nhận diện hạn chế: Cảnh báo chứng chỉ khi sinkhole trang HTTPS/HSTS, mô hình đơn phụ huynh.
  * Thêm hạn chế: phiên đăng nhập và hàng đợi lệnh nằm trong RAM; chứng chỉ TLS tự ký; trẻ có quyền Administrator vẫn vượt được; VPN / DoH chỉ phát hiện hoặc giảm thiểu.
  * Hướng phát triển: đồng quản trị gia đình (*Co-Parenting*, NC-11b), gói cài đặt `.exe`, lưu phiên trong CSDL, hỗ trợ Linux/macOS. (Phân hệ thưởng giờ làm việc nhà đã làm ở NC-7, không còn là hướng phát triển.)
* **7.2. Kết luận**
  * Khẳng định hoàn thành trọn vẹn đồ án; làm chủ kỹ thuật hệ thống và mạng chuyên sâu trên nền tảng đạo đức minh bạch.
* **7.3. Bảng Phân công Chi tiết & Đóng góp Thành viên** **[Phải khớp `git shortlog -sn` và phần việc thật; xem ghi chú cuối bảng.]**
  * **Hứa Phước Duy (Trưởng nhóm - 33.3%):** Kiến trúc tổng thể, Windows Service, Session 0, DNS Proxy UDP/TCP cổng 53, SafeSearch VIP, SHA-256 cache, neo đồng hồ đơn điệu, Local IPC, SQLite WAL, TLS Pinning.
  * **Huỳnh Hải Đăng (33.3%):** Máy chủ FastAPI, 5 router, 23 API, 2FA TOTP, Argon2id, ký số HMAC-SHA256, WebSocket Manager, CSDL quan hệ 8 bảng, chống IDOR/CSRF, tự dọn 90 ngày.
  * **Trương Lâm Thành Danh (33.3%):** Web Dashboard phụ huynh (React SPA, ma trận lịch tuần $7\times 48$, Mobile-First), Giao diện trẻ (ChildAgent.jsx, vòng SVG đếm ngược) và xây dựng bộ kiểm thử 127 ca tự động.
  * **[Ghi chú đối chiếu]** Bảng trên ghi Thành Danh làm Web Dashboard + giao diện trẻ + 127 test; hiện giao diện được viết lại bởi TV2 và kiểm thử do TV3 đảm nhận. Sửa cho đúng người làm thật trước khi nộp.
