# 🖥️ OpenGuard Kids: Backend + giao diện web (TV2): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** **Đóng băng mã 12:00 Thứ Sáu.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV2 (Backend; sửa giao diện web phụ huynh và vẽ lại giao diện máy con). Logic/IPC của máy con là việc của TV1 ([agent/readme.md](../agent/readme.md)). **Kiểm thử thủ công** do TV3 làm, nằm ở [frontend/readme.md](../frontend/readme.md) mục 2B và 2C, **không lặp lại ở đây**.
> **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md).
> Nội dung cũ của file này (bảng lỗi BE-01…BE-18 đã sửa, cấu trúc thư mục, lược đồ CSDL) còn trong lịch sử git: `git log -- backend/readme.md`. **Chỉ liệt kê việc chưa xong**; đã xong: TOTP 2 lớp cho tài khoản đã có (backend + giao diện, có QR), **NC-11a quên mật khẩu (backend + giao diện, gửi SMTP thật qua Gmail, liên kết tự khớp http/https)**, `test_backend.py` 33/33, `e2e_with_backend.py` 25/25, `.gitignore`, rà tên miền cấm.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn · NC-n = tính năng nâng cao số n. **NC-9 chưa có; NC-11b (nhiều phụ huynh) đã được nhóm quyết định TẠM HOÃN, không làm.**

**Hiện trạng:** toàn bộ BE-01…BE-18 đã được sửa. Backend có đủ: Argon2id, khóa tạm 15 phút sau 5 lần sai, giới hạn tần suất theo IP, cookie HttpOnly/SameSite=Lax + CSRF, phiên 12 giờ, logout hủy phiên, mã ghép đôi 8 ký tự hạn 10 phút, token thiết bị 15 phút + refresh, chính sách ký HMAC, nhật ký kiểm toán có `ip_address` và giá trị cũ/mới, báo cáo (`period=day|week`, top 10, số lần chặn, danh sách yêu cầu), xóa dữ liệu của trẻ, tự xóa 90 ngày, TLS, ba vai trò + chống IDOR.

> **Trạng thái 07/11 (nhánh `feature/tv2-nc`):** đã làm xong mục 1 (1.1–1.3), mục 2 (2.1–2.5), toàn bộ backend + web + giao diện máy con của NC-1…NC-8 và NC-11a, rà mục 5. Chi tiết từng việc giữ nguyên bên dưới để đối chiếu.
> - Mã mới: `routers/features.py` (nhắc nhở, nhiệm vụ, thông báo, `/device/requests`), `notify.py`, `mailer.py`; export/suggestions/`daily_series`/`hourly_series` trong `routers/reports.py`; quên mật khẩu trong `routers/auth.py`; `proxy_headers=False` + `--no-proxy-headers`.
> - Web: chuông thông báo, trang "Nhiệm vụ & Nhắc nhở", thẻ giờ tập trung (dashboard), Tải CSV + In/Lưu PDF + gợi ý + biểu đồ theo giờ (báo cáo), thẻ "Khi máy con mất mạng / Nhắc nghỉ mắt" (chính sách), QR TOTP (**thêm phụ thuộc `qrcode`**), Quên/Đặt lại mật khẩu.
> - Máy con (`main_desktop_view.py`): tab "Việc của con" (giờ tập trung, nhắc nhở có đếm ngược, nhiệm vụ "Con đã xong"), băng giờ tập trung + nhắc nhở gần nhất ở đầu cửa sổ. **Chưa chạy pywebview thật**, mới thử HTML với dữ liệu mẫu trong trình duyệt.
> - Tài liệu: [PRIVACY.md](../PRIVACY.md) mục 2b (mọi bảng, gồm 4 bảng mới); [docs/BAOCAO_SERVER.md](docs/BAOCAO_SERVER.md) gồm ERD, đặc tả giao thức có sơ đồ trình tự + mã lỗi, chương Server, bảo mật, hạn chế. **TV3 chép vào `BaoCao_Suon.md` chương 5.3, 5.5, 6.2, 7, 9.1** (TV2 không sửa tệp báo cáo của TV3).
> - "Xóa toàn bộ dữ liệu của con tôi" nay xóa cả thông báo, nhắc nhở, nhiệm vụ. CORS chỉ còn cổng 5173.

---

## 1. Còn thiếu về mã (không thuộc tính năng nâng cao)

| # | Mức | Việc | Chi tiết |
|:-:|:-:|---|---|
| 1.1 | ✅ | **Trạng thái yêu cầu của trẻ cho agent ngoại tuyến** | Agent đã xử lý phần nhận `ADD_TIME` / `REQUEST_REJECTED` qua WebSocket/heartbeat (có test đầu-cuối). Còn lại: nếu agent **ngoại tuyến** lúc phụ huynh duyệt thì lệnh nằm trong `pending_commands` (RAM, mất khi restart server, tối đa 50/thiết bị). Thêm `GET /api/v1/device/requests` (xác thực thiết bị) trả các yêu cầu đã duyệt/từ chối kèm lời nhắn; agent gọi mỗi heartbeat (báo TV1 nối). Hoặc ghi rõ hạn chế trong báo cáo |
| 1.2 | ✅ | **Chuỗi dữ liệu theo từng ngày/giờ cho biểu đồ** (đề: "biểu đồ thời lượng theo ngày và theo tuần") | `reports.py` có `period=day|week`. TV3 kiểm tra dữ liệu có đủ vẽ biểu đồ không (frontend/readme.md 2B-II). Nếu chỉ có tổng, thêm chuỗi theo ngày/giờ (`daily_series`, `hourly_series`). Cũng là nền cho NC-3 và NC-8 |
| 1.3 | ✅ | Nếu TV3 phát hiện `ip_address` trong nhật ký kiểm toán tin `X-Forwarded-For` do client gửi thì sửa: chỉ tin header khi chạy sau proxy được khai báo | |

## 2. Tài liệu (phần Backend)

| # | Mức | Việc |
|:-:|:-:|---|
| 2.1 | ✅ | **PRIVACY.md:** bảng sự kiện 7 trường đã đủ 4 cột (trường ↔ mục đích ↔ thời hạn ↔ ai xem). Rà các bảng còn lại (`users`, `children`, `devices`, token, `audit_logs`, `unlock_requests`) và **các bảng mới của tính năng nâng cao** (`reminders`, `tasks`, `notifications`, `password_resets`): trường nào không giải thích được mục đích thì **loại khỏi lược đồ** |
| 2.2 | ✅ | **Đặc tả giao thức** cho báo cáo: ghép đôi, heartbeat 60 giây, lệnh khẩn qua WebSocket, ngoại tuyến + `idempotency_key` (lô ≤ 500 sự kiện), chính sách hết hạn. Kèm sơ đồ trình tự, mã lỗi. Thêm các lệnh/endpoint mới ở mục 3.0. Chương 5.5 của `BaoCao_Suon.md` |
| 2.3 | ✅ | Viết chương Server trong báo cáo (xác thực, phiên, thiết bị, phân quyền, chính sách + HMAC, kiểm toán, 90 ngày, TLS, thông báo, nhiệm vụ). Chương 6.2 và 7 của `BaoCao_Suon.md` |
| 2.4 | ✅ | Nêu **hạn chế đã biết** trong báo cáo: phiên và hàng đợi lệnh nằm trong RAM (restart server mất, BE-16); dev chạy HTTP thì cookie `Secure` không dùng được. một trẻ chỉ thuộc một tài khoản phụ huynh (đúng đề: 1 phụ huynh : n trẻ : m thiết bị); **nhiều phụ huynh cho một trẻ** đưa vào hướng phát triển |
| 2.5 | ✅ | **ERD** từ `models.py` (8 bảng + bảng mới) cho báo cáo |

## 3. Tính năng nâng cao

> **Thứ tự ưu tiên và quy tắc cắt** (còn ~2,5 ngày): làm theo bậc, xong bậc trước mới sang bậc sau. Mục nào chưa xong lúc **12:00 Thứ Sáu** thì cắt và ghi vào "hướng phát triển" của báo cáo; không để tính năng dang dở lọt vào bản nộp.
> - **Bậc A (rẻ, rủi ro thấp):** NC-1, NC-2, NC-3, NC-5, NC-8.
> - **Bậc B (có cả agent + giao diện):** NC-4, NC-6, NC-7.
> - **Bậc C (rủi ro cao):** NC-10 (agent, chỉ máy ảo). NC-11a (quên mật khẩu) **đã xong**, xem ghi chú dưới.
> - **Tạm hoãn:** NC-11b (nhiều phụ huynh).
> Tính năng nào xong thì **báo TV3** để đưa vào kiểm thử lượt 2 (frontend/readme.md 2C). Mỗi tính năng có **test tự động** trong `test_backend.py` (gồm kiểm tra phân quyền/IDOR cho endpoint mới) trước khi báo.

### 3.0 Hợp đồng API (chốt tối 04/11, backend ↔ agent ↔ giao diện làm song song theo bảng này)

**Chính sách** (`PUT/GET /policy/{child_id}`, **nằm trong chữ ký HMAC**): thêm 4 trường, thiếu thì dùng mặc định.

| Trường | Kiểu / khoảng | Mặc định | Dùng cho |
|---|---|:-:|---|
| `offline_weekday_limit_minutes` | int 0–1440 | 30 | NC-1: giải trí tối đa ngày thường khi mất kết nối quá hạn |
| `offline_weekend_limit_minutes` | int 0–1440 | 45 | NC-1: cuối tuần |
| `break_reminder_minutes` | int 0–180 (0 = tắt) | 0 | NC-4: nhắc nghỉ sau chừng này phút dùng liên tục |
| `break_length_minutes` | int 1–30 | 5 | NC-4: khoảng nghỉ được coi là đã nghỉ |

Agent tính HMAC trên mọi khóa nhận được (trừ `hmac_signature`, `updated_at`, ...), nên trường mới tự được ký nếu backend ký đúng; **bắt buộc có test hồi quy HMAC** (chính sách mới ký đúng được nhận; sửa tay bị từ chối; chính sách cũ thiếu trường vẫn nhận).

**Lệnh khẩn** (`POST /commands/{child_id}/urgent`, thêm vào danh sách cho phép, kiểm tra kiểu `payload`, ghi `audit_logs`): `FOCUS_START {minutes: 5–240, reason?: ≤120}`, `FOCUS_STOP {}`. Lệnh WebSocket đẩy xuống (không cần endpoint): `SYNC_REMINDERS`, `SYNC_TASKS`.

**Nhắc nhở** (NC-4, chỉ loại do phụ huynh tạo; loại do trẻ tạo **chỉ lưu trên máy trẻ**, không có ở server):

| Endpoint | Ai gọi | Ghi chú |
|---|---|---|
| `POST /api/v1/reminders/{child_id}` `{title ≤60, due_in_minutes 1–1440, remind_before_minutes: [10,5,1]}` | Phụ huynh | 201; đẩy `SYNC_REMINDERS`; ghi audit |
| `GET /api/v1/reminders/{child_id}` · `DELETE /api/v1/reminders/{child_id}/{id}` | Phụ huynh | Chống IDOR |
| `GET /api/v1/device/reminders` | Agent (token thiết bị) | Chỉ nhắc nhở ACTIVE của đúng trẻ |

**Nhiệm vụ + thưởng giờ** (NC-7): `tasks` (`id`, `child_id`, `title ≤80`, `reward_minutes 1–120`, `status` ASSIGNED / CLAIMED / APPROVED / REJECTED, `parent_note`, thời gian).

| Endpoint | Ai gọi | Ghi chú |
|---|---|---|
| `POST /api/v1/tasks/{child_id}` · `GET` · `DELETE /api/v1/tasks/{child_id}/{id}` | Phụ huynh | Tạo xong đẩy `SYNC_TASKS` |
| `POST /api/v1/tasks/{child_id}/{id}/review` `{status: APPROVED|REJECTED, note}` | Phụ huynh | Chỉ khi CLAIMED, cập nhật có điều kiện như `review_unlock_request` (chống duyệt hai lần, BE-05). APPROVED: ghi sự kiện `override_granted`, đẩy `ADD_TIME {minutes: reward, task_id, parent_note}`, sinh thông báo |
| `GET /api/v1/device/tasks` · `POST /api/v1/device/tasks/{id}/claim` `{note?}` | Agent | Claim chỉ với nhiệm vụ ASSIGNED của đúng trẻ; sinh thông báo cho phụ huynh |

**Thông báo cho phụ huynh** (NC-5): bảng `notifications` (`id`, `parent_id`, `child_id`, `kind`, `message`, `created_at`, `read_at`). `kind`: `CHILD_REQUEST`, `TASK_CLAIMED`, `DEVICE_OFFLINE` (không có heartbeat > 10 phút sau khi từng trực tuyến), `CLOCK_TAMPER` (sự kiện `quota_warning` với `subject` = `clock_tamper_detected`), `AGENT_STOPPED` (`agent_stopping`), `POLICY_EXPIRED` (`offline_expired`). Chống lặp: tối đa 1 thông báo mỗi (thiết bị, `kind`) mỗi giờ. Endpoint: `GET /api/v1/notifications?unread=1`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`. Email: mô-đun `mailer.py` dùng SMTP nếu có biến môi trường, **mặc định chỉ ghi vào `backend/outbox/` (đã `.gitignore`) và log**, dùng chung cho NC-11.

**Gợi ý chính sách** (NC-8): `GET /api/v1/reports/{child_id}/suggestions` → `[{id, text, evidence, patch}]`. `patch` là phần chính sách đề xuất; phụ huynh bấm "Áp dụng" thì giao diện gọi `PUT /policy` bình thường (nên có audit). Thống kê đơn giản (trung bình 7 ngày so với hạn mức, ngày vượt, khung giờ dùng nhiều nhất), **không dùng AI**, chỉ từ dữ liệu sự kiện đã có và tôn trọng NT2.

**Xuất báo cáo** (NC-3): `GET /api/v1/reports/{child_id}/export?period=day|week&format=csv` (UTF-8 có BOM để Excel đọc tiếng Việt). Chỉ tên miền cấp hai/tên `.exe` (NT2). PDF làm ở giao diện (trang in `window.print()` hoặc thư viện nhẹ), không thêm phụ thuộc nặng ở server.

**Quên mật khẩu** (NC-11a, backend): `POST /auth/password/forgot {email}` (luôn trả 202 như nhau, không lộ email có tồn tại; giới hạn tần suất), `POST /auth/password/reset {token, new_password, totp_code?}` (token ngẫu nhiên 32 byte, **chỉ lưu băm**, sống 30 phút, dùng một lần; đặt lại xong hủy mọi phiên, mở khóa tạm; **nếu bật TOTP thì bắt buộc mã TOTP** để không vượt được 2 lớp). Thư gửi qua `mailer.py`.

> **Ghi chú từ TV1 (agent đã cài đặt xong, chi tiết ở [agent/readme.md](../agent/readme.md) mục 1):** (1) 4 trường chính sách mới phải **có trong gói trả về và trong phần ký**; (2) `GET /device/reminders` trả `{items:[{id,title,due_ts|due_at,remind_before_minutes}]}`; `GET /device/tasks` trả `{items:[{id,title,reward_minutes,status,parent_note}]}`; claim trả 200/201/409; duyệt gửi `ADD_TIME {minutes, task_id, parent_note}`, từ chối chỉ cần `status=REJECTED` + `parent_note` trong danh sách; (3) `/events/batch` **không được từ chối** các `subject` `clock_tamper_detected`, `agent_stopping`, `offline_expired`, `break_reminder`, `focus_start`, `focus_end` (type `quota_warning`); (4) endpoint chưa có thì agent bỏ qua êm (404), nên backend có thể giao từng phần.

> **NC-11a Quên mật khẩu: ĐÃ XONG (backend + giao diện).** `POST /auth/password/forgot` (luôn 202, giới hạn 5/phút/IP, mỗi tài khoản cách nhau 60 giây), `GET /auth/password/reset/check?token=`, `POST /auth/password/reset`. Token 32 byte ngẫu nhiên, **chỉ lưu băm SHA-256** (bảng `password_resets`), sống 30 phút, dùng một lần; yêu cầu mới thì hủy token cũ; đặt lại xong hủy mọi phiên cũ, mở khóa tạm; tài khoản bật TOTP phải nhập mã (sai quá 5 lần thì hủy token). Gửi thư ở tác vụ nền (`mailer.py`). **Cấu hình email:** đặt `OGK_SMTP_HOST` (+ `OGK_SMTP_PORT`, `OGK_SMTP_USER`, `OGK_SMTP_PASSWORD`, `OGK_SMTP_FROM`, `OGK_SMTP_SECURITY=starttls|ssl|none`) để gửi thật; **không đặt thì thư được ghi vào `backend/outbox/*.txt`** (mở tệp lấy liên kết, đã `.gitignore`). `OGK_PUBLIC_WEB_URL` (mặc định `http://localhost:5173`) là địa chỉ web trong liên kết; `OGK_CORS_ORIGINS` thêm địa chỉ web triển khai (Netlify) vào danh sách CORS. Kiểm tra bằng `python mailer.py check` / `python mailer.py send <email>`; mẫu cấu hình ở `backend/.env.example`. **Demo local:** `python mailer.py setup` (nhập Gmail + mật khẩu ứng dụng, ghi `.env`, gửi thư thử); liên kết trong thư tự dùng `http://` hoặc `https://localhost:5173` theo kết nối thật (không tin header Host/Origin, chống đầu độc liên kết); thư có bản HTML (nút bấm, mọi giá trị đã thoát ký tự) kèm bản chữ; SMTP lỗi thì thư vẫn lưu vào `backend/outbox` (tắt bằng `OGK_MAIL_FALLBACK_OUTBOX=0` khi chạy thật); `OGK_RESET_COOLDOWN_SECONDS` đổi khoảng chờ giữa hai thư (mặc định 60). Giao diện: `frontend/src/components/PasswordRecovery.jsx` + nút "Quên mật khẩu?" ở `pages/AuthPage.jsx`; liên kết có dạng `/?reset=<token>` và token được xóa khỏi thanh địa chỉ ngay khi mở.

> **HTTPS (F5): ĐÃ CẤU HÌNH, kiểm chứng thật ngày 05/11.** Backend chạy TLS 1.2+ khi có `certs/` (`python gen_cert.py` rồi `python main.py` → `https://127.0.0.1:8443`); web chạy `npm run dev:https`; agent ghim chứng chỉ bằng `OGK_PINNED_CERT_SHA256` (pin đúng nhận 200, pin sai bị từ chối `CertificatePinningError`). Middleware ngoài cùng trong `main.py` thêm header cho mọi phản hồi: `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`; riêng `/api/`: `Content-Security-Policy: default-src 'none'`, `Cache-Control: no-store`; **HSTS chỉ khi kết nối là HTTPS** và không gửi cho tên `localhost` (trình duyệt nhớ HSTS theo tên miền, sẽ ép mọi cổng localhost sang HTTPS). `OGK_REQUIRE_HTTPS=1` ép HTTPS bằng chuyển hướng 308 (đổi cổng đích bằng `OGK_HTTPS_PORT`); `OGK_HSTS_MAX_AGE` đổi thời hạn HSTS; chạy sau proxy giải mã TLS thì đặt `OGK_COOKIE_SECURE=1`. Cookie phiên qua HTTPS có `HttpOnly; Secure; SameSite=Lax`. Bản triển khai web dùng `frontend/public/_headers` (CSP, HSTS...). **Hạn chế đã biết (ghi vào báo cáo):** chứng chỉ tự ký nên trình duyệt cảnh báo lần đầu; agent khi ghim chứng chỉ chỉ so vân tay SHA-256, không kiểm tra tên máy chủ (an toàn nếu vân tay đúng, vì chứng chỉ được chọn đích danh); proxy của Vite dùng `secure:false` chỉ để chấp nhận chứng chỉ tự ký của chính máy chủ API cùng máy.

### 3.1 Việc của Backend

| # | Tính năng | Việc | Test tự động bắt buộc |
|:-:|---|---|---|
| NC-1 | Mức an toàn khi mất kết nối | `schemas.py`, `models.py`, `routers/policy.py`: 2 trường mới (kiểm khoảng), đưa vào `build_signable_policy_payload` và `serialize_policy_response`; migration cho CSDL cũ (cột có mặc định) | Lưu/đọc đúng; ngoài khoảng bị 422; chữ ký HMAC khớp phía agent |
| NC-3 | Xuất báo cáo CSV | Endpoint export (3.0), dựng từ cùng dữ liệu `summary`; chống IDOR | Đúng cột, đúng dòng; child khác 403/404; không có URL/tiêu đề cửa sổ |
| NC-4 | Nhắc nhở của phụ huynh + nhắc nghỉ | Bảng `reminders` + 4 endpoint (3.0) + `SYNC_REMINDERS`; 2 trường `break_*` trong chính sách | CRUD + IDOR; thiết bị chỉ thấy của mình; thu hồi thiết bị thì bị từ chối |
| NC-5 | Thông báo cho phụ huynh | Bảng `notifications`, các điểm sinh thông báo (tạo yêu cầu, claim nhiệm vụ, sự kiện clock_tamper/agent_stopping/offline_expired trong `/events/batch`, tác vụ nền quét thiết bị mất heartbeat > 10 phút), chống lặp 1 giờ, `mailer.py` | Mỗi `kind` sinh đúng một thông báo; không lặp; chỉ chủ nhân đọc được; đánh dấu đã đọc |
| NC-6 | Chế độ tập trung | Cho phép `FOCUS_START` / `FOCUS_STOP` trong lệnh khẩn (kiểm `minutes`, giới hạn tần suất), audit, đẩy WebSocket | Kiểu sai bị 422; child-view không gọi được; tới agent < 5 giây (e2e) |
| NC-7 | Nhiệm vụ + thưởng giờ | Bảng `tasks`, endpoint phụ huynh + thiết bị (3.0), duyệt có điều kiện chống duyệt hai lần, `ADD_TIME` kèm `task_id`, `SYNC_TASKS` | Vòng đời đầy đủ; duyệt hai lần 409; trẻ không claim được nhiệm vụ của trẻ khác; thưởng đúng số phút |
| NC-8 | Gợi ý chính sách | Endpoint suggestions (3.0): 3 đến 5 quy tắc đơn giản có `evidence` | Dữ liệu mẫu cho ra đúng gợi ý; trẻ không có dữ liệu thì danh sách rỗng |

### 3.2 Việc giao diện (TV2: web phụ huynh `frontend/src/` và vẽ giao diện máy con `agent/tray_ui/Desktop_ui/`)

Giao diện máy con: **TV1 cung cấp dữ liệu qua IPC** (agent/readme.md mục 1); TV2 vẽ. Phải giữ các ràng buộc ở mục 3.3.

| # | Tính năng | Web phụ huynh | Giao diện máy con |
|:-:|---|---|---|
| NC-1 | Mức an toàn khi mất kết nối | Ô "Khi máy mất kết nối quá 7 ngày, giải trí tối đa ___ phút (ngày thường / cuối tuần)" trong trang chính sách, kèm giải thích | Dòng thông tin "Khi mất kết nối, Bố/Mẹ cho phép X phút" (từ `/ipc/status`) |
| NC-2 | **Mã QR cho TOTP** | `TotpSettings.jsx`: dựng mã QR từ `totp_uri` (thư viện QR nhẹ, ví dụ `qrcode`), giữ ô khóa nhập tay; khóa/QR chỉ hiện trong lúc thiết lập, không lưu trong trình duyệt | |
| NC-3 | Xuất báo cáo | Nút "Tải CSV" (gọi export) và "In / Lưu PDF" (trang in gọn, ẩn thanh điều hướng) ở trang báo cáo | |
| NC-4 | Nhắc nhở + nhắc nghỉ | Mục "Nhắc nhở": tạo/xóa nhắc nhở cho con ("còn N phút cho việc ___"); cấu hình nhắc nghỉ (sau ___ phút, nghỉ ___ phút) | Khung "Nhắc nhở của con": danh sách có đếm ngược ("Còn 25 phút: Làm bài Toán"), nút "Con đã xong", form tự đặt nhắc nhở (ghi rõ "chỉ trên máy này"); nhắc nhở của Bố/Mẹ không xóa được |
| NC-5 | Thông báo | Chuông + số chưa đọc ở thanh trên; danh sách thông báo, đánh dấu đã đọc | |
| NC-6 | Chế độ tập trung | Nút "Bắt đầu giờ tập trung" (chọn 15/30/60 phút hoặc nhập) và "Dừng" ở trang lệnh khẩn | Ô trạng thái "Đang giờ tập trung đến HH:MM" với đếm ngược; nút "Con muốn tập trung" (chọn phút); lý do chặn nêu rõ do chế độ tập trung và ai đặt |
| NC-7 | Nhiệm vụ + thưởng giờ | Trang "Nhiệm vụ": tạo/xóa nhiệm vụ (+phút thưởng), danh sách chờ duyệt (Duyệt/Từ chối + lời nhắn) | Danh sách nhiệm vụ của con, nút "Con đã xong" , hiển thị "Đã duyệt: +15 phút" hoặc lời nhắn từ chối |
| NC-8 | Gợi ý chính sách | Thẻ "Gợi ý" trong dashboard: văn bản + bằng chứng + nút "Áp dụng" (mở xác nhận trước khi `PUT /policy`) | |

### 3.3 Sửa giao diện toàn hệ thống và hệ thống lại project

> **Hạn: 20:00 tối Thứ Tư 04/11** đẩy lên `main` bản giao diện mới + cấu trúc đã hệ thống lại, để TV3 có bản cố định kiểm thử lượt 1. **Tính năng nâng cao làm sau mốc này**, không chen vào bản TV3 đang test (làm trên nhánh riêng, hợp nhất khi xong từng mục).

**A. Sửa giao diện toàn hệ thống** (cho khác bản demo của thầy; **chỉ đổi trình bày, không đổi hành vi**). Phạm vi: web phụ huynh `frontend/src/` và giao diện máy con (HTML/CSS trong `Desktop_ui/`).

**Trạng thái 04/11:** đã xong web phụ huynh (thanh điều hướng ngang tông navy/indigo, bảng màu ở `frontend/src/index.css`) và tông màu máy con (`Desktop_ui/child_theme.py`: xanh ngọc/cam ấm, không còn đỏ). Thêm top 10 tên miền và số lần chặn vào trang báo cáo vì trước đó chưa hiển thị. **Chưa chạy pywebview thật**, TV3 kiểm tra bằng mắt.


| # | Việc | Ràng buộc phải giữ |
|:-:|---|---|
| A1 | Đổi bố cục, màu, kiểu chữ, biểu tượng, thành phần cho đồng bộ toàn hệ thống | Giữ đủ thành phần bắt buộc của đề: lưới lịch 7×48, dashboard 5 thành phần (biểu đồ ngày + tuần, top 10 ứng dụng, top 10 tên miền, số lần chặn, danh sách yêu cầu của trẻ), nhật ký kiểm toán có `ip_address` và giá trị cũ → mới, checkbox đồng ý khi ghép đôi, nút "Xóa toàn bộ dữ liệu" 2 bước, dùng được trên điện thoại. **Chừa chỗ** cho các màn hình mới ở mục 3.2 |
| A2 | Giao diện máy con: tông xanh ngọc/cam ấm, lời khích lệ | **Không dùng đỏ cảnh báo kiểu phần mềm gián điệp**; không dữ liệu mẫu; không nút "hoạt động mẫu" hay "ngắt ghép đôi"; mọi dữ liệu đi qua IPC (không gọi thẳng backend, không đọc thẳng SQLite, không giữ token thiết bị) |
| A3 | Chống XSS khi viết lại HTML của giao diện máy con | Mọi dữ liệu từ agent vào `innerHTML` phải qua `esc()` (xem `main_desktop_view.py`); tiêu đề nhắc nhở/nhiệm vụ là **văn bản tự do** nên càng phải thoát; không `dangerouslySetInnerHTML` với lý do của trẻ hoặc tên miền |
| A4 | Chỉ sửa **phần trình bày**; logic nằm ở `agent_controller.py`, `child_view.py`, `window_manager.py` (TV1 giữ) | Trước khi sửa `main_desktop_view.py`, **lấy bản `main` mới nhất** (vừa được sửa chống XSS, bỏ dữ liệu mẫu, thêm trạng thái yêu cầu và toast) để không ghi đè |
| A5 | Báo cáo chỉ hiển thị tên miền cấp hai và tên `.exe` (NT2) | Không đưa URL đầy đủ hoặc tiêu đề cửa sổ vào bất kỳ màn hình nào |

**Làm trên nhánh riêng** (ví dụ `ui-redesign`), `git pull origin main` trước khi hợp nhất, chạy `npx eslint .`, `npx vite build` và `python agent/test_child_view.py` trước khi đẩy lên `main`.

**B. Hệ thống lại project** (không đổi hành vi)

**Trạng thái 04/11:** đã tách `ParentPortal.jsx` thành `pages/` + `layout/PortalShell.jsx` + `hooks/usePortal.js`, gom lời gọi API vào `services/ogkApi.js`, bỏ khung giả lập điện thoại và `App.css` không dùng. Không đổi đường dẫn chạy dự án.

| # | Việc | Ghi chú |
|:-:|---|---|
| B1 | Sắp xếp lại cấu trúc thư mục, tách `ParentPortal.jsx` (~2300 dòng) thành trang + component, gom lời gọi API vào `services/` | Phần tái cấu trúc mà đề cho nhóm chọn backend **hoặc** frontend. Commit bắt đầu bằng `[REFACTOR-FE]` (hoặc `[REFACTOR-BE]` nếu tách `routers/`). Việc này làm **trước** các màn hình mới để không phải làm hai lần |
| B2 | Dọn mã chết, `print()` debug, tệp tạm, tên không nhất quán | Không đổi đường dẫn mà `start_project.md`, test và readme đang dùng; nếu đổi thì sửa luôn các tệp đó |
| B3 | Cập nhật `start_project.md` và 3 readme nếu đổi cấu trúc | Tài liệu cả nhóm dùng để chạy |
| B4 | Chạy lại toàn bộ test sau tái cấu trúc | `python test_backend.py` (42), `python agent/test_agent_fixes.py` (39), `test_child_view.py` (13), `e2e_with_backend.py` (25), `npx eslint .`, `npx vite build` |

### 3.4 Phân vùng tệp và quy tắc tránh xung đột git (TV1, TV2, TV3 đều đọc)

Xung đột chỉ xảy ra khi hai người sửa **cùng một tệp** (nhất là cùng vùng dòng) giữa hai lần đồng bộ. Cách chia ở trên đã tách theo tệp, nhưng **không thể loại bỏ hoàn toàn**; các điểm nóng và cách xử lý:

| Vùng tệp | Chủ sở hữu duy nhất | Người khác |
|---|---|---|
| `agent/` trừ `tray_ui/Desktop_ui/main_desktop_view.py`, `mini_tray_view.py` (logic: `service.py`, `sync_client/`, `local_cache/`, `process_monitor/`, `dns_proxy/`, `tray_ui/tray_manager.py`, `child_view.py`, `agent_controller.py`, `window_manager.py`, `desktop_ui.py`) | **TV1** | TV2 không sửa. Cần gì thì báo TV1 |
| `agent/tray_ui/Desktop_ui/main_desktop_view.py`, `mini_tray_view.py` (HTML/CSS/JS giao diện máy con) | **TV2** | TV1 không sửa; nếu cần thêm trường dữ liệu thì thêm ở `child_view.py` và báo TV2 |
| `backend/` (`models.py`, `schemas.py`, `routers/*`, `security.py`, `ws_manager.py`, `mailer.py` mới, `test_backend.py`) | **TV2** | TV1 không sửa. Cần đổi hợp đồng thì sửa mục 3.0 **sau khi thống nhất** |
| `frontend/src/` | **TV2** | TV3 không sửa mã, chỉ báo lỗi |
| `tools/acceptance/`, `BaoCao_*`, `frontend/readme.md` | **TV3** | |
| `agent/readme.md` | TV1 | |
| `backend/readme.md` | TV2 | |
| `start_project.md`, `.gitignore`, `agent/requirements.txt` | Ai cần thì sửa **một dòng, commit riêng, đẩy ngay** | Thêm thư viện: nói trong nhóm trước |

Điểm nóng cần phối hợp thật (hai người cùng chạm một chức năng dù khác tệp):
1. **Hợp đồng 3.0** (chính sách, lệnh, endpoint) và các readme dùng chung: sửa nhỏ, commit ngay, `git pull` trước khi sửa.
2. **`ParentPortal.jsx` và tái cấu trúc (B1) của TV2**: tái cấu trúc đổi tên/di chuyển tệp nên xung đột với mọi sửa đổi cùng tệp. TV2 làm B1 **trước** các màn hình mới, đẩy lên `main` một lần (20:00 tối nay), sau đó không ai khác đụng `frontend/src/`.
3. **`e2e_with_backend.py` (TV1)** chạy backend thật nên **hỏng khi backend đổi** (không phải xung đột git, nhưng báo lỗi chéo). TV2 chạy nó trước khi đẩy backend; TV1 chạy `test_backend.py` trước khi đẩy agent.
4. **Chính sách có thêm trường (NC-1, NC-4)**: backend và agent phải nâng cấp **cùng lúc** (HMAC); đẩy chung trong cùng buổi và thử `e2e_with_backend.py`.

Quy tắc làm việc:
- **Mỗi người một nhánh** (`feature/<tên>-<nc>`), hợp nhất vào `main` theo từng tính năng nhỏ, không đẩy một cục lớn cuối ngày.
- **Trước khi bắt đầu và trước khi đẩy:** `git pull origin main`. Trước khi đẩy: chạy test của phần mình.
- **Không định dạng lại cả tệp** (đổi dấu cách, xuống dòng, sắp xếp import hàng loạt) và không để trình soạn thảo tự format khi lưu ở tệp người khác sở hữu; đây là nguồn xung đột vô nghĩa.
- Commit nhỏ, thông điệp mô tả rõ (ví dụ `feat(agent): NC-6 chế độ tập trung`).
- Xung đột vẫn xảy ra thì: không chọn bừa "giữ của tôi"; hỏi chủ sở hữu tệp, giữ bản của họ rồi áp lại thay đổi của mình.

## 4. Lịch gợi ý đến hạn chót (tự điều chỉnh)

| Thời điểm | Việc |
|---|---|
| Thứ Tư 04/11, **20:00** | **Đẩy lên `main` bản giao diện mới + cấu trúc đã hệ thống lại** (3.3 A, B); **chốt hợp đồng 3.0 với TV1** (đổi gì thì sửa luôn mục 3.0 và báo) |
| Thứ Tư 04/11, tối | Backend NC-1 (nhỏ nhất), khung bảng/endpoint cho NC-4, NC-7 để TV1 nối |
| Thứ Năm 05/11, sáng | Bậc A: NC-1, NC-3, NC-5, NC-8 (backend) + NC-2, NC-3, NC-5 (giao diện) |
| Thứ Năm 05/11, chiều | Bậc B: NC-4, NC-6, NC-7 (backend + giao diện, kiểm cùng TV1); **đẩy bản cho TV3 kiểm thử lượt 2 trước 18:00** |
| Thứ Năm 05/11, tối | Bậc C: chạy thử NC-10 trên máy ảo (agent); sửa lỗi TV3 báo |
| Thứ Sáu 06/11, 12:00 | **Đóng băng mã.** Xong mục 2 (PRIVACY, ERD, đặc tả giao thức). Mục chưa xong → "hướng phát triển" |
| Thứ Sáu 06/11, 12:00 → 20:00 | Chạy lại toàn bộ test; hoàn thiện chương Server trong báo cáo; rà checklist dưới đây |
| Thứ Sáu 06/11, **22:00** | **Nộp** |

## 5. Rà soát trước khi nộp

- [x] Không commit `*.db`, `*.db-wal`, `*.db-shm`, `__pycache__/`, `.pytest_cache/`, `.env`, `certs/`, `backend/outbox/`, `~$*.docx`.
- [x] Không còn khóa bí mật ghi cứng; CORS chỉ mở `http://localhost:5173` và `http://127.0.0.1:5173`.
- [x] Không có tên miền người lớn hay cờ bạc thật trong mã, dữ liệu mẫu và ảnh chụp.
- [x] `/events/batch` chỉ lưu đúng 7 trường F3; `subject` là tên miền cấp hai hoặc tên `.exe` (hoặc mã ngắn); không URL đầy đủ, không tiêu đề cửa sổ. **Nhắc nhở và nhiệm vụ không đi qua kênh sự kiện này.**
- [x] Token đặt lại mật khẩu chỉ lưu dạng băm (lời mời phụ huynh thuộc NC-11b, đã hoãn); không ghi token/mật khẩu vào log.
- [x] Xóa `print()` debug và mã chú thích cũ (`demo_flow.py` in ra có chủ đích, là kịch bản demo).
- [x] `python test_backend.py` đạt toàn bộ (33/33); đã ghi số test vào `docs/BAOCAO_SERVER.md`.

## 6. Cách chạy

Xem [start_project.md](../start_project.md). Tóm tắt: `cd backend`, kích hoạt `agent\.venv`, `python -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers` (backend cần `.env`; thiếu khóa bí mật thì đặt `OGK_ENV=lab`). Kiểm thử: `python test_backend.py`.
