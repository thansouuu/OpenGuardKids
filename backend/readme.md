# 🖥️ OpenGuard Kids: Backend (TV2): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV2 (Backend). **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md).
> Nội dung cũ của file này (bảng lỗi BE-01…BE-18 đã sửa, cấu trúc thư mục, lược đồ CSDL) còn trong lịch sử git: `git log -- backend/readme.md`. **Chỉ liệt kê việc chưa xong**; đã xong: TOTP 2 lớp cho tài khoản đã có, `test_backend.py` 25/25, `e2e_with_backend.py` 21/21, `.gitignore`, rà tên miền cấm.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra/đo · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn.

**Hiện trạng (đối chiếu code ngày 03/11):** toàn bộ BE-01…BE-18 đã được sửa. Backend có đủ: Argon2id, khóa tạm 15 phút sau 5 lần sai, giới hạn tần suất theo IP, cookie HttpOnly/SameSite=Lax + CSRF, phiên 12 giờ, logout hủy phiên, mã ghép đôi 8 ký tự hạn 10 phút, token thiết bị 15 phút + refresh, chính sách ký HMAC, nhật ký kiểm toán có `ip_address` và giá trị cũ/mới, báo cáo (`period=day|week`, top 10 ứng dụng/tên miền, số lần chặn, danh sách yêu cầu), xóa dữ liệu của trẻ, tự xóa 90 ngày, TLS, ba vai trò + chống IDOR. Phần dưới liệt kê **chỉ những gì còn thiếu hoặc chưa kiểm chứng**.

---

## 1. Còn thiếu về mã

| # | Mức | Việc | Chi tiết |
|:-:|:-:|---|---|
| 1.2 | 🟡 | **Trạng thái yêu cầu của trẻ cho agent** | Khi phụ huynh duyệt/từ chối, backend đẩy `ADD_TIME` / `REQUEST_REJECTED` qua WebSocket. **Agent đã xử lý phần này (NT3):** nhận hai lệnh qua WebSocket/heartbeat và cập nhật trạng thái yêu cầu của trẻ (có test đầu-cuối). Còn lại là trường hợp agent **ngoại tuyến** lúc phụ huynh duyệt: lệnh nằm trong `pending_commands` (RAM, mất khi restart server, tối đa 50/thiết bị). Cân nhắc thêm `GET /api/v1/requests?device=...` (xác thực thiết bị) để agent tự lấy trạng thái; hoặc ghi rõ hạn chế trong báo cáo. **Thống nhất với TV1** trước khi làm |
| 1.3 | 🔍 | **Báo cáo theo ngày và theo tuần** (đề: "biểu đồ thời lượng theo ngày và theo tuần") | `reports.py` có `period=day|week`. Kiểm tra dữ liệu trả về có đủ để vẽ **biểu đồ** (chuỗi theo từng ngày/giờ) hay chỉ tổng số. Nếu chỉ có tổng, thêm chuỗi theo ngày; báo TV3 |
| 1.4 | 🔍 | **`ip_address` trong nhật ký kiểm toán** lấy từ `client_ip` | Kiểm tra không tin `X-Forwarded-For` do client tự gửi (giả mạo IP). Chỉ tin header khi chạy sau proxy được khai báo |
| 1.5 | ⚪ | Quên mật khẩu phụ huynh | Chưa có. **Đề không yêu cầu**; ghi vào mục hạn chế của báo cáo. Nếu muốn làm: liên kết đặt lại qua email, không đặt lại khi chưa xác minh (tài khoản là điểm ghi nhận sự đồng ý theo Nghị định 13/2023) |

## 2. Cần kiểm tra bằng chạy thật

| # | Mức | Kiểm tra | Kỳ vọng |
|:-:|:-:|---|---|
| 2.1 | 🔴 | **HTTPS + chứng chỉ tự ký + fingerprint cho agent** (F5: TLS 1.2+, agent ghim chứng chỉ) | Chạy `gen_cert.py`, bật TLS, lấy `OGK_PINNED_CERT_SHA256`; agent kết nối đúng thì chạy, sai chứng chỉ thì bị từ chối. Phối hợp TV1 (2.17 trong `agent/readme.md`) |
| 2.2 | 🔴 | Cookie phiên khi chạy HTTPS: HttpOnly, **Secure**, SameSite=Lax; hết hạn sau 12 giờ; đăng xuất hủy phiên **phía server** | Dùng công cụ phát triển của trình duyệt và gọi lại API bằng cookie cũ sau khi đăng xuất (phải 401) |
| 2.3 | 🔴 | **Tự xóa dữ liệu > 90 ngày** | Chèn sự kiện có `ts` cũ hơn 90 ngày, chạy `purge_expired_events_90d()`, kiểm tra đã xóa; ghi vào kết quả nghiệm thu (tiêu chí 15 của bảng đo) |
| 2.4 | 🔴 | **`DELETE /api/v1/children/{id}/data`** xóa sạch dữ liệu trẻ trên server và agent nhận được `WIPE_LOCAL_CACHE` | Kiểm tra hai phía. Tiêu chí 14 của bảng đo |
| 2.5 | 🔴 | Chống IDOR: phụ huynh A không đọc/sửa/xóa dữ liệu trẻ của phụ huynh B ở **mọi** endpoint (policy, reports, audit, commands, requests, children/data) | Tạo hai tài khoản, thử từng endpoint bằng token của người kia → phải 403/404. Test hồi quy đã có cho một số endpoint; rà thêm bảng đầy đủ |
| 2.6 | 🔴 | Vai trò `child-view`: chỉ đọc, không gọi được endpoint ghi | Dùng `child_view_token`, thử `PUT /policy`, `POST /commands/.../urgent` → phải bị từ chối |
| 2.7 | 🔴 | **Thu hồi thiết bị** | Gọi `/enroll/revoke/{device_id}`; token cũ của thiết bị phải bị từ chối (HTTP và WebSocket); agent nhận biết và dừng đồng bộ |
| 2.8 | 🔴 | Lược đồ sự kiện chỉ nhận **7 trường**, `type` thuộc 9 loại hợp lệ; trường lạ bị 422 | Đã có test; chạy lại sau khi gộp |
| 2.9 | 🔍 | Độ trễ lệnh khẩn (đề: ≤ 5 giây) và chính sách tới agent (≤ 60 giây) đo từ phía server | Số đo cùng với TV1 (2.6, 2.7) |
| 2.10 | 🔍 | Giới hạn tần suất: 20 lần đăng nhập/phút/IP; 10 lần ghép đôi/phút; khóa tạm 15 phút sau 5 lần sai | Chạy kịch bản tấn công như lần kiểm thử 30/10 để có số liệu "trước/sau" cho báo cáo |

## 3. Tài liệu (phần Backend)

| # | Mức | Việc |
|:-:|:-:|---|
| 3.1 | 🔴 | **PRIVACY.md:** bảng sự kiện 7 trường đã đủ 4 cột (trường ↔ mục đích ↔ thời hạn ↔ ai xem). Rà các bảng còn lại (`users`, `children`, `devices`, token, `audit_logs`, `unlock_requests`) có cùng định dạng không; trường nào không giải thích được mục đích thì **loại khỏi lược đồ** |
| 3.2 | 🔴 | **Đặc tả giao thức** cho báo cáo: ghép đôi, heartbeat 60 giây, lệnh khẩn qua WebSocket, ngoại tuyến + `idempotency_key` (lô ≤ 500 sự kiện), chính sách hết hạn. Kèm sơ đồ trình tự, mã lỗi. Chương 5.5 của `BaoCao_Suon.md` |
| 3.3 | 🔴 | Viết chương Server trong báo cáo (xác thực, phiên, thiết bị, phân quyền, chính sách + HMAC, kiểm toán, 90 ngày, TLS). Chương 6.2 và 7 của `BaoCao_Suon.md` |
| 3.4 | 🔴 | Nêu **hạn chế đã biết** trong báo cáo: phiên và hàng đợi lệnh nằm trong RAM (restart server mất, BE-16); một trẻ chỉ thuộc một phụ huynh (đúng đề: 1 phụ huynh : n trẻ : m thiết bị); chưa có quên mật khẩu; dev chạy HTTP thì cookie `Secure` không dùng được |
| 3.5 | 🔴 | **ERD** từ `models.py` (8 bảng) cho báo cáo |
| 3.6 | 🟡 | **Tái cấu trúc** (nếu còn thời gian; đề nhóm chọn backend **hoặc** frontend): tách `routers/` lớn, gom hàm trùng; commit bắt đầu bằng `[REFACTOR-BE]` |

## 3B. Việc TV2 nhận thêm: sửa giao diện toàn hệ thống, hệ thống lại project, tính năng nâng cao

> **Hạn cập nhật: 20:00 tối Thứ Tư 04/11** (đẩy lên `main` bản giao diện + cấu trúc để TV3 có bản cố định kiểm thử từ tối 04/11). Tính năng nâng cao làm sau mốc này, **không** vào bản TV3 đang test.

### A. Sửa giao diện toàn hệ thống (cho khác bản demo của thầy; **chỉ đổi giao diện, không đổi hành vi tính năng**)

**Trạng thái 04/11:** đã xong web phụ huynh (thanh điều hướng ngang tông navy/indigo, bảng màu ở `frontend/src/index.css`) và tông màu máy con (`Desktop_ui/child_theme.py`: xanh ngọc/cam ấm, không còn đỏ). Thêm top 10 tên miền và số lần chặn vào trang báo cáo vì trước đó chưa hiển thị. **Chưa chạy pywebview thật**, TV3 kiểm tra bằng mắt.

Phạm vi: web phụ huynh `frontend/src/` và giao diện máy con `agent/tray_ui/Desktop_ui/` (phần HTML/CSS/trình bày).

| # | Việc | Ràng buộc phải giữ |
|:-:|---|---|
| A1 | Đổi bố cục, màu, kiểu chữ, biểu tượng, thành phần cho đồng bộ toàn hệ thống | Giữ đủ thành phần bắt buộc của đề: lưới lịch 7×48, dashboard 5 thành phần (biểu đồ ngày + tuần, top 10 ứng dụng, top 10 tên miền, số lần chặn, danh sách yêu cầu của trẻ), nhật ký kiểm toán có `ip_address` và giá trị cũ → mới, checkbox đồng ý khi ghép đôi, nút "Xóa toàn bộ dữ liệu" 2 bước, dùng được trên điện thoại |
| A2 | Giao diện máy con: tông xanh ngọc/cam ấm, lời khích lệ | **Không dùng đỏ cảnh báo kiểu phần mềm gián điệp**; không dữ liệu mẫu; không nút "hoạt động mẫu" hay "ngắt ghép đôi"; mọi dữ liệu đi qua IPC (không gọi thẳng backend, không đọc thẳng SQLite, không giữ token thiết bị) |
| A3 | Chống XSS khi viết lại HTML của giao diện máy con | Mọi dữ liệu từ agent vào `innerHTML` phải qua `esc()` (xem `main_desktop_view.py`); không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền |
| A4 | Chỉ sửa **phần trình bày**; logic nằm ở `agent_controller.py`, `child_view.py`, `window_manager.py` (TV1 giữ) | Trước khi sửa `main_desktop_view.py`, **lấy bản `main` mới nhất** (vừa được sửa chống XSS, bỏ dữ liệu mẫu, thêm trạng thái yêu cầu và toast) để không ghi đè |
| A5 | Báo cáo chỉ hiển thị tên miền cấp hai và tên `.exe` (NT2) | Không đưa URL đầy đủ hoặc tiêu đề cửa sổ vào bất kỳ màn hình nào |

**Làm trên nhánh riêng** (ví dụ `ui-redesign`), `git pull origin main` trước khi hợp nhất, chạy `npx eslint .`, `npx vite build` và `python agent/test_child_view.py` trước khi đẩy lên `main`.

### B. Hệ thống lại project (không đổi hành vi)

**Trạng thái 04/11:** đã tách `ParentPortal.jsx` thành `pages/` + `layout/PortalShell.jsx` + `hooks/usePortal.js`, gom lời gọi API vào `services/ogkApi.js`, bỏ khung giả lập điện thoại và `App.css` không dùng. Không đổi đường dẫn chạy dự án.

| # | Việc | Ghi chú |
|:-:|---|---|
| B1 | Sắp xếp lại cấu trúc thư mục, tách `ParentPortal.jsx` (~2300 dòng) thành trang + component, gom lời gọi API vào `services/` | Đây là phần tái cấu trúc mà đề cho nhóm chọn backend **hoặc** frontend. Commit bắt đầu bằng `[REFACTOR-FE]` (hoặc `[REFACTOR-BE]` nếu tách `routers/`) |
| B2 | Dọn mã chết, `print()` debug, tệp tạm, tên không nhất quán | Không đổi đường dẫn mà `start_project.md`, test và readme đang dùng; nếu đổi thì sửa luôn các tệp đó |
| B3 | Cập nhật `start_project.md` và 3 readme nếu đổi cấu trúc | Đây là tài liệu cả nhóm dùng để chạy |
| B4 | Sau khi tái cấu trúc phải chạy lại toàn bộ test | `python test_backend.py` (25), `python agent/test_agent_fixes.py` (39), `test_child_view.py` (13), `e2e_with_backend.py` (25), `npx eslint .`, `npx vite build` |

### C. Tính năng nâng cao (điểm cộng, làm **sau** A và B, không phá việc bắt buộc)

Chọn trong các mục sau, ưu tiên theo giá trị trên chi phí. Việc bắt buộc còn trống (mục 1 và 2) luôn đứng trước.

| # | Ý tưởng | Ghi chú |
|:-:|---|---|
| C1 | Mã QR cho TOTP (hiện chỉ hiện khóa để nhập tay) | Cần thư viện QR ở frontend; khóa chỉ hiện trong lúc thiết lập |
| C2 | Chuỗi dữ liệu theo ngày cho biểu đồ tuần (nếu mục 1.3 phát hiện thiếu) | Thực ra là việc bắt buộc nếu thiếu |
| C3 | Endpoint trạng thái yêu cầu cho thiết bị (mục 1.2) để agent ngoại tuyến vẫn nhận được kết quả duyệt | Thống nhất với TV1 (agent đã sẵn nơi lưu trạng thái) |
| C4 | Thưởng giờ khi hoàn thành nhiệm vụ (mức "CÓ THÌ TỐT") | Cần phối hợp TV1 (`agent/readme.md` 1.3) và TV3 (giao diện) |
| C5 | Quên mật khẩu phụ huynh | Đề không yêu cầu; nếu làm thì xác minh qua email, không đặt lại khi chưa xác minh |

Tính năng mới nào xong thì **báo TV3** để đưa vào lượt kiểm thử sau (TV3 chỉ kiểm lượt đầu trên các tính năng đã có).

### D. Phân công kiểm thử (ai kiểm gì)

| Việc kiểm thử | Người làm |
|---|---|
| Test tự động của phần mình viết (`test_backend.py`, ESLint, build) | Người viết (TV2) chạy trước mỗi lần đẩy lên `main` |
| **Kiểm tra thủ công bằng tay** các mục ở mục 2 của file này và mục 2 của `agent/readme.md` | **TV3 (frontend/tester)**: xem `frontend/readme.md` mục 2B |
| Kiểm tra bằng mắt giao diện sau khi sửa (bố cục, điện thoại, thành phần bắt buộc, ảnh chụp) | **TV3** |
| Đo trên máy ảo (khóa, đếm giờ, DNS thật, ACL, RAM) | TV3 chạy, TV1 hỗ trợ |
| Sửa lỗi TV3 báo | Người viết phần đó |

---

## 4. Lịch gợi ý đến hạn chót (tự điều chỉnh)

| Thời điểm | Việc |
|---|---|
| Thứ Tư 04/11, **20:00** | **Đẩy lên `main` bản giao diện mới + cấu trúc đã hệ thống lại** (mục 3B A, B); chạy lại test sau khi gộp git; quyết định 1.2 với TV1 |
| Thứ Năm 05/11 | Mục 2 (HTTPS, IDOR, 90 ngày, thu hồi, tấn công tần suất); 1.1, 1.3 |
| Thứ Sáu 06/11, 12:00 | **Đóng băng mã.** Xong mục 3 (PRIVACY, ERD, đặc tả giao thức) |
| Thứ Sáu 06/11, 12:00 → 20:00 | Chạy lại toàn bộ test; hoàn thiện chương Server trong báo cáo; rà checklist dưới đây |
| Thứ Sáu 06/11, **22:00** | **Nộp** |

## 5. Rà soát trước khi nộp

- [ ] Không commit `*.db`, `*.db-wal`, `*.db-shm`, `__pycache__/`, `.pytest_cache/`, `.env`, `certs/`, `~$*.docx`.
- [ ] Không còn khóa bí mật ghi cứng; CORS chỉ mở `http://localhost:5173` và `http://127.0.0.1:5173`.
- [ ] Không có tên miền người lớn hay cờ bạc thật trong mã, dữ liệu mẫu và ảnh chụp.
- [ ] `/events/batch` chỉ lưu đúng 7 trường F3; `subject` là tên miền cấp hai hoặc tên `.exe`; không URL đầy đủ, không tiêu đề cửa sổ.
- [ ] Xóa `print()` debug và mã chú thích cũ.
- [ ] `python test_backend.py` đạt toàn bộ; ghi số test vào báo cáo.

## 6. Cách chạy

Xem [start_project.md](../start_project.md). Tóm tắt: `cd backend`, kích hoạt `agent\.venv`, `python -m uvicorn main:app --host 127.0.0.1 --port 8000` (backend cần `.env`; thiếu khóa bí mật thì đặt `OGK_ENV=lab`). Kiểm thử: `python test_backend.py`.
