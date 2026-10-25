# 🎨 OpenGuard Kids – Phân Công Công Việc & Đặc Tả Cho Frontend Developer

> **Phụ trách:** Thành viên 3 (Frontend Developer)  
> **Nền tảng:** React + Vite + TailwindCSS + Chart.js + Lucide Icons  
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`

---

## ⏰ 1. LỊCH TRÌNH & DEADLINE BẮT BUỘC TRONG TUẦN NÀY

### 📌 DEADLINE 1: 20h00 Thứ Ba (Ngày 27/10/2026) — Nộp File Word Take-Note Kỹ Thuật
- **Sản phẩm bàn giao:** 01 file Word đặt tên `TakeNote_KyThuat_Frontend.docx`.
- **Mục đích:** Chuẩn bị kiến thức vững chắc cho buổi **Vấn đáp cá nhân** với giảng viên (đề bài quy định chấm điểm qua *Sản phẩm + Báo cáo + Vấn đáp cá nhân*).
- **Nội dung bắt buộc phải trình bày trong file Word (dựa trên `MoTa_Doan_QLyViecSuDungPCCuaTre.docx` và code `frontend/`):**
  1. **Danh mục các kỹ thuật & công nghệ sử dụng:**
     - Kiến trúc SPA với React Hooks (`useState`, `useEffect`), quản lý trạng thái đồng bộ giữa màn hình Phụ huynh (`ParentPortal.jsx`) và màn hình Trẻ em (`ChildAgent.jsx`).
     - Cơ chế giao tiếp HTTP REST API qua `axios` Interceptor (`services/api.js`), cơ chế xác thực phiên bằng Cookie `HttpOnly` + Header chống tấn công `X-CSRF-Token` (Mục F5).
     - Kỹ thuật trực quan hóa dữ liệu thời gian thực bằng `Chart.js` (`Doughnut`, `Bar`) và thiết kế **Responsive Mobile-First** (Mục 2.2: dùng được trên trình duyệt điện thoại của phụ huynh).
  2. **Giải thích bản chất kỹ thuật (Hiểu sao về kỹ thuật đó):**
     - Giải thích vì sao phải dùng `X-CSRF-Token` khi dùng Cookie phiên làm việc?
     - Giải thích cách React cập nhật giao diện tức thì (Reactive State) khi nhận sự kiện từ WebSocket mà không cần tải lại trang.
  3. **Ánh xạ cụ thể vào đồ án (Ứng dụng ở file/hàm nào & Tại sao):**
     - Chỉ rõ từng nguyên tắc đạo đức **NT1 – NT6** và yêu cầu chức năng **F1 – F5** đang được thể hiện ở dòng code/component nào trong `ParentPortal.jsx` và `ChildAgent.jsx`, tại sao lại thiết kế UX như vậy (ví dụ: tại sao không hiển thị cột `window_title` hay `full_url` để tuân thủ NT2).

---

### 📌 DEADLINE 2: 19h00 Thứ Sáu (Ngày 30/10/2026) — Hoàn Thiện Bản Thảo Báo Cáo (4–6 Trang) & Nâng Cấp UI

#### 📝 Nhiệm vụ A: Viết sơ lược Báo cáo Đồ án (Report dài 4 – 6 trang Word)
Dựa sát vào file `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`, hãy soạn bản thảo báo cáo đồ án của nhóm (từ 4 đến 6 trang) gồm các mục cốt lõi sau:
1. **Chương 1 – Tổng quan & Triết lý thiết kế minh bạch (NT1 – NT6):**
   - Trình bày bài toán quản lý thời gian dùng máy của trẻ và sự khác biệt giữa *"Công cụ đồng hành"* so với phần mềm gián điệp theo dõi lén (Danh mục cấm).
   - Bảng đối chiếu 6 nguyên tắc đạo đức (NT1 $\rightarrow$ NT6) với các tính năng thực tế trong sản phẩm của nhóm.
2. **Chương 2 – Kiến trúc hệ thống & Đặc tả giao thức (Mục 2.1, 2.2, 2.3 - BẮT BUỘC TRONG ĐỀ BÀI):**
   - Vẽ và giải thích sơ đồ tổng thể 3 thành phần: `OGK-Agent (Windows)` $\leftrightarrow$ `OGK-Server (FastAPI)` $\leftrightarrow$ `Web Dashboard (React)`.
   - Đặc tả chi tiết 5 luồng giao thức bắt buộc của mục 2.3:
     1. **Ghép đôi (Enrollment):** Mã 8 ký tự có hạn 10 phút, ghi nhận sự đồng ý của phụ huynh theo Nghị định 13/2023/NĐ-CP.
     2. **Nhịp tim (Heartbeat 60 giây):** Đồng bộ trạng thái, đối chiếu `policy_version`.
     3. **Lệnh khẩn qua WebSocket:** Độ trễ $< 5$ giây (Khóa ngay, Mở khóa, Cộng thêm 15 phút).
     4. **Chế độ ngoại tuyến (Offline Mode):** Bộ đệm SQLite và đồng bộ theo lô có khóa chống trùng (`idempotency_key`).
     5. **Chính sách hết hạn (Fail-open vs Fail-closed):** Trình bày lựa chọn của nhóm sau $N$ ngày mất kết nối máy chủ và lập luận bảo vệ lựa chọn đó.
3. **Chương 3 – Thiết kế Quyền riêng tư & Bảng `PRIVACY.md` (Mục F3 & F5):**
   - Đưa bảng giải trình 7 trường dữ liệu sự kiện (`ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`) $\leftrightarrow$ Mục đích $\leftrightarrow$ Thời hạn lưu trữ 90 ngày $\leftrightarrow$ Ai được xem.
4. **Chương 4 – Kết quả hiện thực Giao diện & Kịch bản Demo:**
   - Chụp ảnh màn hình các giao diện chính (`ParentPortal`, `ChildAgent`, chế độ giả lập điện thoại Mobile View) và thuyết minh luồng sử dụng.

---

#### 💻 Nhiệm vụ B: Các hạng mục UI/UX trên code `frontend/` cần hoàn thiện thêm (trước 19h00 30/10)
Code giao diện hiện tại trong `ParentPortal.jsx` và `ChildAgent.jsx` đã rất đẹp, nhưng để **ăn trọn 100% điểm nghiệm thu F1–F5 trong file mô tả của thầy**, bạn cần bổ sung thêm 6 điểm sau trên giao diện:

1. **Đổi mã ghép đôi từ 6 chữ số sang Mã 8 Ký Tự + Checkbox Nghị định 13/2023 (Mục 2.3 BẮT BUỘC):**
   - Trong `mockData.js` (dòng 138) và hàm `handleGenerateOtp` ở `App.jsx` (dòng 369) đang tạo mã 6 số (`824913`). Hãy đổi sang sinh **mã 8 ký tự chữ-số** (VD: `OGK8249A`).
   - Trên màn hình `/devices/pair` (`ParentPortal.jsx`), thêm ô Checkbox bắt buộc phải tích trước khi bấm tạo mã: *"Tôi là phụ huynh/người giám hộ hợp pháp và đồng ý thiết lập công cụ đồng hành trên máy tính của con (theo Nghị định 13/2023/NĐ-CP)"*.
2. **Bổ sung Lưới chọn Ma trận Lịch tuần $7 \times 48$ (Độ phân giải 30 phút) & Quota Ngày thường / Cuối tuần (Mục F1 BẮT BUỘC):**
   - Trên màn hình `/policies`, tách thanh trượt giới hạn giờ thành 2 cấu hình riêng: **Hạn mức Ngày thường (Thứ 2 – Thứ 6)** và **Hạn mức Cuối tuần (Thứ 7 – Chủ nhật)**.
   - Vẽ bảng lưới **$7 \text{ ngày} \times 48 \text{ khung 30 phút}$** cho phép phụ huynh bấm chọn các khung giờ Cho phép (màu xanh) / Khóa máy (màu đỏ). *(Có thể tham khảo giao diện lưới $7 \times 48$ mẫu đã dựng sẵn tại `http://127.0.0.1:8000/demo` của Backend)*.
3. **Bổ sung Cụm Nút Lệnh Khẩn Cấp Qua WebSocket ($< 5$ giây) trên `/dashboard` (Mục F4 BẮT BUỘC):**
   - Thêm 3 nút bấm thao tác nhanh ngay trên thẻ Thiết bị của con ở trang `/dashboard`:
     - **[🔒 Khóa máy ngay (`LOCK_NOW`)]**
     - **[🔓 Mở khóa (`UNLOCK`)]**
     - **[⏱️ Cộng nóng +15 phút (`ADD_TIME`)]**
4. **Bổ sung Quản lý Ứng dụng kèm Mã băm SHA-256 & Nút Preset 6–11 tuổi (Mục F2 BẮT BUỘC):**
   - Trên màn hình `/policies`, thêm nút **[👶 Áp dụng nhanh chính sách mặc định cho trẻ 6–11 tuổi]** (tự động bật chặn Mạng xã hội, Trò chơi, Nội dung không phù hợp; mở Giáo dục & Giải trí phù hợp lứa tuổi).
   - Thêm bảng **Danh sách kiểm soát ứng dụng (`.exe`) kèm cột Mã băm SHA-256** (giải thích rõ: giúp nhận diện đúng khi trẻ đổi tên `notepad.exe` thành `game.exe`).
5. **Bổ sung Nút "Xóa toàn bộ dữ liệu của con tôi" & Chuẩn hóa Top 10 (Mục F3 BẮT BUỘC):**
   - Trên màn hình `/activity` (Báo cáo), hiển thị **Top 10 Ứng dụng** và **Top 10 Tên miền cấp hai** (lưu ý: đổi nhãn trường `title` trong `appUsageTop` thành tên gợi nhớ của ứng dụng, tuyệt đối không hiển thị tiêu đề cửa sổ theo NT2).
   - Thêm nút màu đỏ **[🗑️ Xóa toàn bộ dữ liệu của con tôi]** (ghi chú rõ: *"Dữ liệu tự động xóa sau 90 ngày. Bấm nút này sẽ xóa sạch lịch sử hoạt động trên cả Server và bộ đệm của Agent"*).
6. **Hiển thị đầy đủ thông tin Nhật ký Kiểm toán (Audit Log - Mục F4 & NT5 BẮT BUỘC):**
   - Trong bảng Nhật ký thay đổi quy tắc (ở cả `ParentPortal.jsx` và `ChildAgent.jsx`), bổ sung hiển thị rõ các trường bắt buộc của mục F4: **Ai thay đổi (`actor`)**, **Lúc nào (`timestamp`)**, **Từ địa chỉ IP nào (`ipAddress`)**, và **Giá trị cũ (`oldValue`) $\rightarrow$ Giá trị mới (`newValue`)**.
7. **Phối hợp với Backend Developer để nối API thật:**
   - Hỗ trợ Backend Developer kiểm tra giao diện sau khi Backend nối `services/api.js` vào máy chủ FastAPI cổng `8000`.

---

## 🌿 QUY TẮC LÀM VIỆC VỚI GIT (QUAN TRỌNG)

- **Gộp thẳng vào nhánh `main`:** Hai thành viên (`frontend` và `backend`) cứ tự tin làm việc và **merge / push thẳng vào nhánh `main`**, không cần tạo nhiều branch phụ phức tạp.
- **Giữ đúng phạm vi thư mục:** Ai phụ trách phần nào thì chỉ chỉnh sửa các file nằm trong đúng thư mục của mình (`frontend/` hoặc `backend/`).
- **Thông báo khi tạo/sửa file bên ngoài thư mục:** Nếu có tạo thêm hoặc chỉnh sửa bất kỳ file nào nằm ở **bên ngoài thư mục `frontend/`** (ví dụ ở thư mục gốc dự án như file báo cáo Word hoặc tài liệu chung), bắt buộc phải **ghi rõ trong nội dung commit (`git commit -m "..."`) là làm gì** và **nhắn báo lại ngay cho nhóm qua Zalo** để mọi người biết mà tải về không bị sót!

---

## 🚀 2. Hướng Dẫn Chạy Frontend Trên Máy Local

```powershell
cd frontend
npm install --legacy-peer-deps
npm run dev
```
- Truy cập giao diện tại: **`http://localhost:5173`**

---

## 🧹 3. Quy Trình "Dọn Rác Hệ Thống" & Làm Sạch Bảo Mật (Ăn Điểm Tư Duy Thiết Kế & Bảo Mật 20%)

> **Lưu ý quan trọng:** Giảng viên chấm rất kỹ phần **Tư duy thiết kế hệ thống & bảo mật (20%)** và **Đạo đức / Quyền riêng tư (15%)**. Trước khi kết thúc mỗi mốc hoàn thành và trước khi nộp bài, Frontend Developer cần thực hiện quy trình dọn dẹp hệ thống sau:

1. **Làm sạch Code, Component thừa & Console Log:**
   - Xóa toàn bộ các dòng `console.log()` dùng để debug tạm thời trên trình duyệt (F12 Console phải sạch bóng, không có lỗi đỏ hay cảnh báo vàng của React).
   - Xóa các biến, hàm, hoặc file component không sử dụng; gom các dữ liệu mẫu (mock fallback) vào đúng 1 nơi duy nhất (`src/data/mockData.js`) và ghi chú rõ *"Dữ liệu mô phỏng dự phòng khi chạy độc lập không có Backend"*.
   - Tuyệt đối không commit thư mục `node_modules/` hoặc `dist/` lên Git.
2. **Rà soát An toàn Bảo mật Giao diện (XSS, CSRF, Token Storage):**
   - Không sử dụng `dangerouslySetInnerHTML` khi hiển thị lý do xin thêm giờ của trẻ hoặc tên miền nhằm chống tấn công **XSS (Cross-Site Scripting)**.
   - Khi nối với Backend thật, đảm bảo gửi kèm header `X-CSRF-Token` hoặc Bearer Token chuẩn xác trong `src/services/api.js` và không lưu mật khẩu dạng rõ trong `localStorage`.
3. **Rà soát Tuân thủ Đạo đức & Quyền riêng tư trên Giao diện (NT1 – NT6):**
   - Kiểm tra toàn bộ dữ liệu mẫu (`mockData.js`) và nhãn hiển thị trên UI: **Tuyệt đối không có bất kỳ tên miền người lớn thật nào** (chỉ dùng tên miền mô phỏng chuẩn RFC 2606 như `adult-sim-01.example.com`, `unsafe-content-01.test`).
   - Kiểm tra chắc chắn trên trang Báo cáo (`/activity`) chỉ hiển thị **tên miền cấp hai (SLD)** và **tên file thực thi (`.exe`)**, tuyệt đối không hiển thị đường dẫn URL đầy đủ hay tiêu đề cửa sổ ứng dụng (Window Title) để tuân thủ nghiêm ngặt nguyên tắc `NT2` (Thu nhỏ dữ liệu).

