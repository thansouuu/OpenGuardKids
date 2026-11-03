# 📘 TAKE-NOTE KỸ THUẬT CHUYÊN SÂU — PHÂN HỆ `OGK-AGENT` (TRÊN MÁY CỦA TRẺ)

> **Người phụ trách:** Thành viên 1 (Lead / Systems & Networks — Phụ trách `agent/`)  
> **Mục đích tài liệu:** Nắm vững 100% bản chất kỹ thuật, luồng hoạt động từng bước, lý do chọn công nghệ và vị trí từng hàm trong `agent/` để tự tin thuyết trình & trả lời vấn đáp cá nhân với giảng viên.

---

## PHẦN 1: BỨC TRANH TỔNG QUAN & LUỒNG HOẠT ĐỘNG TỪ ĐẦU ĐẾN CUỐI CỦA `OGK-AGENT`

### 1.1. Vai trò của `OGK-Agent` trong hệ thống
Nếu coi toàn bộ dự án **OpenGuard Kids (OGK)** là một gia đình, thì:
- **`frontend/` (Web Dashboard):** Là bảng điều khiển trên điện thoại/máy tính của Bố Mẹ để xem báo cáo và đặt quy tắc.
- **`backend/` (`OGK-Server`):** Là trung tâm lưu trữ, ký số chính sách và chuyển phát thông tin giữa Bố Mẹ và Con.
- **`agent/` (`OGK-Agent`):** Là **"Người bạn đồng hành trực tiếp"** nằm ngay trên máy tính Windows của Con. Mọi quy tắc Bố Mẹ đặt trên Web (như chỉ được chơi game 60 phút, 21h30 đi ngủ, chặn web xấu, ép Google tìm kiếm an toàn) **đều do `agent/` trực tiếp thực thi ở tầng Hệ điều hành và tầng Mạng**.

### 1.2. Tại sao kiến trúc `OGK-Agent` phải tách làm 2 phần nối nhau qua kênh IPC `127.0.0.1`? (Mục 2.2 Đề bài)
Trên hệ điều hành Windows hiện đại, có một rào cản kỹ thuật gọi là **Session 0 Isolation (Cô lập phiên số 0)**:
1. **Phần Dịch vụ nền (`Windows Service` chạy dưới quyền `LocalSystem` ở Session 0):**
   - **Tại sao cần chạy quyền `LocalSystem`?** Vì chỉ quyền hệ thống mới được phép mở **cổng mạng UDP 53** (cổng chuẩn của giao thức DNS), mới có quyền khóa thư mục dữ liệu không cho tài khoản thường của trẻ xóa, và không bị trẻ mở `Task Manager` lên bấm `End Task` dễ dàng.
   - **Điểm yếu của Session 0:** Windows **cấm** mọi chương trình chạy ở Session 0 vẽ cửa sổ hay biểu tượng lên màn hình Desktop của người dùng!
2. **Phần Giao diện Khay hệ thống (`Tray UI` chạy trong `User Session` của trẻ):**
   - Chạy trong phiên màn hình của trẻ để hiển thị biểu tượng khiên bảo vệ ở góc phải dưới màn hình, hiện thông báo đếm ngược `10 - 5 - 1 phút` (`NT1`), hiện nút *"Xin thêm 15 phút"* (`NT3`) và bảng *"Hôm nay em đã dùng gì"* (`NT5`).
3. **Cầu nối giữa 2 phần — Kênh IPC nội bộ (`HTTP 127.0.0.1` có `X-Local-IPC-Token`):**
   - Để `Tray UI` nói chuyện được với `Windows Service`, `Service` mở một máy chủ nội bộ chỉ lắng nghe ở địa chỉ loopback `127.0.0.1` (máy ngoài mạng LAN không bao giờ gọi vào được).
   - **Tại sao phải có `X-Local-IPC-Token`?** Nếu chỉ mở cổng `127.0.0.1` khơi khơi, một phần mềm khác trên máy hoặc trẻ viết 1 lệnh `curl` đơn giản cũng có thể giả danh `Tray UI` gọi vào `Service`. Do đó, lúc khởi chạy, `Service` sinh ra một chuỗi mật khẩu ngẫu nhiên 256-bit (`ipc_token`) và bắt buộc mọi gói tin từ `Tray UI` gửi sang phải đính kèm header `X-Local-IPC-Token` khớp 100% mới xử lý.

### 1.3. Sơ đồ luồng hoạt động tổng thể của 5 phân hệ trong `agent/`

```text
[Máy chủ OGK-Server (FastAPI)]
       ▲                 │
       │ (1) Ghép đôi    │ (2) Tải Policy có chữ ký HMAC-SHA256
       │     Heartbeat   │     & Lệnh khẩn (< 5s: LOCK_NOW, ADD_TIME)
       │     Đẩy lô F3   ▼
┌──────┴──────────────────────────────────────────────────────────────┐
│                 OGK-AGENT ORCHESTRATOR (agent/service.py)           │
│                                                                     │
│  ┌──────────────────────┐         ┌──────────────────────────────┐  │
│  │ 4. sync_client/      │◄───────►│ 3. local_cache/              │  │
│  │ - Ghép đôi 8 ký tự   │         │ - SQLite WAL Mode            │  │
│  │ - TLS 1.2+ Pinning   │         │ - Mã hóa DPAPI / AES-256-GCM │  │
│  │ - Xác thực HMAC      │         │ - Hàng đợi 7 trường F3       │  │
│  └──────────┬───────────┘         └──────────────▲───────────────┘  │
│             │ Cập nhật Luật mới                  │ Ghi sự kiện F3   │
│     ┌───────┴────────┐                   ┌───────┴────────┐         │
│     ▼                ▼                   │                │         │
│  ┌──────────────────────┐         ┌──────┴───────────────────────┐  │
│  │ 1. dns_proxy/        │         │ 2. process_monitor/          │  │
│  │ - Lắng nghe UDP :53  │         │ - Quét tiến trình & Cửa sổ   │  │
│  │ - Miễn trừ NT6       │         │ - Băm file .exe bằng SHA-256 │  │
│  │ - Chặn DoH & Canary  │         │ - Phát hiện nghỉ (Idle 5p)   │  │
│  │ - Ép SafeSearch VIP  │         │ - Lịch tuần 7x48 & Giới nghiêm│ │
│  │ - Web giải thích:8080│         │ - Chống chỉnh lùi giờ (Mono) │  │
│  └──────────────────────┘         └──────────────────────────────┘  │
└──────────────────────────────────────────▲──────────────────────────┘
                                           │ Giao tiếp IPC 127.0.0.1
                                           │ (Có khóa X-Local-IPC-Token)
                                           ▼
                         ┌──────────────────────────────────┐
                         │ 5. tray_ui/ (Phiên của Trẻ)      │
                         │ - Tự dừng nếu bị ẩn (Anti-Stealth)│
                         │ - Cảnh báo 10-5-1p & Ân hạn 60s  │
                         │ - Nút Xin thêm giờ / Báo chặn nhầm│
                         │ - Xem "Hôm nay em đã dùng gì"    │
                         └──────────────────────────────────┘
```

---

## PHẦN 2: GIẢI PHẪU CHI TIẾT 12 KỸ THUẬT CỐT LÕI TRONG `AGENT/`

Dưới đây là toàn bộ các kỹ thuật được áp dụng trong `agent/`, được trình bày theo đúng 4 ý để bạn trả lời thầy: **(1) Hiểu bản chất là gì $\rightarrow$ (2) Tại sao phải dùng $\rightarrow$ (3) Luồng chạy từng bước $\rightarrow$ (4) Nằm ở đâu trong code**.

---

### 🔹 Kỹ thuật 1: DNS Proxy Nội Bộ (UDP Cổng 53) & Chuyển Hướng Trang Giải Thích (`127.0.0.1:8080`)
- **1. Hiểu bản chất kỹ thuật:**
  - Mọi trình duyệt web muốn vào một trang (như `youtube.com` hay `casino-sim-01.example.com`) đều phải thực hiện bước đầu tiên là hỏi **DNS (Domain Name System)** xem tên miền đó có địa chỉ IP là bao nhiêu.
  - **DNS Proxy nội bộ** là kỹ thuật dựng một trạm phân giải DNS nhỏ ngay trên máy của trẻ (`127.0.0.1:53`). Thay vì để máy tính hỏi thẳng DNS của nhà mạng, mọi câu hỏi tên miền đều đi qua trạm kiểm soát của `OGK-Agent` trước.
- **2. Tại sao chọn kỹ thuật này cho đồ án?**
  - **Tuân thủ Danh mục Cấm của thầy:** Đề bài nghiêm cấm bẻ khóa HTTPS (MITM TLS) và nghiêm cấm đọc nội dung trang web (`NT2`). Lọc ở tầng DNS chỉ nhìn thấy **tên miền**, không đụng vào nội dung bên trong gói HTTPS, rất nhẹ (độ trễ $< 5\text{ms}$) và áp dụng được cho mọi trình duyệt trên máy.
  - **Đáp ứng nguyên tắc `NT4` (Chặn giải thích được):** Khi chặn một tên miền, thay vì trả về lỗi mất mạng làm trẻ hoang mang, DNS Proxy trả về địa chỉ IP nội bộ `127.0.0.1` (với bản ghi `A` IPv4) hoặc `::1` (với bản ghi `AAAA` IPv6) kèm thời gian sống ngắn (`TTL = 60 giây`). Khi đó trình duyệt sẽ kết nối vào máy chủ HTTP nội bộ (`127.0.0.1:8080`) của Agent và hiển thị **Trang giải thích tiếng Việt thân thiện** (nói rõ ai đặt luật, thuộc danh mục nào, kèm nút gửi yêu cầu mở khóa).
- **3. Luồng hoạt động từng bước (5 tầng lọc theo thứ tự ưu tiên tuyệt đối):**
  - **Bước 1:** Nhận gói tin UDP DNS từ hệ điều hành, bóc tách lấy tên miền câu hỏi (`qname`) và loại bản ghi (`A`, `AAAA`, `CNAME`).
  - **Bước 2 (Tầng 1 - Miễn trừ vĩnh viễn `NT6`):** Kiểm tra xem tên miền có nằm trong danh sách Giáo dục & Cứu hộ trẻ em (`111.vn`, `*.edu.vn`, `*.gov.vn`, `khanacademy.org`, `scratch.mit.edu`...) không. Nếu có $\rightarrow$ **Cho qua ngay lập tức**, không bao giờ bị chặn dù phụ huynh có lỡ tay cấu hình nhầm!
  - **Bước 3 (Tầng 2 - Chống vượt rào DoH):** Kiểm tra xem có phải tên miền dò DoH (`use-application-dns.net`) hay máy chủ DoH (`dns.google`, `cloudflare-dns.com`) không. Nếu có $\rightarrow$ Chặn ngay để trình duyệt không lách qua cổng 53.
  - **Bước 4 (Tầng 3 - Danh sách Trắng/Đen tùy chỉnh & Danh mục cấm của Phụ huynh):** Kiểm tra tên miền gốc và mọi tên miền con (ví dụ chặn `casino-sim-01.example.com` thì tự động chặn luôn `m.sub.casino-sim-01.example.com`). Nếu bị chặn $\rightarrow$ Trả về IP `127.0.0.1` và ghi sự kiện `blocked_domain`.
  - **Bước 5 (Tầng 4 - Ép SafeSearch VIP):** Nếu là `google.com`, `youtube.com`, `bing.com` và phụ huynh đang bật SafeSearch $\rightarrow$ Trả về IP SafeSearch chuyên dụng.
  - **Bước 6 (Tầng 5 - Chuyển tiếp Upstream):** Nếu hợp lệ hoàn toàn $\rightarrow$ Chuyển gói tin hỏi DNS thật bên ngoài (`1.1.1.1:53`), nhận câu trả lời trả về cho trình duyệt và ghi sự kiện `domain_query`.
- **4. Vị trí trong code:**
  - Bộ máy xét duyệt 5 tầng: Class [`PolicyRuleEngine`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L288-L553), hàm [`evaluate_domain()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L449-L512) trong file [`agent/dns_proxy/rules.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py).
  - Máy chủ bắt gói tin UDP DNS: Class [`DNSProxyServer`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py#L31-L214), hàm [`_handle_query()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py#L105-L185) trong file [`agent/dns_proxy/dns_server.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py).
  - Máy chủ hiển thị Trang giải thích tiếng Việt (`127.0.0.1:8080`): Class [`BlockPageServer`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/block_server.py#L180-L220) trong file [`agent/dns_proxy/block_server.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/block_server.py).

---

### 🔹 Kỹ thuật 2: Ép Buộc Tìm Kiếm An Toàn Ở Tầng DNS (SafeSearch VIP / CNAME Enforcing — Mục F2)
- **1. Hiểu bản chất kỹ thuật:**
  - Các công cụ tìm kiếm lớn (Google, Bing, YouTube) đều vận hành các cổng máy chủ có địa chỉ IP đặc biệt (Virtual IP - VIP):
    - Google SafeSearch VIP (`forcesafesearch.google.com`): `216.239.38.120`
    - YouTube Restricted Mode VIP (`restrict.youtube.com`): `216.239.38.119`
    - Bing Strict SafeSearch VIP (`strict.bing.com`): `204.79.197.220`
  - Khi người dùng truy cập `www.google.com`, nếu DNS trả về địa chỉ IP `216.239.38.120` thay vì IP thường, máy chủ của Google sẽ tự hiểu: *"Mọi tìm kiếm từ kết nối này bắt buộc phải bật bộ lọc SafeSearch nghiêm ngặt và không cho người dùng tự tắt trên giao diện web"*.
- **2. Tại sao chọn kỹ thuật này?**
  - Vì `google.com` và `youtube.com` dùng HTTPS mã hóa, ta không được phép (và không thể) sửa nội dung trang web hay gắn tham số `&safe=active` vào URL. Dùng cơ chế **SafeSearch VIP ở tầng DNS** là phương pháp chuẩn công nghiệp (được Cloudflare Family và OpenDNS sử dụng), vừa hợp pháp, vừa không phá vỡ chứng chỉ bảo mật HTTPS của trình duyệt.
- **3. Vị trí trong code:**
  - Khai báo bảng `SAFESEARCH_VIP_MAP` và kiểm tra trong hàm [`evaluate_domain()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L483-L497) tại [`agent/dns_proxy/rules.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py).

---

### 🔹 Kỹ thuật 3: Chặn DNS-over-HTTPS (DoH Endpoints) & Tên Miền Chim Hoàng Yến (`Canary Domain` — Mục F2)
- **1. Hiểu bản chất kỹ thuật:**
  - **Vấn đề:** Các trình duyệt như Firefox, Chrome, Edge có tính năng **DNS-over-HTTPS (DoH)** — thay vì hỏi DNS qua cổng UDP 53 của hệ điều hành, trình duyệt tự đóng gói câu hỏi DNS vào gói tin HTTPS (cổng 443) gửi thẳng lên máy chủ `dns.google` hoặc `cloudflare-dns.com`. Nếu trẻ bật tính năng này, bộ lọc DNS cổng 53 sẽ bị vô hiệu hóa!
  - **Giải pháp kết hợp 2 tầng:**
    1. **Cơ chế Canary Domain (`use-application-dns.net`):** Theo tiêu chuẩn kỹ thuật của Mozilla Firefox và các trình duyệt, trước khi tự động bật DoH, trình duyệt sẽ hỏi thử tên miền đặc biệt `use-application-dns.net`. Nếu mạng trả về mã lỗi **`NXDOMAIN` (Non-Existent Domain)**, trình duyệt nhận biết máy tính đang có bộ lọc phụ huynh và **tự động tắt DoH, quay về dùng DNS cổng 53**.
    2. **Chặn danh sách máy chủ DoH (`DOH_ENDPOINT_DOMAINS`):** Chặn phân giải hơn 20 tên miền cung cấp dịch vụ DoH phổ biến (`dns.google`, `cloudflare-dns.com`, `dns.quad9.net`, `dns.adguard.com`...).
- **2. Vị trí trong code:**
  - Tập hợp `DOH_CANARY_DOMAINS` và `DOH_ENDPOINT_DOMAINS` trong [`agent/dns_proxy/rules.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L94-L125) và xử lý trả mã `RCODE.NXDOMAIN` tại hàm [`_handle_query()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py#L129-L138) trong [`agent/dns_proxy/dns_server.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py).

---

### 🔹 Kỹ thuật 4: Chuẩn Hóa Tên Miền Cấp Hai (Second-Level Domain - SLD) & Thu Nhỏ Dữ Liệu (`NT2` & `F3`)
- **1. Hiểu bản chất kỹ thuật:**
  - Khi máy tính hoạt động, các truy vấn mạng thường chứa rất nhiều tên miền con chi tiết (ví dụ: `https://video-hcm1-1.xx.fbcdn.net/v/t39...` hoặc `mail.student.hcmus.edu.vn`).
  - Kỹ thuật **SLD Extraction** bóc bỏ toàn bộ giao thức (`https://`), đường dẫn (`/path?query=...`), cổng (`:443`) và các tầng subdomain phụ ở đầu, chỉ giữ lại **tên miền gốc đã đăng ký (Registered Second-Level Domain)**:
    - Nếu đuôi tên miền là 1 tầng thông thường (`.com`, `.net`, `.org`, `.vn`): Giữ lại **2 nhãn cuối** (ví dụ `sub.scratch.mit.edu` $\rightarrow$ `mit.edu`).
    - Nếu đuôi tên miền là đuôi kép quốc gia (`.edu.vn`, `.gov.vn`, `.com.vn`, `.co.uk`): Giữ lại **3 nhãn cuối** (ví dụ `portal.hcmus.edu.vn` $\rightarrow$ `hcmus.edu.vn`).
- **2. Tại sao bắt buộc phải dùng?**
  - Tuân thủ tuyệt đối **Nguyên tắc Đạo đức `NT2` (Thu nhỏ dữ liệu)** và **Mục F3**: Không bao giờ lưu URL đầy đủ hay các subdomain chứa thông tin định danh cá nhân của trẻ vào cơ sở dữ liệu.
- **3. Vị trí trong code:**
  - Hàm [`extract_registered_domain()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L254-L285) trong [`agent/dns_proxy/rules.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py) và hàm [`sanitize_subject()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L443-L454) trong [`agent/local_cache/cache_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py).

---

### 🔹 Kỹ thuật 5: Nhận Diện Ứng Dụng Bằng Mã Băm `SHA-256` Chống Đổi Tên File `.exe` (Mục F2 BẮT BUỘC)
- **1. Hiểu bản chất kỹ thuật:**
  - Mỗi file chương trình (`.exe`) thực chất là một chuỗi hàng triệu byte nhị phân. Thuật toán băm mật mã **`SHA-256`** đọc nội dung nhị phân của file đó và tính ra một **"dấu vân tay số"** gồm đúng 64 ký tự thập lục phân (hex).
  - Đặc tính của `SHA-256`: Dù trẻ có đổi tên file từ `valorant.exe` thành `hoc_tieng_anh.exe` hay `notepad.exe`, hoặc chép file sang thư mục khác, thì nội dung nhị phân bên trong file vẫn không đổi $\rightarrow$ **Dấu vân tay `SHA-256` giữ nguyên 100%!**
- **2. Luồng hoạt động từng bước & Tối ưu hiệu năng:**
  - **Bước 1:** Khi `ProcessTracker` quét thấy một tiến trình đang chạy (qua thư viện `psutil`), nó lấy đường dẫn file thực thi trên ổ cứng (`exe_path`) cùng thời điểm sửa đổi file (`mtime`) và kích thước file (`size`).
  - **Bước 2 (Tối ưu bộ nhớ đệm - Caching):** Việc đọc file vài chục MB để băm `SHA-256` nếu lặp lại mỗi 2 giây sẽ gây tốn CPU. Do đó, Agent kiểm tra trong bộ nhớ đệm `_hash_cache` với khóa `(exe_path, mtime, size)`. Nếu đã băm một lần rồi thì lấy kết quả ra ngay trong $0.001\text{ms}$!
  - **Bước 3:** Nếu là file mới chạy lần đầu, Agent đọc theo từng khối `64KB` (tối đa 50MB đầu) để tính `hashlib.sha256()`.
  - **Bước 4:** So khớp mã `SHA-256` vừa tính với danh sách `sha256_rules` của phụ huynh. Nếu trùng khớp với ứng dụng bị chặn hoặc nhóm Game/Giải trí, dù tên file hiện tại là `notepad.exe` thì Agent vẫn nhận diện đúng tên gốc và chặn/tính giờ chính xác!
- **3. Vị trí trong code:**
  - Hàm [`compute_file_sha256()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/classifier.py#L106-L133) và [`classify_With_details()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/classifier.py#L172-L216) trong [`agent/process_monitor/classifier.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/classifier.py).

---

### 🔹 Kỹ thuật 6: Đo Thời Gian Màn Hình Thực Tế (Foreground + Idle 5 Phút) & Ma Trận Lịch Tuần $7 \times 48$ (Mục F1)
- **1. Hiểu bản chất kỹ thuật:**
  - **Phát hiện trạng thái nghỉ (`Idle Detection`):** Một ứng dụng đang mở trên máy không có nghĩa là trẻ đang ngồi trước màn hình (trẻ có thể để máy đó đi ăn cơm hoặc đọc sách giấy). Agent gọi hàm `GetLastInputInfo` của `user32.dll` (Windows API) để lấy số mili-giây kể từ lần cuối cùng bàn phím hoặc chuột có tín hiệu. Nếu thời gian không tương tác $\ge 300\text{ giây}$ (**5 phút** theo đúng Mục F1) $\rightarrow$ Máy chuyển sang trạng thái `IDLE` và **không trừ thời gian sử dụng của trẻ**.
  - **Xác định cửa sổ đang tương tác (`Foreground Process`) mà không đọc Tiêu đề cửa sổ (`NT2`):** Agent gọi `GetForegroundWindow()` để lấy mã cửa sổ đang hiện trên cùng, sau đó dùng `GetWindowThreadProcessId()` để đổi sang mã tiến trình (`PID`), rồi từ `PID` lấy tên file `.exe`. **Tuyệt đối không gọi hàm đọc tiêu đề cửa sổ (`GetWindowText`)** vì tiêu đề cửa sổ trình duyệt thường chứa tên bài báo/video riêng tư của trẻ (vi phạm `NT2`).
  - **Ma trận lịch tuần $7 \times 48$ (Độ phân giải 30 phút):**
    - Một tuần có 7 ngày (Thứ 2 = `0` đến Chủ Nhật = `6`).
    - Một ngày có 24 giờ, chia theo từng nấc 30 phút sẽ được đúng **$24 \times 2 = 48$ khung giờ (slot)**.
    - Công thức đổi từ giờ:phút hiện tại sang vị trí ô trong mảng 48 phần tử:
      $$\text{slot\_index} = \text{hour} \times 2 + \begin{cases} 1 & \text{nếu } \text{minute} \ge 30 \\ 0 & \text{nếu } \text{minute} < 30 \end{cases}$$
    - Nhờ ma trận $7 \times 48$ gồm các số `1` (Cho phép) và `0` (Khóa), phụ huynh có thể thiết kế lịch sinh hoạt cực kỳ linh hoạt (ví dụ: cấm chơi giờ học sáng 7h30–11h00, mở giờ nghỉ trưa 11h30–13h00, khóa sau 21h30 tối).
  - **Ân hạn 60 giây lưu bài (`Grace Period`):** Khi hết giờ hoặc chạm giờ giới nghiêm, Agent không tắt phụp ứng dụng ngay lập tức mà bật đồng hồ đếm ngược **60 giây ân hạn** kèm thông báo để trẻ kịp bấm `Ctrl + S` lưu bài tập đang làm dở (`NT1` & `F1`).
- **2. Vị trí trong code:**
  - Kiểm tra Idle 5 phút & Foreground PID: Hàm [`get_idle_duration_sec()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L43-L63) và [`get_foreground_pid()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L65-L78) trong [`agent/process_monitor/tracker.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py).
  - Kiểm tra lịch tuần $7 \times 48$ & Giờ giới nghiêm qua đêm: Hàm [`is_slot_allowed()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/models.py#L81-L94) và [`is_in_curfew()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/models.py#L64-L79) trong [`agent/process_monitor/models.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/models.py).
  - Đếm ngược cảnh báo `10-5-1` phút & Ân hạn 60s: Hàm [`update_tick()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/manager.py#L148-L293) trong [`agent/process_monitor/manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/manager.py).

---

### 🔹 Kỹ thuật 7: Chống Chỉnh Lùi Đồng Hồ Hệ Thống (`Anti-Clock Tampering` bằng `Monotonic Clock` — Mục F1)
- **1. Hiểu bản chất kỹ thuật:**
  - Trên máy tính có 2 loại đồng hồ:
    1. **Đồng hồ treo tường (`Wall Clock` — `time.time()`):** Hiển thị ngày giờ hệ thống (ví dụ `20:55`). Người dùng có thể vào Settings của Windows vặn lùi về `17:55` bất cứ lúc nào.
    2. **Đồng hồ đơn điệu phần cứng (`Monotonic Clock` — `time.monotonic()`):** Đếm số giây trôi qua kể từ lúc bật nguồn CPU dựa trên bộ dao động thạch anh của bo mạch chủ. Đồng hồ này **chỉ có tiến lên phía trước**, không một ai hay phần mềm nào chỉnh lùi được!
- **2. Luồng phát hiện và tự động bù giờ khi trẻ gian lận:**
  - Giả sử ở nhịp kiểm tra trước: `Wall = 20:55:00`, `Mono = 1000s`.
  - 5 giây thực tế trôi qua (`Mono_mới = 1005s`, tức $\Delta_{\text{mono}} = +5\text{s}$). Nhưng trẻ vừa vặn lùi đồng hồ Windows 3 tiếng về `17:55:05` ($\Delta_{\text{wall}} = -10795\text{s}$).
  - Agent tính độ chênh lệch giữa 2 đồng hồ:
    $$|\Delta_{\text{wall}} - \Delta_{\text{mono}}| = |-10795 - 5| = 10800\text{ giây} > 90\text{ giây (Ngưỡng cho phép)}$$
  - **Kết luận ngay lập tức:** Đồng hồ hệ thống vừa bị can thiệp!
  - **Cách xử lý của Agent:**
    1. Không bị đánh lừa! Agent lưu độ lệch vào biến `_clock_tamper_offset_sec` (`+10800 giây`) để tính ra **Giờ thực chuẩn (`Trusted Datetime`) = Giờ Windows hiện tại + Độ lệch**. Nhờ vậy, tới đúng 21:00 thực tế máy vẫn khóa giờ giới nghiêm chuẩn xác 100%!
    2. Thời lượng sử dụng trong nhịp đó được tính bằng $\Delta_{\text{mono}}$ (`5 giây`), không bao giờ bị âm hay tăng thêm quota.
    3. Ghi nhận sự kiện cảnh báo can thiệp đồng hồ để báo cho phụ huynh.
- **3. Vị trí trong code:**
  - Hàm [`_check_and_compensate_clock_tampering()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/manager.py#L94-L133) và [`get_trusted_datetime()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/manager.py#L135-L141) trong [`agent/process_monitor/manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/manager.py).

---

### 🔹 Kỹ thuật 8: Kho Dữ Liệu Đệm Ngoại Tuyến `SQLite WAL Mode` & Hàng Đợi 7 Trường `F3` Có `Idempotency Key`
- **1. Hiểu bản chất kỹ thuật:**
  - **Tại sao dùng `SQLite WAL Mode` (`Write-Ahead Logging`)?** Mặc định SQLite khi có 1 luồng đang ghi thì các luồng khác muốn đọc phải đứng chờ (dễ gây nghẽn DNS Proxy). Khi bật `PRAGMA journal_mode=WAL;`, dữ liệu mới ghi được nối thêm vào file nhật ký `.db-wal`, cho phép **nhiều luồng vừa đọc vừa ghi song song cùng lúc** mà không khóa nhau.
  - **Hàng đợi ngoại tuyến (`Offline Event Queue`):** Khi máy tính của trẻ mất kết nối với `OGK-Server` (hoặc Server đang tắt), Agent không làm mất dữ liệu mà xếp toàn bộ sự kiện vào bảng `offline_events` với cờ `synced = 0`.
  - **Khóa chống trùng lặp (`Idempotency Key` — `UUIDv4`):** Mỗi sự kiện ngay lúc sinh ra dưới Agent được gắn một mã định danh duy nhất toàn cầu (ví dụ `550e8400-e29b-41d4-a716-446655440000`). Khi có mạng lại, dù Agent có gửi trùng một lô sự kiện lên Server 2–3 lần do mạng chập chờn, Server kiểm tra `idempotency_key` thấy đã tồn tại thì tự bỏ qua $\rightarrow$ **Đảm bảo tính lũy đẳng (Idempotency), không bao giờ cộng trùng thời gian dùng máy của trẻ**.
- **2. Tuân thủ nghiêm ngặt Lược đồ 7 Trường Mục F3 & Tự động xóa sau 90 ngày:**
  - Mỗi sự kiện lưu trong bảng `offline_events` chỉ có đúng 7 trường dữ liệu nghiệp vụ của mục F3: `(ts, device_id, child_id, type, subject, duration_sec, policy_id)` kèm `idempotency_key`.
  - Hàm `purge_expired_events_90d()` tự động quét xóa mọi bản ghi có `ts < hiện_tại - 90_ngày`, và hàm `wipe_all_activity_data()` xóa sạch tức thì toàn bộ dữ liệu đệm khi phụ huynh bấm nút *"Xóa toàn bộ dữ liệu của con tôi"*.
- **3. Vị trí trong code:**
  - Class [`LocalAgentCache`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L188-L686) trong [`agent/local_cache/cache_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py).

---

### 🔹 Kỹ thuật 9: Mã Hóa Khóa Bí Mật Bằng `Windows DPAPI` / `AES-256-GCM` & Phân Quyền Thư Mục `ACL` (Mục F5)
- **1. Hiểu bản chất kỹ thuật:**
  - Để giao tiếp với Server, Agent cần lưu giữ 3 chìa khóa cực kỳ nhạy cảm trong bảng `device_state`: `access_token`, `refresh_token`, và đặc biệt là `hmac_secret` (khóa dùng để kiểm tra chữ ký chính sách).
  - Nếu lưu chữ thường (plaintext) trong file SQLite, người dùng trên máy có thể mở file `.db` ra đọc trộm `hmac_secret` rồi tự chế ra một chính sách cho chơi game 24/24h!
  - Do đó, Agent bảo vệ bằng **2 lớp khiên**:
    1. **Lớp 1 — Phân quyền thư mục hệ điều hành (`Windows ACL` bằng lệnh `icacls`):** Thư mục chứa file cơ sở dữ liệu được đặt quyền `/grant:r SYSTEM:(OI)(CI)F Administrators:(OI)(CI)F` — chỉ tài khoản Hệ thống và Quản trị viên mới có quyền ghi/xóa; tài khoản người dùng chuẩn (Standard User) của trẻ không thể can thiệp.
    2. **Lớp 2 — Mã hóa dữ liệu tại chỗ (`Encryption at Rest` bằng `DPAPI` hoặc `AES-256-GCM`):**
       - Trên Windows, Agent gọi trực tiếp hàm nhân **`CryptProtectData` (Windows DPAPI)** thông qua `ctypes.windll.crypt32`. Hệ điều hành Windows sẽ dùng khóa chủ của máy tính (Machine/User Master Key) để mã hóa chuỗi token thành chuỗi nhị phân `dpapi:...`. Kể cả khi ai đó rút ổ cứng mang file `.db` sang máy tính khác cũng **không thể giải mã được**!
       - Đồng thời hỗ trợ chuẩn mật mã **`AES-256-GCM`** (khóa 256-bit sinh từ `PBKDF2-HMAC-SHA256` + `Nonce` ngẫu nhiên 12 bytes + `Tag` xác thực toàn vẹn 16 bytes).
- **2. Vị trí trong code:**
  - Class [`LocalSecretProtector`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L75-L154) và hàm [`enforce_directory_acl_windows()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L157-L181) trong [`agent/local_cache/cache_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py).

---

### 🔹 Kỹ thuật 10: Xác Thực Toàn Vẹn Chính Sách Bằng `HMAC-SHA256` & Chống Hạ Cấp Phiên Bản (`Anti-Rollback` — Mục F4)
- **1. Hiểu bản chất kỹ thuật:**
  - **`HMAC-SHA256` (Hash-based Message Authentication Code):** Là kỹ thuật tạo "con dấu niêm phong mật mã" cho gói dữ liệu JSON bằng cách kết hợp nội dung gói chính sách với một khóa bí mật chung (`hmac_secret` — chỉ Server và Agent biết, được trao lúc ghép đôi 8 ký tự).
  - **Tại sao phải chuẩn hóa JSON (`Canonical JSON`: `sort_keys=True, separators=(",", ":")`) trước khi tính HMAC?**
    - Trong JSON, `{"a": 1, "b": 2}` và `{"b": 2, "a": 1}` có ý nghĩa giống hệt nhau nhưng thứ tự chữ cái khác nhau sẽ tạo ra mã băm `SHA-256` khác nhau hoàn toàn. Vì vậy, cả `backend/` và `agent/` đều thống nhất trích xuất đúng 14 trường cấu hình chuẩn (`SIGNABLE_POLICY_KEYS`), sắp xếp tên trường theo thứ tự từ điển A–Z và bỏ hết khoảng trắng thừa trước khi bấm con dấu `HMAC-SHA256`.
- **2. Luồng kiểm tra 2 bước khi Agent nhận chính sách mới từ Server:**
  - **Bước 1 (Chống tấn công hạ cấp — `Anti-Rollback`):** Mỗi lần phụ huynh sửa luật trên Web, Server tự cộng `version` lên 1 (`v1` $\rightarrow$ `v2` $\rightarrow$ `v3`). Nếu kẻ tấn công bắt gói tin cũ `v1` (lúc phụ huynh cho chơi 120 phút) phát lại cho Agent đang ở `v3` (chỉ cho chơi 30 phút), Agent thấy `new_version (1) < current_version (3)` $\rightarrow$ **Từ chối ngay lập tức (`PolicyIntegrityError`)**!
  - **Bước 2 (Kiểm tra con dấu `HMAC-SHA256`):** Agent tự lấy nội dung chính sách nhận được + `hmac_secret` trong két sắt ra tính lại chữ ký, rồi so sánh với `hmac_signature` đính kèm bằng hàm `hmac.compare_digest()` (so sánh thời gian hằng số để chống dò mật khẩu). Nếu ai đó sửa dù chỉ 1 con số trong gói chính sách, chữ ký sẽ lệch ngay và bị Agent bác bỏ!
- **3. Vị trí trong code:**
  - Hàm [`verify_and_apply_policy_bundle()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L316-L428) trong [`agent/sync_client/client.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py) và [`verify_and_apply_signed_policy()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py#L368-L413) trong [`agent/dns_proxy/rules.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/rules.py).

---

### 🔹 Kỹ thuật 11: Ghim Chứng Chỉ Máy Chủ `TLS 1.2+ Certificate Pinning` (Mục 2.3 & F5 BẮT BUỘC)
- **1. Hiểu bản chất kỹ thuật:**
  - Thông thường, khi kết nối HTTPS (`TLS 1.2+`), máy khách tin tưởng bất kỳ chứng chỉ nào nằm trong danh sách Root CA của Windows. Nhưng nếu người dùng có quyền trên máy cài thêm một chứng chỉ Root CA tự tạo (ví dụ của phần mềm Fiddler, Charles Proxy, mitmproxy) vào Windows, họ có thể dựng một máy chủ giả mạo đứng giữa (`Man-in-the-Middle`) để đánh lừa Agent!
  - **Ghim chứng chỉ (`Certificate Pinning`)** khắc phục triệt để điểm yếu này: Agent lưu cứng ("ghim") mã băm `SHA-256` của đúng chứng chỉ thật thuộc về `OGK-Server`.
- **2. Luồng hoạt động từng bước:**
  - Khi thiết lập kết nối TLS 1.2+ tới `OGK-Server`, trước khi gửi bất kỳ dữ liệu hay token nào đi, Agent gọi `ssl_sock.getpeercert(binary_form=True)` để lấy chứng chỉ số X.509 dạng nhị phân (`DER`) của máy chủ đang kết nối.
  - Agent băm `SHA-256` chứng chỉ đó và so sánh với mã `pinned_cert_sha256` đã ghim bằng `hmac.compare_digest()`.
  - Nếu không khớp $\rightarrow$ Cắt đứt kết nối ngay lập tức và báo lỗi `CertificatePinningError`!
- **3. Vị trí trong code:**
  - Hàm [`verify_certificate_pin()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L67-L83) và [`_open_with_cert_pinning()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L161-L185) trong [`agent/sync_client/client.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py).

---

### 🔹 Kỹ thuật 12: Cơ Chế Tự Dừng Chống Chạy Ẩn (`Anti-Stealth Self-Stop`), Chính Sách Hết Hạn $N$ Ngày & Tự Phục Hồi Dịch Vụ (`SCM Recovery`)
- **1. Cơ chế Tự dừng Chống chạy ẩn (`Anti-Stealth` — Mục F5 & NT1 BẮT BUỘC):**
  - Đề bài đặt ra ranh giới đạo đức rất nghiêm: *"Sản phẩm không được có chế độ ẩn. Nếu không thể hiển thị biểu tượng, agent phải tự dừng."*
  - Trong hàm [`TrayUIManager.start_and_enforce_visibility()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/tray_ui/tray_manager.py#L198-L220) và [`OGKAgentOrchestrator.start()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py#L118-L143): Ngay khi Agent khởi động, nó bắt buộc phải bật biểu tượng khay hệ thống và phát thông báo minh bạch cho trẻ biết. Nếu bị truyền tham số `hidden_mode=True` hoặc quá trình hiển thị biểu tượng thất bại, Agent lập tức gọi `self.stop()` tự hủy toàn bộ dịch vụ DNS/Process và ném lỗi `AntiAbuseVisibilityError`.
- **2. Chính sách hết hạn sau $N$ ngày mất kết nối máy chủ (`Fail-Safe Giáo dục` — Mục 2.3 BẮT BUỘC):**
  - Đề bài yêu cầu nhóm tự quyết định `Fail-Open` hay `Fail-Closed` sau $N$ ngày mất kết nối và bảo vệ lựa chọn khi vấn đáp.
  - Trong [`LocalAgentCache.load_cached_policy()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L395-L437), nếu thời gian mất kết nối vượt quá `offline_expiry_days = 7 ngày`, Agent hỗ trợ cả 3 chế độ cấu hình, trong đó mặc định chọn chế độ thông minh **`SAFE_EDUCATIONAL` (Fail-Safe Giáo dục)**:
    - Vẫn giữ nguyên bộ lọc DNS an toàn (`SafeSearch`, chặn web độc hại, miễn trừ giáo dục/cứu hộ `NT6`).
    - Cho phép các ứng dụng Học tập hoạt động không giới hạn để không cản trở việc học của trẻ nếu máy chủ hỏng.
    - Giới hạn thời gian Giải trí/Game ở mức an toàn mặc định (`30 phút` ngày thường, `45 phút` cuối tuần).
- **3. Tự khởi động lại khi bị tắt bất thường (`Windows SCM Recovery` — Mục F5):**
  - Hàm [`configure_scm_recovery_options()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py#L276-L289) trong [`agent/service.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py) thiết lập cấu hình `sc.exe failure OGKAgentService reset= 86400 actions= restart/5000/restart/5000/restart/5000` để Windows Service Control Manager tự động bật lại dịch vụ sau 5 giây nếu tiến trình bị dừng đột ngột.

---

## PHẦN 3: TỔNG HỢP CÂU HỎI & CÂU TRẢ LỜI MẪU KHI THẦY VẤN ĐÁP PHẦN AGENT

### ❓ Câu hỏi 1: *"Làm sao Agent ép được Google và YouTube bật chế độ an toàn trong khi các trang đó dùng HTTPS mã hóa và đề bài cấm can thiệp chứng chỉ TLS (MITM)?"*
- **Trả lời:** Dạ tụi em xử lý ở **tầng phân giải tên miền (DNS)** trước khi kết nối HTTPS được thiết lập ạ. Google và YouTube cung cấp sẵn các máy chủ Virtual IP chuyên dụng là `forcesafesearch.google.com` (`216.239.38.120`) và `restrict.youtube.com` (`216.239.38.119`). Khi trình duyệt hỏi địa chỉ IP của `google.com` hay `youtube.com`, DNS Proxy cổng 53 của em trả về các địa chỉ IP chuyên dụng này. Khi trình duyệt kết nối HTTPS vào IP đó, chính máy chủ của Google/YouTube sẽ tự động kích hoạt chế độ lọc an toàn mà Agent không hề phải giải mã hay đụng chạm vào gói tin HTTPS của người dùng ạ.

### ❓ Câu hỏi 2: *"Nếu đứa trẻ vào cài đặt trình duyệt Firefox/Chrome bật tính năng DNS-over-HTTPS (DoH) thì bộ lọc DNS cổng 53 của em có bị qua mặt không?"*
- **Trả lời:** Dạ tụi em đã chặn đường vòng này bằng 2 lớp trong `dns_proxy/rules.py` ạ:
  1. **Lớp thứ nhất là Canary Domain (`use-application-dns.net`):** Khi trình duyệt khởi động, nó sẽ hỏi tên miền dò đường `use-application-dns.net`. DNS Proxy của em trả về mã lỗi `NXDOMAIN` (Tên miền không tồn tại). Theo chuẩn của Mozilla/trình duyệt, khi nhận tín hiệu này, trình duyệt hiểu rằng máy đang có hệ thống kiểm soát của phụ huynh và tự động tắt DoH, quay về dùng DNS cổng 53 của hệ thống.
  2. **Lớp thứ hai:** Tụi em đưa toàn bộ danh sách hơn 20 máy chủ DoH công cộng (`dns.google`, `cloudflare-dns.com`, `dns.quad9.net`...) vào danh mục chặn tên miền để trình duyệt không thể phân giải địa chỉ của các máy chủ DoH đó.

### ❓ Câu hỏi 3: *"Nếu phụ huynh chặn game `valorant.exe`, đứa trẻ đổi tên file thành `notepad.exe` hoặc `word.exe` thì Agent của em có bị lừa không?"*
- **Trả lời:** Dạ không bị lừa ạ! Trong `process_monitor/classifier.py`, bên cạnh việc kiểm tra tên file `.exe`, tụi em đọc nội dung nhị phân của file thực thi và băm bằng thuật toán **`SHA-256`**. Dù trẻ đổi tên file thành `notepad.exe` nhưng mã băm `SHA-256` 64 ký tự của file vẫn trùng khớp với mã băm của game trong chính sách. Để không làm chậm máy khi băm đi băm lại, tụi em có dùng bộ nhớ đệm (Cache) theo tổ hợp `(đường_dẫn, thời_điểm_sửa_file, kích_thước_file)` nên chỉ cần băm đúng 1 lần đầu tiên khi file khởi chạy thôi ạ.

### ❓ Câu hỏi 4: *"Đứa trẻ thấy sắp tới 21h00 giờ giới nghiêm nên vặn lùi đồng hồ Windows về 18h00 chiều. Agent xử lý thế nào?"*
- **Trả lời:** Dạ trong `process_monitor/manager.py`, tụi em đối chiếu song song 2 đồng hồ: **Đồng hồ hệ thống (`time.time()`)** và **Đồng hồ đơn điệu phần cứng (`time.monotonic()`)** — vốn đếm số giây từ lúc bật CPU và không ai chỉnh lùi được. Ở mỗi nhịp quét, nếu độ chênh lệch giữa bước nhảy của đồng hồ hệ thống và bước nhảy của `monotonic clock` vượt quá 90 giây, Agent phát hiện ngay đồng hồ hệ thống vừa bị chỉnh sửa. Agent lập tức cộng bù độ lệch đó vào `clock_tamper_offset` để luôn giữ được giờ thực chính xác và khóa máy đúng 21h00 thật, đồng thời ghi sự kiện báo cho phụ huynh biết ạ.

### ❓ Câu hỏi 5: *"Tại sao sau $N$ ngày mất kết nối với Server, nhóm lại chọn cơ chế hết hạn chính sách như hiện tại?"*
- **Trả lời:** Dạ trong `local_cache/cache_manager.py`, tụi em thiết kế hỗ trợ cả 3 chế độ (`FAIL_OPEN`, `FAIL_CLOSED`, và `SAFE_EDUCATIONAL`), trong đó mặc định chọn **`SAFE_EDUCATIONAL` (Fail-Safe Giáo dục)** sau 7 ngày mất mạng. Lý do là:
  - Nếu chọn `FAIL_CLOSED` (khóa cứng toàn bộ máy): Khi máy chủ gặp sự cố hoặc nhà mất mạng dài ngày, trẻ sẽ không thể mở máy làm bài tập hay học trực tuyến được.
  - Nếu chọn `FAIL_OPEN` (thả nổi hoàn toàn): Trẻ có thể cố tình chặn kết nối tới Server suốt 7 ngày để được mở khóa chơi game không giới hạn.
  - Vì vậy, chế độ **`SAFE_EDUCATIONAL`** là cân bằng và nhân văn nhất: vẫn duy trì bộ lọc DNS an toàn & miễn trừ giáo dục (`NT6`), cho phép dùng các ứng dụng Học tập bình thường nhưng giới hạn Giải trí ở mức an toàn (30 phút/ngày) cho tới khi kết nối lại với Server ạ.

### ❓ Câu hỏi 6: *"Làm sao đảm bảo trẻ hoặc phần mềm khác không sửa được chính sách lưu dưới máy con?"*
- **Trả lời:** Dạ tụi em bảo vệ bằng 3 lớp:
  1. Thư mục chứa file SQLite được phân quyền `ACL` chỉ cho `SYSTEM` và `Administrators` ghi.
  2. Khóa bí mật `hmac_secret` lưu trong SQLite được mã hóa bằng **Windows DPAPI (`CryptProtectData`) / `AES-256-GCM`**.
  3. Mỗi gói chính sách đều có số phiên bản `version` tăng dần (chống **Rollback Attack** lấy chính sách cũ đè vào) và có chữ ký **`HMAC-SHA256`**. Trước khi áp dụng bất kỳ chính sách nào, Agent đều kiểm tra lại chữ ký `HMAC-SHA256`; nếu nội dung JSON bị sửa dù chỉ 1 ký tự thì chữ ký sẽ sai và bị Agent từ chối ngay ạ.

---

## PHẦN 4: TỪ ĐIỂN GIẢI TRÌNH CÁC THƯ VIỆN & CÔNG CỤ ĐƯỢC THẦY LIỆT KÊ TRONG ĐỀ BÀI (`MoTa_Doan_QLyViecSuDungPCCuaTre.docx`)

> **Cách dùng phần này khi vấn đáp:** Trong bảng Mục 2.2 và các mục F1–F5 của file `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`, thầy có nêu đích danh các thư viện/công cụ bắt buộc của phần Agent (`pywin32`, `win32serviceutil`, `psutil`, `dnslib`, `SQLite WAL`, `SCM Recovery`, `DPAPI`, `AES-GCM`, `ACL`, `HTTP 127.0.0.1 IPC Token`, `TLS 1.2+ Pinning`...). Nếu thầy chỉ vào bất kỳ cái tên nào và hỏi: **"Em biết gì về nó? Nó ứng dụng vào chỗ nào trong dự án và thông qua hàm gì?"**, bạn chỉ cần trả lời đúng theo 3 gạch đầu dòng tương ứng dưới đây:

---

### 🛠️ 1. Thư viện `pywin32` (`win32serviceutil`, `win32service`, `win32event`, `servicemanager`) & Quyền `LocalSystem` (Mục 2.2 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về `pywin32` và `win32serviceutil`?"*:**
  - `pywin32` là bộ thư viện cầu nối cho phép chương trình Python gọi trực tiếp vào các hàm quản trị hệ thống của hệ điều hành Windows (Win32 API).
  - Trong đó, nhánh `win32serviceutil.ServiceFramework` giúp biến một chương trình Python bình thường thành một **Dịch vụ nền chuẩn của Windows (`Windows Service`)** chạy dưới tài khoản đặc quyền cao nhất là **`LocalSystem`** ngay từ khi máy tính vừa bật nguồn (trước cả khi người dùng đăng nhập), không hiện cửa sổ đen `cmd.exe` và tài khoản thường của trẻ không thể bấm tắt trong Task Manager.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm/lớp gì?**
  - **File:** [`agent/service.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py) — Lớp [`OGKWindowsService(win32serviceutil.ServiceFramework)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py#L294-L320).
  - **Các hàm cụ thể được gọi:**
    1. `self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)` trong hàm `__init__()`: Tạo một đối tượng sự kiện hạt nhân Windows (Kernel Event Object) để lắng nghe tín hiệu dừng từ Windows.
    2. `SvcDoRun(self)`: Hàm được Windows tự động gọi khi dịch vụ bắt đầu chạy (`Start Service`). Bên trong hàm này, em ghi nhật ký vào Windows Event Viewer qua `servicemanager.LogMsg(...)`, khởi chạy bộ điều phối `self.orchestrator = OGKAgentOrchestrator(dns_port=53)`, rồi gọi `win32event.WaitForSingleObject(self.hWaitStop, win32event.INFINITE)` để giữ dịch vụ chạy nền liên tục.
    3. `SvcStop(self)`: Hàm được gọi khi Quản trị viên bấm dừng dịch vụ. Nó báo trạng thái `SERVICE_STOP_PENDING` qua `self.ReportServiceStatus(...)`, gọi `self.orchestrator.stop()` để đóng cổng DNS 53 và lưu SQLite an toàn, rồi phát tín hiệu `win32event.SetEvent(self.hWaitStop)`.

---

### 🛠️ 2. Cơ chế `Service Recovery Options` của Windows `SCM (Service Control Manager)` (Mục 2.2 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về Service Recovery Options của SCM và tại sao phải dùng?"*:**
  - `SCM (Service Control Manager)` là trình quản lý toàn bộ các dịch vụ nền của Windows.
  - `Service Recovery Options` là cơ chế tự động phục hồi của SCM: khi một dịch vụ bị lỗi (crash) hoặc bị một tiến trình khác cố tình giết (`kill process`), SCM sẽ phát hiện tiến trình dịch vụ vừa tắt mà không qua lệnh `Stop` hợp lệ và **tự động khởi động lại dịch vụ đó ngay lập tức**.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/service.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py) — Hàm [`configure_scm_recovery_options(service_name="OGKAgentService")`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/service.py#L276-L289).
  - **Cách hoạt động trong hàm:** Khi dịch vụ khởi chạy trong `SvcDoRun()`, hàm này gọi công cụ quản trị dịch vụ của Windows thông qua `subprocess.run(["sc.exe", "failure", "OGKAgentService", "reset=", "86400", "actions=", "restart/5000/restart/5000/restart/5000"])` — cấu hình cho cả 3 lần lỗi liên tiếp (lần 1, lần 2, và các lần sau) đều tự động **`restart` lại dịch vụ sau đúng 5000ms (5 giây)**.

---

### 🛠️ 3. Thư viện `psutil` (`Process and System Utilities`) kết hợp `Win32 User32 API` (Mục 2.2, F1, F2 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về `psutil` và em dùng nó làm gì trong Agent?"*:**
  - `psutil` là thư viện chuyên dùng để truy vấn thông tin tiến trình và tài nguyên hệ thống trên Windows/Linux mà không cần gọi lệnh shell chậm chạp. Nó cho phép liệt kê mọi tiến trình đang chạy, lấy `PID` (Process ID), lấy tên file `.exe`, lấy đường dẫn tuyệt đối của file thực thi trên đĩa cứng và gửi tín hiệu đóng tiến trình.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File 1 — Quét tiến trình & Cửa sổ đang mở:** [`agent/process_monitor/tracker.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py) — Lớp [`ProcessTracker`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L31-L157):
    1. Hàm [`get_active_processes()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L80-L133): Gọi `psutil.process_iter(['pid', 'name', 'exe'])` để lấy danh sách toàn bộ tiến trình đang chạy cùng đường dẫn file `.exe` (`info['exe']`) rồi chuyển đường dẫn đó sang hàm băm `SHA-256` để chống trẻ đổi tên file.
    2. Hàm [`terminate_process(pid)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L135-L156): Khi một ứng dụng nằm trong danh sách cấm hoặc đã hết 60 giây ân hạn lưu bài, hàm này khởi tạo `proc = psutil.Process(pid)`, gọi `proc.terminate()` (đóng nhẹ nhàng trước), chờ `proc.wait(timeout=2)`, nếu ứng dụng cố tình treo không chịu tắt thì gọi `proc.kill()` để kết thúc tiến trình.
  - **File 2 — Kết hợp với `ctypes.windll.user32` để đo thời gian thực (Mục F1 & NT2):**
    - Vì `psutil` chỉ biết tiến trình có đang chạy hay không chứ không biết trẻ có đang ngồi trước máy hay không, nên trong [`tracker.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L43-L78) em kết hợp thêm 2 hàm Win32 API:
      - `ctypes.windll.user32.GetLastInputInfo(...)` trong hàm [`get_idle_duration_sec()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L43-L63): Đo số giây chuột và bàn phím không nhúc nhích; nếu $\ge 300\text{s}$ (5 phút) thì ngưng trừ giờ của trẻ.
      - `GetForegroundWindow()` + `GetWindowThreadProcessId()` trong hàm [`get_foreground_pid()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/process_monitor/tracker.py#L65-L78): Lấy đúng `PID` của cửa sổ đang nằm trên cùng màn hình mà không đọc tiêu đề cửa sổ (`NT2`).

---

### 🛠️ 4. Thư viện `dnslib` & `UDP Socket Cổng 53` (Mục 2.2 & F2 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về `dnslib`? Tại sao không tự cắt chuỗi byte mà dùng `dnslib`?"*:**
  - Giao thức DNS hoạt động trên tầng UDP (cổng 53) sử dụng định dạng gói tin nhị phân nén tên miền rất đặc thù (RFC 1035: gồm Header 12 bytes, phần Question, phần Answer Resource Record, nén con trỏ tên miền...).
  - `dnslib` là thư viện chuyên dụng giúp **giải mã (unpack)** gói tin nhị phân UDP từ trình duyệt gửi tới thành đối tượng `DNSRecord` để đọc tên miền (`qname`) và loại truy vấn (`QTYPE`: `A`, `AAAA`, `CNAME`), đồng thời giúp **đóng gói (pack)** câu trả lời DNS chuẩn RFC (gắn IP `127.0.0.1`, IP SafeSearch `216.239.38.120` hoặc mã lỗi `NXDOMAIN`) thành chuỗi byte gửi trả lại trình duyệt.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/dns_proxy/dns_server.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py) — Lớp [`DNSProxyServer`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py#L31-L214), hàm [`_handle_query(data, client_addr)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/dns_proxy/dns_server.py#L105-L185):
    1. `request = DNSRecord.parse(data)`: Bóc tách gói byte UDP nhận từ `socket.socket(socket.AF_INET, socket.SOCK_DGRAM)` tại `127.0.0.1:53`.
    2. `qname = str(request.q.qname)` và `qtype = QTYPE[request.q.qtype]`: Lấy tên miền trình duyệt đang hỏi và loại bản ghi (`A` hay `AAAA`).
    3. `reply = request.reply()`: Tạo khung gói tin trả lời giữ nguyên mã `Transaction ID` của câu hỏi.
    4. Nếu là tên miền Canary DoH (`use-application-dns.net`): Gán `reply.header.rcode = RCODE.NXDOMAIN`.
    5. Nếu bị chặn hoặc ép SafeSearch: Gọi `reply.add_answer(RR(qname, QTYPE.A, rdata=A(redirect_ip), ttl=60))` (hoặc `AAAA("::1")` cho IPv6), rồi gửi về trình duyệt bằng `self.sock.sendto(reply.pack(), client_addr)`.

---

### 🛠️ 5. Cơ sở dữ liệu `SQLite (WAL Mode)` & Phân quyền `ACL` bằng `icacls` (Mục 2.2, F3, F5 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về SQLite WAL Mode và ACL thư mục? Dùng ở hàm nào?"*:**
  - **`SQLite WAL Mode` (`Write-Ahead Logging`):** Là chế độ ghi nhật ký trước của SQLite. Thay vì khóa toàn bộ file `.db` mỗi khi ghi sự kiện làm các luồng khác bị treo, `WAL` ghi nối tiếp vào file `.db-wal`, cho phép luồng DNS Proxy, luồng Process Monitor và luồng Sync Client đọc/ghi đồng thời cực nhanh.
  - **`ACL (Access Control List)`:** Là danh sách kiểm soát quyền truy cập tệp/thư mục của hệ thống tệp NTFS trên Windows. Đặt ACL chỉ cho phép `SYSTEM` và `Administrators` có quyền ghi (`Full Control`) giúp ngăn tài khoản người dùng chuẩn (`Standard User`) của trẻ tự ý mở hoặc xóa file cơ sở dữ liệu cấu hình.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/local_cache/cache_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py):
    1. Bật `WAL Mode`: Trong hàm [`LocalAgentCache._connect()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L224-L234), ngay khi mở kết nối `sqlite3.connect(self.db_path)`, em gọi `conn.execute("PRAGMA journal_mode=WAL;")` và `conn.execute("PRAGMA foreign_keys=ON;")`.
    2. Đặt `ACL` thư mục: Trong hàm [`enforce_directory_acl_windows(dir_path)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L157-L181) (được gọi ngay lúc khởi tạo `OGKAgentOrchestrator` trong `service.py`), em thực thi lệnh `icacls <dir_path> /grant:r SYSTEM:(OI)(CI)F Administrators:(OI)(CI)F`.

---

### 🛠️ 6. Mã hóa `Windows DPAPI` (`CryptProtectData`) & `AES-256-GCM` (Mục F5 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em biết gì về DPAPI và AES-GCM? Tại sao đề bài yêu cầu dùng chúng?"*:**
  - **`Windows DPAPI (Data Protection API)`:** Là dịch vụ mật mã tích hợp sẵn trong nhân Windows (`crypt32.dll`). Khi gọi `CryptProtectData`, Windows tự động dùng khóa chủ của máy tính (gắn chặt với phần cứng và hệ điều hành của riêng máy đó) để mã hóa dữ liệu mà lập trình viên **không cần lưu khóa giải mã (key) ở bất kỳ đâu trong code**.
  - **`AES-256-GCM (Galois/Counter Mode)`:** Là thuật toán mã hóa đối xứng xác thực hiện đại (chuẩn NIST). Nó không chỉ mã hóa dữ liệu bằng khóa 256-bit và số ngẫu nhiên `Nonce (12 bytes)` mà còn sinh ra một **Thẻ xác thực (`Authentication Tag` 16 bytes)** — nếu ai đó sửa đổi 1 bit trong bản mã trên đĩa, quá trình giải mã sẽ phát hiện và báo lỗi ngay.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/local_cache/cache_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py) — Lớp [`LocalSecretProtector`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L75-L154):
    - Hàm [`encrypt(plaintext)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L106-L128) và [`decrypt(token)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L130-L154): Được gọi bên trong hàm [`save_device_credentials()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L299-L342) và [`load_device_credentials()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/local_cache/cache_manager.py#L344-L359) để mã hóa 4 trường nhạy cảm (`access_token`, `refresh_token`, `hmac_secret`, `child_view_token`) trước khi lưu vào bảng `device_state` của SQLite.

---

### 🛠️ 7. Giao tiếp liên tiến trình `HTTP 127.0.0.1 IPC` có `Token cục bộ` (Mục 2.2 Đề bài)
- **🗣️ Nếu thầy hỏi *"Trong Mục 2.2 thầy có ghi Tray UI giao tiếp với Service qua Named Pipe hoặc HTTP 127.0.0.1 có token cục bộ. Em chọn cách nào và cài đặt ở hàm nào?"*:**
  - Em chọn phương án **`HTTP 127.0.0.1` có Token cục bộ (`X-Local-IPC-Token`)** vì tính ổn định cao, dễ đóng gói dữ liệu JSON và kiểm soát lỗi rõ ràng.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/tray_ui/tray_manager.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/tray_ui/tray_manager.py):
    1. Phía Service: Lớp [`LocalIPCServer`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/tray_ui/tray_manager.py#L39-L134) mở `HTTPServer(("127.0.0.1", port), _IPCHandler)`. Mọi request gọi vào các đường dẫn `/ipc/status` (lấy thời gian còn lại), `/ipc/my-day` (xem báo cáo *"Hôm nay em đã dùng gì"*), và `/ipc/request` (trẻ gửi yêu cầu xin thêm giờ `NT3`) đều phải đi qua hàm [`_check_auth()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/tray_ui/tray_manager.py#L69-L74) kiểm tra `hmac.compare_digest(client_token, parent_server.ipc_token)`. Nếu thiếu hoặc sai token sẽ bị trả về lỗi `401 Unauthorized` ngay.
    2. Phía Tray UI: Lớp [`LocalIPCClient`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/tray_ui/tray_manager.py#L136-L171) gọi sang Service thông qua hàm `_call()` luôn đính kèm header `"X-Local-IPC-Token": self.ipc_token`.

---

### 🛠️ 8. Giao thức `TLS 1.2+` kèm `Certificate Pinning` & Chữ ký `HMAC-SHA256` (Mục 2.3, F4, F5 Đề bài)
- **🗣️ Nếu thầy hỏi *"Em cài đặt TLS 1.2+, Certificate Pinning và HMAC-SHA256 bằng thư viện gì và ở hàm nào?"*:**
  - Em sử dụng các thư viện chuẩn mật mã của Python là `ssl`, `hashlib` và `hmac`.
- **🎯 Ứng dụng vào chỗ nào trong dự án & Thông qua hàm gì?**
  - **File:** [`agent/sync_client/client.py`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py):
    1. **Ép tối thiểu `TLS 1.2+`:** Hàm [`build_tls12_ssl_context()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L85-L97) khởi tạo `ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)` và gán cứng `ctx.minimum_version = ssl.TLSVersion.TLSv1_2` (chặn toàn bộ SSLv3, TLS 1.0, TLS 1.1 cũ yếu).
    2. **Ghim chứng chỉ (`Certificate Pinning`):** Hàm [`verify_certificate_pin(der_cert_bytes, expected_sha256_pin)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L67-L82) và [`_open_with_cert_pinning()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L161-L185) lấy chứng chỉ máy chủ bằng `ssl_sock.getpeercert(binary_form=True)`, băm `hashlib.sha256(der_cert_bytes).hexdigest()` và đối chiếu với mã băm đã ghim.
    3. **Xác thực chữ ký chính sách `HMAC-SHA256`:** Hàm [`compute_policy_hmac(policy_payload, hmac_secret)`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L303-L314) chuẩn hóa JSON (`json.dumps(..., sort_keys=True, separators=(",", ":"))`) rồi gọi `hmac.new(secret.encode(), canonical_bytes, hashlib.sha256).hexdigest()`, và kiểm tra trong hàm [`verify_and_apply_policy_bundle()`](file:///e:/gi%C3%A1o%20tr%C3%ACnh/M%E1%BA%A1ng%20m%C3%A1y%20t%C3%ADnh/OpenGuardKids/agent/sync_client/client.py#L316-L428).

