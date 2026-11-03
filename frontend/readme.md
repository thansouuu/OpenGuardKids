# 🎨 OpenGuard Kids – Frontend, giao diện trẻ (tray UI) & Kiểm thử nghiệm thu

> **Phụ trách:** Thành viên 3 (Frontend). Phần *sửa lỗi và tái cấu trúc web* thuộc Thành viên 2 (xem mục 4).
> **Nền tảng:** React + Vite + TailwindCSS + Chart.js + Lucide Icons
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`
> **Cập nhật:** 31/10/2026 — kế hoạch đến Thứ Hai 2/11 và danh sách lỗi **chưa sửa** (từ lần chạy thử 30/10).
>
> ⚠️ **Làm theo đúng thứ tự ưu tiên trong readme này.** Xong việc đứng trên mới chuyển sang việc đứng dưới; các hạn cứng vẫn giữ nguyên. Chỉ được nhảy sang việc phía dưới khi bị chặn bởi người khác (và phải báo nhóm).

---

## 1. Kế hoạch chung của nhóm đến Thứ Hai 2/11 (giống nhau ở 3 readme)

| Mốc | Thời điểm | Nội dung |
|---|---|---|
| **M0** | Thứ Bảy 31/10 (tối) | Cả nhóm chốt **hợp đồng giao thức** (xem `backend/readme.md` mục 3). **TV3 gắn tag git `child-simulator-v1` rồi đẩy commit gỡ "agent giả" khỏi web.** |
| **M1** | Chủ Nhật 1/11, 12:00 (mốc nội bộ) | TV2 xong BE-01/02/03 (xác thực thiết bị). |
| **M2** | **Chủ Nhật 1/11, 22:00 — HẠN CỨNG** | TV2 xong toàn bộ lỗi backend. **TV1 cung cấp đủ endpoint IPC cho tray UI** (`agent/readme.md` mục 4); trước hạn này TV3 dùng IPC giả. Ngay sau đó cả nhóm chạy **E2E lần đầu**: agent thật + backend đã sửa + web. |
| **M3** | Thứ Hai 2/11, tối | TV1: tập tối thiểu của agent chạy thật. **TV3: giao diện trẻ + tray bản đầu, bộ đo nghiệm thu + số đo đợt 1, sườn báo cáo.** TV2: lỗi frontend, tái cấu trúc, thiết kế lại web. |

**Phân vai ngắn gọn**
- **TV1 (Lead / Agent):** viết nốt agent và nối với backend.
- **TV2 (Backend):** sửa lỗi backend (hạn cứng M2) → lỗi frontend → tái cấu trúc → thiết kế lại web.
- **TV3 (Frontend — bạn đang đọc file này):** ưu tiên **(1) gỡ "agent giả" khỏi web, (2) tray UI / giao diện trẻ, (3) kiểm thử và đo đạc**, song song viết **sườn** báo cáo. Tray UI và giao diện trẻ là việc của TV3; TV1 chỉ cung cấp endpoint IPC.

---

## 2. Việc của TV3 — làm lần lượt 2.1 → 2.2 → 2.3 (2.4 chạy song song)

> **Thứ tự ưu tiên:** 2.1 gỡ agent giả → 2.2 tray UI và giao diện trẻ → 2.3 kiểm thử và đo đạc. Mục 2.4 (sườn báo cáo) viết xen kẽ, không chặn các mục trên.

### 2.1 Gỡ "agent giả" khỏi web (làm trước, hạn **M0 — tối Thứ Bảy**)
Giao diện "trẻ" hiện tại là **agent giả chạy trong trình duyệt** (ghép đôi, heartbeat, WebSocket, "hoạt động mẫu"), dùng chung phiên đăng nhập của phụ huynh. Nó sẽ bị thay bằng giao diện chạy trên máy trẻ.

1. `git tag child-simulator-v1` (để còn quay lại nếu cần demo khi agent thật chưa ổn).
2. Gỡ khỏi `App.jsx`: state `agentDevice`, `agentWsConnected`, `agentLocked`, `agentNotice`; các hàm ghép đôi/heartbeat/hoạt động mẫu và `WebSocket` (khoảng dòng 36–44 và 367–541); nhánh `viewMode === 'AGENT'`.
3. Gỡ nút chuyển sang máy trẻ (`onSwitchToAgent`) trong `ParentPortal.jsx`.
4. **Giữ lại** các phần giao diện của `ChildAgent.jsx` có thể dùng cho giao diện trẻ mới (chuyển sang `frontend/child/`), sau đó xóa file.
5. Chạy `npx vite build` để chắc chắn không vỡ. **Ghi rõ trong commit** các file đã sửa/xóa và báo nhóm qua Zalo, vì TV2 cần `git pull` trước khi động vào `frontend/src/`.

### 2.2 Tray UI + giao diện trẻ (thuộc TV3 hoàn toàn — làm ngay sau 2.1)

Đây cũng là lỗi **AG-04** (`agent/readme.md`): máy trẻ chưa có biểu tượng khay, toast và cửa sổ giải thích chặn thật (NT1, NT4, F5). TV1 **chỉ cung cấp endpoint IPC** (`agent/readme.md` mục 4, hạn **22:00 Chủ Nhật**); toàn bộ phần hiển thị là của TV3.

**Ngôn ngữ và công nghệ (đã đối chiếu file mô tả).** Đề **không ràng buộc ngôn ngữ cho Tray UI**: dòng "Công nghệ" chỉ liệt kê Python/FastAPI/SQLite/pywin32/psutil cho hệ thống; mục 2.2 chỉ yêu cầu Tray UI *chạy trong phiên người dùng* và *giao tiếp với service qua named pipe hoặc HTTP 127.0.0.1 có token cục bộ*; dashboard cho phép "Jinja2 + HTMX hoặc React nhẹ". Nên **dùng React cho cửa sổ giao diện trẻ là hợp lệ**. Riêng *biểu tượng ở khay hệ thống* (NT1) phải do mã gốc Windows tạo — React không tự làm được — nên tiến trình khay viết bằng Python. Không dùng Electron/Tauri vì nặng và thêm runtime.

| Phần | Công nghệ | Vị trí mã |
|---|---|---|
| Tiến trình khay: biểu tượng luôn hiển thị, menu, toast, mở cửa sổ giao diện, báo `POST /ipc/tray-status` để service thỏa F5 (không hiển thị được thì agent dừng) | Python `pystray` + `Pillow` + toast Windows; chạy trong phiên người dùng, khởi động lúc đăng nhập | `agent/tray_ui/tray_app.py` (file **mới**) |
| Cửa sổ "Góc của con" | **React** (Vite, build tĩnh), mở bằng Edge `--app=` (có sẵn trên Windows 10/11) | `frontend/child/` → build ra `agent/tray_ui/web/` |
| Biểu tượng `.ico` và nội dung thông báo (giọng thân thiện) | thiết kế tay | `agent/tray_ui/web/` hoặc `agent/tray_ui/assets/` |

**Thứ tự làm trong 2.2** (làm lần lượt):
1. Dựng khung React trong `frontend/child/` (entry `child.html`, `vite.child.config.js`) và một **máy chủ IPC giả** trong `tools/` để làm giao diện trong lúc chờ TV1.
2. Màn hình đồng hồ còn lại + trạng thái khóa + "Xin thêm 15 phút" + "Con nghĩ trang này bị chặn nhầm".
3. Màn hình "Hôm nay con đã dùng gì" và "Nhật ký thay đổi luật của phụ huynh".
4. `tray_app.py`: biểu tượng, menu, toast, mở cửa sổ.
5. **Tích hợp IPC thật** — sau 22:00 Chủ Nhật, khi TV1 đã cung cấp endpoint (làm vào Thứ Hai).
6. Trau chuốt để giao diện **đẹp** (spacing, màu, hình minh họa, chuyển trạng thái).

**Cách nối:** trang đọc token từ `#token=` trên URL, giữ trong bộ nhớ, **không lưu `localStorage`**; gọi `/ipc/*` (xem `agent/readme.md` mục 4). Máy trẻ không có Node nên **commit bản build** vào `agent/tray_ui/web/`.

**Màn hình cần có** (đối chiếu file mô tả):
- Đồng hồ thời gian còn lại, trạng thái bị khóa và ai đặt quy tắc (NT1, NT4).
- Nút **"Xin thêm 15 phút"** và **"Con nghĩ trang này bị chặn nhầm"** (NT3).
- **"Hôm nay con đã dùng gì"** bằng ngôn ngữ đơn giản và hình minh họa (F3, NT5).
- **Nhật ký thay đổi luật của phụ huynh** (NT5).
- Giải thích lý do bị chặn: lý do + ai đặt luật; không im lặng, không giả vờ lỗi mạng (NT4).
- Phong cách: tông xanh ngọc / cam ấm, lời khích lệ; **không dùng đỏ cảnh báo kiểu phần mềm gián điệp**. Dùng chung bảng màu với web phụ huynh (Navy/Indigo) mà TV2 thiết kế lại.

### 2.3 Kiểm thử và đo đạc (làm sau 2.2; viết bộ đo dần, chạy khi agent sẵn sàng)
Bộ đo đặt ở thư mục mới **`tools/acceptance/`** (script, bộ dữ liệu, `results/*.md`). Mục đích: có **bằng chứng số** cho báo cáo (phần thực nghiệm) và để cả nhóm biết mục nào chưa đạt.

- **Đo được ngay** (không cần agent chạy đủ): DNS (chặn ≥ 95% trong bộ 50, 0 dương tính giả trên 20 miền giáo dục, độ trễ), đếm bảng phân loại, SafeSearch, HMAC từ chối chính sách bị sửa, chống đổi tên `.exe`, chống lùi đồng hồ.
- **Đo sau khi TV1 xong các hàng 1–8 trong bảng ưu tiên của agent (`agent/readme.md` mục 2):** khóa quota, khóa theo lịch tuần, độ trễ lệnh khẩn, chính sách tới agent ≤ 60 giây, sai số đếm giờ, offline và đồng bộ không trùng.
- **Số đo ban đầu (30/10, chạy tay):** DNS bị chặn trung vị 7,5 ms (p95 10,9 ms); bảng phân loại 234 mục; lệnh `LOCK_NOW` chưa tới sau 12 giây (agent chưa có WebSocket).
- **Quy tắc dữ liệu:** bộ tên miền kiểm thử chỉ dùng địa chỉ công khai, an toàn (miền `example`, miền trường học, báo điện tử). **Tuyệt đối không dùng hay đính kèm tên miền người lớn** (nộp danh sách như vậy bị trừ điểm). Bộ mẫu theo phụ lục: giáo dục 20, giải trí phù hợp lứa tuổi 10, mạng xã hội 8, trò chơi 7, điểm cuối DoH 5, miền mô phỏng cần chặn 10.

**Danh sách tiêu chí nghiệm thu cần đo** (nguồn: file mô tả):

| # | Tiêu chí | Cách đo | Cần agent thật | Kết quả |
|---|---|---|:-:|---|
| 1 | F1 — Đặt quota 3 phút, máy khóa đúng hạn | Đặt `weekday_limit` = 3, dùng app giải trí, bấm giờ đến lúc khóa | ✔ | ☐ |
| 2 | F1 — Ngoài khung lịch tuần, khóa trong 5 giây | Tắt ô 30 phút hiện tại trên lưới 7×48, đo thời gian | ✔ | ☐ |
| 3 | F1 — Sai số đếm giờ ≤ ±30 giây/giờ | So với đồng hồ bấm tay (đo 1 giờ hoặc quy đổi) | ✔ | ☐ |
| 4 | F1 — Cảnh báo 10/5/1 phút + ân hạn 60 giây | Quan sát toast và thời điểm khóa | ✔ | ☐ |
| 5 | F1 — Lùi đồng hồ 3 giờ: quota không tăng, có ghi sự kiện | Chỉnh giờ Windows lùi 3 giờ; kiểm tra quota và sự kiện | ✔ | ☐ |
| 6 | F2 — Đổi `notepad.exe` thành `game.exe` vẫn nhận diện đúng | Đổi tên, chạy, xem log nhận diện theo SHA-256 | ✔ | ☐ |
| 7 | F2 — DNS chặn ≥ 95% trong bộ 50 miền; 0 dương tính giả trên 20 miền giáo dục | Script gửi truy vấn UDP tới proxy; có kiểm `mail/classroom/docs.google.com` | — | ☐ |
| 8 | F2 — Bảng phân loại ≥ 200 mục, 6 nhóm | Script đếm | — | ☐ (hiện 234) |
| 9 | F2 — Ép SafeSearch | `nslookup` + mở `google.com` trong trình duyệt | ✔ (trình duyệt) | ☐ |
| 10 | 2.3/F4 — Đổi chính sách trên web tới agent ≤ 60 giây | Bấm lưu, đo đến khi agent áp dụng | ✔ | ☐ |
| 11 | 2.3/F4 — Lệnh khẩn (khóa, +15 phút) ≤ 5 giây | Bấm nút, đo độ trễ | ✔ | ☐ |
| 12 | F4 — Agent từ chối chính sách bị sửa | Sửa tay `cached_policy`/gói tin | — | ☐ |
| 13 | 2.3 — Ngắt mạng: đệm sự kiện, đồng bộ lô không đếm hai lần | Ngắt mạng, tạo sự kiện, nối lại, đếm trên server | ✔ | ☐ |
| 14 | F3 — Nút "Xóa toàn bộ dữ liệu của con tôi" xóa cả server và bộ đệm agent | Bấm nút, kiểm tra hai phía | ✔ | ☐ |
| 15 | F3 — Tự xóa dữ liệu > 90 ngày | Chèn sự kiện cũ, chạy tác vụ dọn | — | ☐ |
| 16 | F5 — Tài khoản trẻ không thuộc Administrators; thư mục agent chỉ SYSTEM/Administrators được ghi | `whoami /groups`, `icacls` | ✔ | ☐ |
| 17 | Hiệu năng — độ trễ DNS, RAM agent, thời gian lệnh khẩn | Script đo, Task Manager | ✔ | ☐ |

### 2.4 Báo cáo — chỉ viết **sườn**, chạy song song
Dựng khung file Word theo 4 chương và để các mục bullet; điền dần, **ảnh chụp màn hình để cuối** (sau khi web và tray đã xong):
1. Tổng quan và triết lý minh bạch (bảng NT1–NT6 ↔ tính năng).
2. Kiến trúc và giao thức (sơ đồ 3 thành phần; 5 luồng 2.3: ghép đôi, heartbeat 60 giây, lệnh khẩn qua WebSocket, chế độ ngoại tuyến, chính sách hết hạn Fail-Open/Fail-Closed).
3. Quyền riêng tư (`PRIVACY.md`: 7 trường ↔ mục đích ↔ thời hạn 90 ngày ↔ ai xem).
4. Thực nghiệm và đo đạc (lấy từ `tools/acceptance/results/`) và kết quả giao diện.

---

## 3. Hướng dẫn chạy frontend

```powershell
cd frontend
npm install --legacy-peer-deps
npm run dev          # http://localhost:5173 (proxy /api và /ws sang 127.0.0.1:8000)
npx eslint .         # kiểm tra lint
npx vite build       # build production
```
Cần chạy backend ở cổng 8000 (xem `backend/readme.md`). Không commit `node_modules/` hay `dist/`.

---

## 4. Lỗi frontend CHƯA SỬA

Kết quả chạy thử 30/10: `vite build` thành công (559 kB JS); `eslint` báo **12 lỗi**; render `App` với backend thật: hiển thị đúng hồ sơ từ API, **0 lỗi console**, bấm 11 tab không crash (biểu đồ Chart.js chưa kiểm vì jsdom không có canvas). Ký hiệu: 🔴 nghiêm trọng · 🟠 cao · 🟡 trung bình · ⚪ thấp. "Đã xác nhận" = thấy khi chạy; "Từ mã" = chỉ đọc mã.

**Người sửa:** FE-08 → **TV3 (hạn M0)**. Các mục còn lại → **TV2, sau 22:00 Chủ Nhật** (sau khi TV3 đã đẩy commit gỡ agent giả); tái cấu trúc frontend là tùy chọn (mục 5).

| ID | Mức | Vị trí | Mô tả | Hướng sửa |
|---|---|---|---|---|
| FE-01 ✅ 04609ff | 🟠 | `ParentPortal.jsx:88,92`; `components/WeeklyScheduleGrid.jsx:95,99,105`; `ChildAgent.jsx:2`; `ParentPortal.jsx:2`; `components/AppRulesTable.jsx:2,4,18`; `components/WeeklyScheduleGrid.jsx:2,43` | **`eslint` báo 12 lỗi** (đã xác nhận): 5 lần `react-hooks/set-state-in-effect`, 5 lần `no-unused-vars` (chủ yếu `import React` dư), 2 lần `react-refresh/only-export-components`. | Đồng bộ `props → state` bằng `key` hoặc tính trực tiếp từ props; bỏ import thừa; chuyển hằng xuất ra file riêng. |
| FE-02 ✅ 04609ff | 🟠 | `components/WeeklyScheduleGrid.jsx`, `components/AppRulesTable.jsx` | **Hai component đã viết nhưng không nơi nào import** (đã xác nhận): lưới 7×48 và bảng kiểm soát app không có trên Dashboard. F1 và F2 **không dùng được trên giao diện thật**. | Nhúng vào tab chính sách của `ParentPortal.jsx`; nối `onChange`/`onAddRule` với `PUT /policy/{child_id}`. |
| FE-03 ✅ 04609ff | 🟠 | `ParentPortal.jsx`, `App.jsx:359` | **Thiếu chức năng BẮT BUỘC** (đã xác nhận qua DOM): nút "Xóa toàn bộ dữ liệu của con tôi" (F3), nút "+15 phút" (`ADD_TIME`, F4). Mã đồng ý Nghị định 13/2023 bị **gán cứng `consent_confirmed: true`**; chỉ có dòng chữ ở `ParentPortal.jsx:1539`, không có checkbox bắt buộc; bảng nhật ký chưa hiển thị địa chỉ IP và giá trị cũ → mới. | Thêm nút + `DELETE /children/{id}/data` (xác nhận 2 bước); checkbox bắt buộc điều khiển `consent_confirmed`; cột `ip_address`, `old_value → new_value`. |
| FE-04 ✅ 04609ff | 🟠 | `services/api.js:11`, `App.jsx:130-131` | Access token JWT 12 giờ lưu trong `localStorage`, mọi XSS đều đọc được; `withCredentials` không bật. Nguyên nhân gốc là cookie `Secure` không dùng được qua HTTP (`backend/readme.md` BE-06). *(Từ mã)* | Sau khi backend có HTTPS thì chuyển sang cookie HttpOnly + `withCredentials: true`; tạm thời ghi rõ rủi ro trong báo cáo. |
| FE-05 ✅ 04609ff, e1255e1 | 🟠 | `mockData.js`, `App.jsx`, `ChildAgent.jsx` | Dữ liệu mẫu còn **tên miền cờ bạc có thật** (`bet88.com`; cũng có trong `agent/dns_proxy/rules.py`). Phụ lục đề bài chỉ cho dùng tên miền trung tính; nộp danh sách khác có thể bị trừ điểm. *(Từ mã)* | Đổi sang `casino-sim-01.example.com`; `grep -rn "bet88\|fun88\|w88\|kubet"` phải rỗng. |
| FE-06 ✅ 04609ff | 🟡 | `components/AppRulesTable.jsx` (hàm tạo "SHA-256" quanh dòng 60) | Cột "Mã băm SHA-256" của dữ liệu mẫu **không phải SHA-256 thật** (chuỗi hex tạo từ mã ký tự). Nếu giao diện trình bày là hash của tệp thì sẽ bị hỏi khi vấn đáp. *(Từ mã)* | Ghi nhãn "dữ liệu mẫu", hoặc để phụ huynh dán hash thật / lấy hash từ máy trẻ qua agent. |
| FE-07 ✅ 04609ff | 🟡 | `components/AppRulesTable.jsx` (`presetConfig`) | Preset 6–11 tuổi trả khóa `SOCIAL`, `GAME`, `AGE_ENTERTAINMENT`, trong khi backend dùng `social`, `games`, `entertainment`. Khi nối vào sẽ không khớp. *(Từ mã)* | Hàm chuyển đổi, hoặc chỉ gửi `apply_age_preset: "6-11"` vì `PUT /policy` đã hỗ trợ. |
| FE-08 | 🟡 | `App.jsx:36-44,367-541`, `ChildAgent.jsx` | **Agent giả trong trình duyệt** (xem mục 2.1). Dễ bị nhầm là agent thật khi chấm. | **TV3 gỡ ở M0**, chuyển phần giao diện sang `frontend/child/`. |
| FE-09 ✅ 04609ff | 🟡 | `vite build` | Một chunk JS 559 kB vượt ngưỡng cảnh báo 500 kB (đã xác nhận). | Tách `chart.js` và từng tab bằng `import()` động. |
| FE-10 ✅ 04609ff | ⚪ | `mockData.js:1` | Chú thích ghi `frontend/src/data/mockData.js` nhưng file nằm ở `frontend/src/mockData.js`. | Sửa chú thích. |
| FE-11 | ⚪ | `App.jsx:16-17,104,534` | Phụ huynh tự làm mới mỗi 10 giây (polling); agent giả gửi heartbeat 30 giây (đặc tả là 60 giây). *(Từ mã)* | Chấp nhận được cho đồ án; ghi rõ trong báo cáo. (Phần agent giả sẽ biến mất cùng FE-08.) |

**Phần đã hoạt động tốt (đã xác nhận):** build production sạch; đăng nhập thật và nạp hồ sơ, chính sách, báo cáo, nhật ký từ backend; không có `console.error`; chuyển tab không crash; `WeeklyScheduleGrid` và `AppRulesTable` đúng props như yêu cầu (`weekdayLimit`, `weekendLimit`, `weeklySchedule`, `onChange`; `appRules`, `onApplyPreset6To11`, `onAddRule`, `onRemoveRule`); không dùng `dangerouslySetInnerHTML`.

**Chưa kiểm thử được:** biểu đồ Chart.js trên trình duyệt thật; giao diện điện thoại; kéo-thả trên lưới 7×48; WebSocket phía phụ huynh.

**Đã sửa:** FE-01 … FE-07, FE-09, FE-10 (TV2). FE-08 do TV3 đã gỡ agent giả. FE-11 chấp nhận được: web phụ huynh tải lại mỗi 10 giây, ghi rõ trong báo cáo. *Khi sửa xong, ghi `✅ <commit>` vào cột ID tương ứng.*

**Lưu ý FE-06:** quy tắc ứng dụng không có mã băm thì agent chỉ nhận diện theo tên file. Lấy mã thật bằng `Get-FileHash game.exe -Algorithm SHA256` trên máy của con.

---

## 5. Việc của TV2 trên frontend (sau 22:00 Chủ Nhật)

1. Sửa lỗi theo bảng ở mục 4 (ưu tiên FE-02, FE-03, FE-05, FE-01).
2. **Tái cấu trúc**: nếu thiếu thời gian chỉ cần làm **một trong hai (backend hoặc frontend)** và ghi rõ trong commit bằng tiền tố `[REFACTOR-BE]` hoặc `[REFACTOR-FE]`, nêu phần đã làm/bỏ. Với frontend: tách `ParentPortal.jsx` (2082 dòng) thành trang và component; gom lời gọi API vào `services/`.
3. **Thiết kế lại web:** một phần hoặc ý tưởng trước tối Thứ Hai, dùng chung bảng màu với giao diện trẻ.

---

## 6. Rà soát trước khi nộp

- [ ] Console trình duyệt sạch; `npx eslint .` không lỗi; không `console.log` debug.
- [ ] Không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền (chống XSS).
- [ ] Không có tên miền người lớn hay cờ bạc thật trong mã và dữ liệu mẫu.
- [ ] Trang báo cáo chỉ hiển thị tên miền cấp hai và tên `.exe`; không URL đầy đủ hay tiêu đề cửa sổ (NT2).
- [ ] Không lưu mật khẩu dạng rõ trong `localStorage`.

## 7. Quy tắc Git và phân vùng file (đến 2/11)

- Đẩy thẳng vào `main`, **`git pull` trước khi sửa**, commit nhỏ và mô tả rõ.
- **TV3:** `frontend/child/` (mới), `tools/acceptance/` (mới), tài liệu báo cáo, commit gỡ agent giả ở M0, và các file *mới* ở phía agent: `agent/tray_ui/tray_app.py` (tiến trình khay) và `agent/tray_ui/web/` (bản build React). **TV2:** `backend/` và `frontend/src/` sau commit gỡ agent giả. **TV1:** `agent/` (trừ các file mới của TV3); riêng `agent/tray_ui/tray_manager.py` (máy chủ IPC) do TV1 sửa.
- Commit tái cấu trúc bắt đầu bằng `[REFACTOR-BE]` hoặc `[REFACTOR-FE]`.
- Sửa file ngoài phạm vi của mình: ghi trong commit và báo nhóm qua Zalo trước.
