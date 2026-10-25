# 🎨 OpenGuard Kids – Đặc Tả Giao Diện Web Dashboard (Phụ Huynh & Trẻ Em)

> **Phụ trách:** Thành viên 3 (Frontend Developer)  
> **Công nghệ:** React + Vite + TailwindCSS (hoặc Jinja2 + HTMX nhẹ), Chart.js / Recharts, Lucide Icons  
> **Yêu cầu đa thiết bị (Mục 2.2):** Giao diện bắt buộc phải **Responsive** (dùng tốt trên cả trình duyệt máy tính và **trình duyệt điện thoại của phụ huynh**).  
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx` (Nguyên tắc NT1–NT6, Mục 2, F1, F2, F3, F4, F5).

---

## ⚠️ 1. Quy Tắc Đạo Đức & Kỹ Thuật Bắt Buộc Trên Giao Diện (Tránh Mất Điểm)

1. **Nguyên tắc NT2 (Tối thiểu dữ liệu - KHÔNG hiển thị tiêu đề cửa sổ & URL đầy đủ):**
   - Trên mọi bảng biểu và biểu đồ, chỉ hiển thị **tên ứng dụng (`.exe`)** và **tên miền cấp hai** (VD: `facebook.com`, `hcmus.edu.vn`).
   - **Tuyệt đối không thiết kế cột "Tiêu đề cửa sổ (Window Title)" hay "Đường dẫn URL đầy đủ"**.
2. **Nguyên tắc NT5 & Mục F3, F4 (Minh bạch hai chiều - Có giao diện dành riêng cho Trẻ):**
   - Ngoài Dashboard cho Phụ huynh, bắt buộc phải có màn hình **"Hôm nay em đã dùng gì" (`/child-view`)** hiển thị cùng bộ dữ liệu báo cáo bằng ngôn ngữ đơn giản, thân thiện kèm **Nhật ký thay đổi luật của phụ huynh (Audit Log)**.
3. **Quy định dữ liệu mẫu (Mục F2 & Phụ lục):**
   - Trong toàn bộ Mock Data và ảnh chụp báo cáo: **Tuyệt đối không dùng tên miền người lớn thật**. Chỉ dùng các tên miền mô phỏng trung tính như `adult-sim-01.example.com`, `unsafe-content-01.test`.

---

## 📱 2. Danh Sách Các Màn Hình Cần Xây Dựng

### Màn hình 1: Xác Thực Phụ Huynh (`/login`, `/register` - Mục F5)
- **Form Đăng ký:** Kiểm tra mật khẩu tối thiểu **10 ký tự** ngay trên giao diện (Client-side validation).
- **Form Đăng nhập:**
  - Hiển thị thông báo rõ ràng nếu nhập sai quá 5 lần bị khóa tạm **15 phút** (F5).
  - Ô nhập mã **TOTP 6 số (2FA)** tùy chọn (điểm cộng mục F5).
  - Hỗ trợ Cookie phiên làm việc (`withCredentials: true`) và gửi kèm `X-CSRF-Token` cho các thao tác ghi (`POST`, `PUT`, `DELETE`).

---

### Màn hình 2: Tổng Quan Gia Đình & Lệnh Khẩn Cấp (`/dashboard` - Mục F1, F3, F4, NT3)
- **Bộ chuyển đổi Hồ sơ Con & Thiết bị (Mô hình $1 \text{ Phụ huynh} : n \text{ Trẻ} : m \text{ Thiết bị}$ - Mục F4):**
  - Dropdown/Tabs chọn bé (VD: `Bé An - 10 tuổi`, `Bé Bình - 14 tuổi`) và danh sách các máy tính của bé kèm trạng thái 🟢 Online / 🔴 Offline, phiên bản chính sách hiện tại (`Policy v3`).
- **Cụm Nút Lệnh Khẩn Cấp Qua WebSocket (Hiệu lực $< 5$ giây - Mục 2.3 & F4 BẮT BUỘC):**
  - **[🔒 Khóa máy ngay]** · **[🔓 Mở khóa]** · **[⏱️ Cộng thêm +15 phút]**.
- **Thanh Tiến Độ Ngân Sách Thời Gian Theo Nhóm (Mục F1):**
  - Hạn mức hôm nay (tự động nhận diện Ngày thường hay Cuối tuần): Đã dùng **45 / 60 phút** Giải trí.
  - Bộ đếm độc lập: Thời gian Học tập hôm nay (**130 phút** – Không giới hạn).
- **Hộp Thư Tiếng Nói Của Trẻ (Nguyên tắc NT3 & F3 BẮT BUỘC):**
  - Hiển thị nổi bật các yêu cầu `unlock_request` đang chờ duyệt:
    - *Xin thêm giờ:* *"Con xin thêm 15 phút để hoàn thành bài tập nhóm môn MMT"*.
    - *Báo chặn nhầm:* *"Con nghĩ trang `scratch.mit.edu` bị chặn nhầm"*.
  - Nút thao tác nhanh: **[✅ Duyệt ngay]** / **[❌ Từ chối]** kèm ô nhập lời nhắn phản hồi gửi về máy con.

---

### Màn hình 3: Báo Cáo Hoạt Động & Quyền Riêng Tư (`/reports` - Mục F3 BẮT BUỘC)
Tuân thủ đúng danh mục báo cáo bắt buộc của mục F3:
1. **Biểu đồ thời lượng sử dụng theo Ngày và theo Tuần (Bar/Line Chart):**
   - Cho phép chuyển đổi tab **[Theo Ngày]** và **[Theo Tuần]**, phân tách màu giữa Học tập và Giải trí.
2. **Bảng / Biểu đồ Top 10 Ứng Dụng sử dụng nhiều nhất (`Top 10 Apps`):**
   - Chỉ hiển thị tên tiến trình (`.exe`), nhóm phân loại và số phút sử dụng (không hiển thị `window_title`).
3. **Bảng / Biểu đồ Top 10 Tên Miền truy cập nhiều nhất (`Top 10 Domains`):**
   - Chỉ hiển thị tên miền cấp hai (VD: `hcmus.edu.vn`, `google.com`, `youtube.com`).
4. **Thống kê Số Lần Bị Chặn & Lịch sử sự kiện (`events`):**
   - Tổng số lần chặn ứng dụng (`blocked_app`) và chặn tên miền (`blocked_domain`), lọc theo 9 loại sự kiện chuẩn F3 (`app_start`, `app_stop`, `domain_query`, `blocked_app`, `blocked_domain`, `quota_warning`, `locked`, `unlock_request`, `override_granted`).
5. **Khu vực Quyền Riêng Tư & Xóa Dữ Liệu (Mục F3 BẮT BUỘC):**
   - Hiển thị thông tin: *"Dữ liệu hoạt động tự động xóa sau 90 ngày"*.
   - Nút màu đỏ nổi bật: **[🗑️ Xóa toàn bộ dữ liệu của con tôi]** (Có hộp thoại xác nhận; khi bấm sẽ gọi API xóa đồng thời trên Server và trong bộ đệm SQLite của Agent).

---

### Màn hình 4: Cấu Hình Chính Sách, Lịch Tuần $7 \times 48$ & Bộ Lọc (`/policies` - Mục F1, F2, F4)
1. **Hạn mức Ngày Thường & Cuối Tuần (Mục F1 BẮT BUỘC):**
   - Thanh trượt / Ô nhập riêng cho **Ngày thường (Thứ 2 – Thứ 6)** (VD: `60 phút`) và **Cuối tuần (Thứ 7 – Chủ nhật)** (VD: `120 phút`).
   - Ngân sách riêng theo nhóm ứng dụng (VD: Học tập `Không giới hạn`, Trò chơi `45 phút`).
2. **Ma Trận Lịch Tuần $7 \times 48$ Độ Phân Giải 30 Phút (Mục F1 BẮT BUỘC):**
   - Bảng lưới gồm **7 hàng** (Thứ Hai $\rightarrow$ Chủ Nhật) $\times$ **48 cột** (mỗi cột là 30 phút từ `00:00` đến `24:00`).
   - Phụ huynh có thể click hoặc kéo chuột để tô màu: 🟩 **Cho phép dùng máy** / 🟥 **Khóa máy (Giờ giới nghiêm/Giờ ngủ)**.
3. **Lọc Website Theo 6 Nhóm Chuẩn & SafeSearch (Mục F2 BẮT BUỘC):**
   - Nút chọn nhanh Preset: **[👶 Áp dụng chính sách mặc định cho trẻ 6–11 tuổi]**.
   - Công tắc bật/tắt cho **6 nhóm phân loại chuẩn F2**:
     1. 📚 **Giáo dục (`education`)** – *Mặc định Cho phép*
     2. 🎨 **Giải trí phù hợp lứa tuổi (`entertainment`)** – *Mặc định Cho phép*
     3. 💬 **Mạng xã hội (`social`)** – *Mặc định Chặn với nhóm 6–11 tuổi*
     4. 🎮 **Trò chơi trực tuyến (`games`)** – *Mặc định Chặn / Giới hạn giờ*
     5. 🚫 **Không phù hợp lứa tuổi & Cờ bạc (`inappropriate`)** – *Mặc định Chặn*
     6. ❓ **Chưa phân loại (`unclassified`)** – *Cho phép / Cảnh báo*
   - Công tắc **[🔍 Cưỡng chế SafeSearch (Google, YouTube, Bing, DuckDuckGo)]** và **[🛡️ Chặn vượt rào DNS-over-HTTPS (DoH)]**.
   - Banner cố định (NT6): *"Danh sách miễn chặn vĩnh viễn: Cổng thông tin trường học (`*.edu.vn`), Tổng đài quốc gia bảo vệ trẻ em (`111.vn`), dịch vụ cứu hộ khẩn cấp luôn được phép truy cập"*.
4. **Kiểm Soát Ứng Dụng Kèm Mã Băm SHA-256 (Mục F2 BẮT BUỘC):**
   - Bảng danh sách ứng dụng Cho phép / Chặn gồm: **Tên tiến trình (`.exe`)**, **Mã băm SHA-256** (để chống trẻ đổi tên `notepad.exe` thành `game.exe`), **Nhóm phân loại**, và trạng thái **Cho phép / Chặn**.

---

### Màn hình 5: Ghép Đôi Thiết Bị Mới Bằng Mã 8 Ký Tự (`/enroll` - Mục 2.3)
- Checkbox bắt buộc: *"Tôi là phụ huynh/người giám hộ hợp pháp và đồng ý thiết lập công cụ đồng hành trên máy tính của con (theo Nghị định 13/2023/NĐ-CP)"*.
- Nút **[Tạo mã ghép đôi 8 ký tự]** $\rightarrow$ Hiển thị mã 8 ký tự to rõ (VD: `O G K 8 - 2 4 9 A`) kèm đồng hồ đếm ngược **10:00 phút**.

---

### Màn hình 6: Góc Minh Bạch Của Con – "Hôm Nay Em Đã Dùng Gì" (`/child-view` - Nguyên tắc NT5, F3, F4 BẮT BUỘC)
> Đây là màn hình ăn điểm tuyệt đối về triết lý thiết kế (NT5). Sử dụng tông màu tươi sáng, ngôn ngữ khích lệ, biểu tượng trực quan:
1. **Thẻ "Hôm nay em đã dùng gì":**
   - Hiển thị số phút em đã học tập 📚, số phút giải trí 🎮 còn lại, cùng biểu đồ Top ứng dụng và trang web hôm nay (dùng chung API với phụ huynh nhưng trình bày thân thiện với trẻ em).
2. **Bảng "Nhật ký thay đổi quy tắc của Bố Mẹ" (Audit Log Viewer - NT5 & F4 BẮT BUỘC):**
   - Hiển thị rõ ràng mọi thay đổi luật từ bảng `audit_logs`:
     - **Ai thay đổi** (VD: `Mẹ Mai`) · **Lúc nào** (`18:30 23/10/2026`) · **Từ IP nào** (`192.168.1.15`) · **Nội dung thay đổi** (VD: *Hạn mức cuối tuần: `90 phút` $\rightarrow$ `120 phút`*).
3. **Trạng thái các lời nhắn của em (NT3):**
   - Hiển thị các yêu cầu xin thêm giờ / mở web mà em đã gửi và phản hồi của bố mẹ (`Đang chờ` / `Đã đồng ý` / `Từ chối kèm lời nhắn`).

---

## 📦 3. Bộ Dữ Liệu Mẫu Chuẩn Quy Tắc (`src/mockData.js`)

Bạn có thể copy trực tiếp file này vào `src/mockData.js` để dựng toàn bộ 6 màn hình ngay lập tức (đã chuẩn hóa 100% theo NT2, F1, F2, F3, F4):

```javascript
// src/mockData.js - Tuân thủ tuyệt đối NT1-NT6 & Đặc tả F1-F5
export const mockAppState = {
  parent: {
    id: 1,
    fullName: "Nguyễn Thị Mai",
    email: "mai.nguyen@example.com",
    role: "parent"
  },
  children: [
    {
      id: 1,
      childName: "Bé An",
      birthYear: 2016,
      ageGroup: "6-11",
      devices: [
        {
          deviceId: "dev_pc_phonghoc",
          deviceName: "PC-PhongHoc",
          isOnline: true,
          lastHeartbeatAt: "Vừa xong (15 giây trước)",
          policyVersionAck: 3
        }
      ],
      quotaToday: {
        isWeekend: false,
        dailyLimitMinutes: 60,
        extraGrantedMinutes: 15,
        entertainmentUsedMinutes: 45,
        studyUsedMinutes: 130,
        gracePeriodSeconds: 60
      }
    }
  ],
  // Gói chính sách chuẩn F1, F2, F4 (có version + chữ ký HMAC-SHA256)
  activePolicy: {
    policyId: "pol_child1_v3",
    version: 3,
    hmacSignature: "a8f5f167f44f4964e6c998dee827110c92b8b729992211e5d9a1c320f9e210ab",
    weekdayLimitMinutes: 60,
    weekendLimitMinutes: 120,
    curfewEnabled: true,
    curfewStart: "22:00",
    curfewEnd: "06:00",
    // Ma trận 7 ngày x 48 khung 30 phút (true = Cho phép, false = Khóa)
    weeklySchedule7x48: Array.from({ length: 7 }, () =>
      Array.from({ length: 48 }, (_, slot) => slot >= 12 && slot < 44) // Cho phép từ 06:00 (slot 12) đến 22:00 (slot 44)
    ),
    safesearchEnabled: true,
    webCategories: {
      education: { name: "Giáo dục & Học tập", blocked: false },
      entertainment: { name: "Giải trí phù hợp lứa tuổi", blocked: false },
      social: { name: "Mạng xã hội & Video ngắn", blocked: true },
      games: { name: "Trò chơi trực tuyến", blocked: true },
      inappropriate: { name: "Nội dung không phù hợp lứa tuổi", blocked: true },
      doh: { name: "Điểm cuối DNS-over-HTTPS (Chống vượt rào)", blocked: true }
    },
    // F2 BẮT BUỘC: Kiểm soát ứng dụng theo tên tiến trình kèm mã băm SHA-256
    appRules: [
      {
        processName: "notepad.exe",
        sha256: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        category: "STUDY",
        action: "ALLOW"
      },
      {
        processName: "valorant.exe",
        sha256: "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4",
        category: "GAMES",
        action: "TIME_LIMIT"
      },
      {
        processName: "restricted-game-sim.exe",
        sha256: "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae",
        category: "INAPPROPRIATE",
        action: "BLOCK"
      }
    ]
  },
  // Thống kê chuẩn mục F3 (TUYỆT ĐỐI KHÔNG CÓ WINDOW_TITLE HAY FULL URL THEO NT2)
  reports: {
    dailySeries: [
      { day: "T2", studyMin: 95, entertainmentMin: 50 },
      { day: "T3", studyMin: 110, entertainmentMin: 45 },
      { day: "T4", studyMin: 80, entertainmentMin: 60 },
      { day: "T5", studyMin: 120, entertainmentMin: 40 },
      { day: "T6", studyMin: 130, entertainmentMin: 45 },
      { day: "T7", studyMin: 60, entertainmentMin: 95 },
      { day: "CN", studyMin: 75, entertainmentMin: 100 }
    ],
    top10Apps: [
      { subject: "winword.exe", category: "STUDY", durationMinutes: 75 },
      { subject: "code.exe", category: "STUDY", durationMinutes: 55 },
      { subject: "valorant.exe", category: "ENTERTAINMENT", durationMinutes: 45 },
      { subject: "chrome.exe", category: "STUDY", durationMinutes: 35 },
      { subject: "geogebra.exe", category: "STUDY", durationMinutes: 25 },
      { subject: "zoom.exe", category: "STUDY", durationMinutes: 20 },
      { subject: "spotify.exe", category: "ENTERTAINMENT", durationMinutes: 15 },
      { subject: "notepad.exe", category: "STUDY", durationMinutes: 12 },
      { subject: "calc.exe", category: "STUDY", durationMinutes: 8 },
      { subject: "mspaint.exe", category: "ENTERTAINMENT", durationMinutes: 5 }
    ],
    top10Domains: [
      { subject: "hcmus.edu.vn", category: "education", queries: 42, status: "WHITELIST" },
      { subject: "khanacademy.org", category: "education", queries: 31, status: "ALLOW" },
      { subject: "google.com", category: "education", queries: 28, status: "SAFESEARCH" },
      { subject: "youtube.com", category: "entertainment", queries: 19, status: "SAFESEARCH" },
      { subject: "wikipedia.org", category: "education", queries: 15, status: "ALLOW" },
      { subject: "scratch.mit.edu", category: "education", queries: 14, status: "ALLOW" },
      { subject: "pbskids.org", category: "entertainment", queries: 11, status: "ALLOW" },
      { subject: "chinhphu.vn", category: "education", queries: 6, status: "WHITELIST" },
      { subject: "tiktok.com", category: "social", queries: 4, status: "BLOCKED" },
      { subject: "example.com", category: "inappropriate", queries: 2, status: "BLOCKED" }
    ],
    blockedSummary: {
      blockedDomainsCount: 6,
      blockedAppsCount: 1
    },
    // Lược đồ sự kiện 7 trường chuẩn F3
    recentEventsF3: [
      { ts: 1792754380, device_id: "dev_pc_phonghoc", child_id: 1, type: "blocked_domain", subject: "example.com", duration_sec: 0, policy_id: "pol_child1_v3" },
      { ts: 1792754100, device_id: "dev_pc_phonghoc", child_id: 1, type: "domain_query", subject: "hcmus.edu.vn", duration_sec: 0, policy_id: "pol_child1_v3" },
      { ts: 1792753800, device_id: "dev_pc_phonghoc", child_id: 1, type: "quota_warning", subject: "remaining_10m", duration_sec: 600, policy_id: "pol_child1_v3" },
      { ts: 1792753500, device_id: "dev_pc_phonghoc", child_id: 1, type: "unlock_request", subject: "request_15m", duration_sec: 0, policy_id: "pol_child1_v3" },
      { ts: 1792753560, device_id: "dev_pc_phonghoc", child_id: 1, type: "override_granted", subject: "+15m", duration_sec: 900, policy_id: "pol_child1_v3" }
    ]
  },
  // Yêu cầu của trẻ (NT3)
  unlockRequests: [
    {
      id: 101,
      deviceId: "dev_pc_phonghoc",
      requestType: "TIME_EXTENSION",
      subject: "15 phút",
      reason: "Con cần thêm 15 phút để nộp xong bài tập trên Google Classroom",
      status: "PENDING",
      createdAt: "5 phút trước"
    },
    {
      id: 102,
      deviceId: "dev_pc_phonghoc",
      requestType: "UNBLOCK_DOMAIN",
      subject: "scratch.mit.edu",
      reason: "Con nghĩ trang học lập trình Scratch này bị chặn nhầm ạ",
      status: "APPROVED",
      parentResponseNote: "Mẹ đã mở lại cho con học nhé!",
      createdAt: "Hôm qua"
    }
  ],
  // Nhật ký kiểm toán mọi thay đổi luật (Mục F4 & NT5 BẮT BUỘC - Trẻ được quyền xem)
  auditLogs: [
    {
      id: 501,
      actorName: "Mẹ Mai",
      ipAddress: "192.168.1.15",
      action: "Cập nhật hạn mức cuối tuần",
      oldValue: "90 phút/ngày",
      newValue: "120 phút/ngày",
      timestamp: "2026-10-23 18:10:00"
    },
    {
      id: 500,
      actorName: "Mẹ Mai",
      ipAddress: "192.168.1.15",
      action: "Duyệt yêu cầu thêm giờ (NT3)",
      oldValue: "Hạn mức còn 0 phút",
      newValue: "Cộng thêm +15 phút (Lý do: Làm bài tập)",
      timestamp: "2026-10-23 17:45:12"
    }
  ]
};
```

---

## 🚀 4. Hướng Dẫn Cài Đặt & Khởi Chạy Frontend (React + Vite)

> **Lưu ý:** Hãy đảm bảo máy chủ **Backend (`http://127.0.0.1:8000`)** đã được bật ở một cửa sổ Terminal khác trước khi dùng Frontend.  
> Trên Windows PowerShell, nếu gặp lỗi chặn thực thi script `npm.ps1`, hãy dùng `npm.cmd` thay cho `npm`.

### 4.1. Cài đặt thư viện (Chạy 1 lần đầu)
```powershell
cd OpenGuardKids/frontend
npm.cmd install
```

### 4.2. Khởi chạy Máy chủ Frontend (Cổng `5173`)
Mở **Terminal 2 (PowerShell)** và chạy:
```powershell
cd OpenGuardKids/frontend
npm.cmd run dev
```
- **Địa chỉ Giao diện Web (Mở trên trình duyệt):** `http://127.0.0.1:5173` *(hoặc `http://localhost:5173`)*
