# 🎨 OpenGuard Kids - Parent Web Dashboard (Frontend)

> **Dành cho:** Thành viên phụ trách Frontend  
> **Mục tiêu:** Xây dựng Giao diện Web Dashboard dành cho Phụ huynh dựa trên web mẫu của thầy, sử dụng **Mock Data** để hoàn thiện giao diện trước mà không cần đợi Backend.  
> **Tinh thần đồ án:** *"Đồng hành, không theo dõi lén"* (Tập trung vào tính giáo dục, trực quan, nhân văn, tuân thủ NT1-NT6).  
> 
> ⚠️ **LƯU Ý VỀ PHÂN CHIA TRÁCH NHIỆM:**  
> Toàn bộ các công việc kỹ thuật tầng mạng & hệ điều hành gồm **Bước 1 (DNS Proxy UDP 53, Lọc mạng)** và **Bước 2 (Giám sát tiến trình Windows, Screen-Time Monitor)** do **Lead Developer phụ trách tại thư mục `agent/`**.  
> Frontend **KHÔNG** làm các phần này, chỉ cần tập trung làm giao diện Web Dashboard cho mẹ xem báo cáo và điều khiển theo bản mô tả bên dưới.

---

## 🛠️ Công nghệ đề xuất (Tech Stack)
* **Framework:** **React + Vite** (hoặc **Vue 3** / **Next.js** / HTML5 + TailwindCSS).
* **Giao diện & UI Library:** TailwindCSS, Shadcn/ui hoặc Ant Design / Material-UI.
* **Biểu đồ (Charts):** `chart.js` + `react-chartjs-2` (hoặc `recharts`, `apexcharts`).
* **Icons:** `lucide-react` hoặc FontAwesome.
* **HTTP Client:** `axios` (hoặc `fetch`).

---

## 📱 Các Màn hình & Chức năng cần xây dựng

### 1. Màn hình Đăng nhập / Đăng ký (`/login`, `/register`)
* Form đăng nhập bằng Email và Password cho Phụ huynh.
* Lưu `access_token` vào `localStorage` sau khi đăng nhập thành công.

---

### 2. Màn hình Tổng quan Dashboard (`/dashboard`)
Đây là màn hình chính khi mẹ mở web lên:
* **Thẻ trạng thái thiết bị của con (Device Card):**
  - Tên thiết bị: `PC-PhongHoc (Bé An)`.
  - Trạng thái: 🟢 Online (hoạt động 2 phút trước) hoặc 🔴 Offline.
* **Thanh tiến độ Thời gian sử dụng trong ngày (Screen-Time Progress):**
  - Thanh đo: Đã chơi **42 / 60 phút** giải trí hôm nay.
  - Thời gian học tập: **125 phút** (Không giới hạn).
* **Chuông thông báo / Banner khẩn cấp (NT3):**
  - Nếu con đang gửi yêu cầu xin thêm giờ $\rightarrow$ Hiện popup nổi bật: *"Bé An đang xin thêm 15 phút để làm bài tập môn Mạng máy tính"*.
  - Có 2 nút bấm nhanh: **[Duyệt +15 phút]** và **[Từ chối]**.

---

### 3. Màn hình Báo cáo Hoạt động & Biểu đồ (`/activity`)
*Tuân thủ nguyên tắc NT2: Chỉ hiển thị dữ liệu tổng quan, không hiển thị lịch sử chi tiết nhạy cảm.*
* **Biểu đồ tròn (Donut Chart):** Tỉ lệ thời gian Học tập (Study) vs Giải trí (Entertainment) vs Hệ thống.
* **Biểu đồ cột (Bar Chart):** Thời lượng sử dụng của top 5 ứng dụng (VD: Word: 90p, VS Code: 35p, LoL: 40p).
* **Bảng lịch sử Lọc mạng DNS:**
  - Cột: Thời gian | Tên miền | Phân loại | Hành vi (Đã chặn / SafeSearch / Cho phép).
  - Badge màu sắc rõ ràng (Đỏ: Bị chặn, Xanh lá: Hợp lệ, Vàng: Ép SafeSearch).

---

### 4. Màn hình Cài đặt Chính sách & Giờ giấc (`/policies`)
Nơi phụ huynh cấu hình luật cho máy tính con:
* **Thanh trượt (Slider):** Giới hạn thời gian giải trí hàng ngày (Mặc định 60 phút, kéo từ 15 đến 180 phút).
* **Bộ chọn giờ giới nghiêm (Curfew Time Pickers):**
  - Bắt đầu lúc: `22:00`.
  - Kết thúc lúc: `06:00` sáng hôm sau.
* **Các nút công tắc gạt (Toggles):**
  - [x] Bật tìm kiếm an toàn (SafeSearch & YouTube Restricted).
  - [x] Chặn trang web người lớn & cờ bạc.
  - [x] Chặn mạng xã hội trong giờ học.
* **Danh sách tên miền tùy chỉnh (Custom Rules):**
  - Ô nhập thêm tên miền cha mẹ muốn chặn riêng hoặc cho phép riêng.
  - *Ghi chú cố định (NT6):* Các trang dịch vụ công như `chinhphu.vn`, `111.vn`, `*.edu.vn` luôn được miễn trừ chặn vĩnh viễn.

---

### 5. Màn hình Kết nối Thiết bị mới (`/devices/pair`)
* Nút bấm: **"Tạo mã kết nối cho máy tính mới"**.
* Hiển thị mã OTP 6 số to rõ (VD: `8 2 4 - 9 1 3`) kèm đồng hồ đếm ngược 10 phút.
* Hướng dẫn phụ huynh: *"Hãy nhập mã này vào phần mềm OpenGuard Kids trên máy tính của con"*.

---

## 📦 Bộ Dữ liệu Mẫu (Mock Data) để code giao diện ngay

Bạn hãy tạo file `src/mockData.js` và dùng dữ liệu này để hiển thị lên giao diện trước khi nối Backend:

```javascript
export const mockDashboardData = {
  parent: {
    name: "Nguyễn Thị Mai",
    email: "mai.nguyen@example.com"
  },
  child: {
    id: 1,
    name: "Bé An (Lớp 8)",
    device: {
      name: "PC-PhongHoc",
      isOnline: true,
      lastSeen: "2 phút trước"
    },
    screenTime: {
      entertainmentUsedMinutes: 45,
      entertainmentLimitMinutes: 60,
      studyUsedMinutes: 130
    },
    pendingRequest: {
      id: "req_9921",
      type: "TIME_EXTENSION",
      value: "15 phút",
      reason: "Con cần thêm 15 phút để hoàn thành bài nộp cho thầy",
      createdAt: "5 phút trước"
    }
  },
  appUsageTop: [
    { name: "WINWORD.EXE", title: "Microsoft Word - BaiTapMMT.docx", category: "STUDY", minutes: 75 },
    { name: "Code.exe", title: "Visual Studio Code", category: "STUDY", minutes: 55 },
    { name: "League of Legends.exe", title: "Liên Minh Huyền Thoại", category: "ENTERTAINMENT", minutes: 45 },
    { name: "chrome.exe", title: "Google Classroom", category: "STUDY", minutes: 30 }
  ],
  dnsRecentEvents: [
    { domain: "bet88.com", time: "14:20:15", action: "BLOCKED", reason: "Danh mục Cờ bạc độc hại" },
    { domain: "google.com", time: "14:22:05", action: "SAFESEARCH", reason: "Ép IP VIP tìm kiếm an toàn" },
    { domain: "chinhphu.vn", time: "14:25:30", action: "ALLOWED", reason: "Danh sách trắng cố định (NT6)" },
    { domain: "hcmus.edu.vn", time: "14:30:10", action: "ALLOWED", reason: "Website giáo dục" }
  ]
};
```

---

## 🚀 Hướng dẫn bắt đầu
1. Khởi tạo dự án: `npm create vite@latest . -- --template react`
2. Cài đặt thư viện: `npm install tailwindcss lucide-react axios chart.js react-chartjs-2`
3. Chạy giao diện thử nghiệm: `npm run dev`
4. Dùng `mockData.js` để render các component, sau này chỉ cần đổi URL gọi sang Backend là hoàn tất!
