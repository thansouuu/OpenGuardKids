# OGK-Server: nội dung cho báo cáo (phần TV2)

> Tệp này do TV2 viết để TV3 chép vào `baocao/BaoCao_Suon.md` / `baocao/BaoCao_OpenGuardKids.tex` (TV3 giữ hai tệp đó).
> Ánh xạ: mục 1 → **5.3 (ERD)**, mục 2 → **5.5 (giao thức)**, mục 3 → **6.2 (Server)**, mục 4 → **7.2 / 7.3**, mục 5 → **9.1 (hạn chế)**.
> Số liệu và tên trường lấy trực tiếp từ mã nguồn (`backend/app/models.py`, `app/api/*.py`) tại nhánh `feature/tv2-nc`.

---

## 1. Mô hình dữ liệu (ERD)

12 bảng, SQLite chế độ WAL, bật khóa ngoại (`PRAGMA foreign_keys=ON`). Quan hệ cốt lõi đúng đề: **1 phụ huynh : n trẻ : m thiết bị**, mỗi trẻ một chính sách. Xóa một trẻ thì mọi dữ liệu của trẻ bị xóa dây chuyền (`ON DELETE CASCADE`).

```mermaid
erDiagram
    users ||--o{ children : "quản lý"
    users ||--o{ notifications : "nhận"
    users ||--o{ password_resets : "yêu cầu"
    users |o--o{ audit_logs : "thực hiện"
    children ||--o{ devices : "dùng"
    children ||--|| policies : "có"
    children ||--o{ enrollment_codes : "ghép đôi bằng"
    children ||--o{ events : "phát sinh"
    children ||--o{ unlock_requests : "gửi"
    children ||--o{ audit_logs : "được ghi"
    children ||--o{ reminders : "được nhắc"
    children ||--o{ tasks : "được giao"
    children ||--o{ notifications : "liên quan"
    devices ||--o{ events : "gửi"
    devices ||--o{ unlock_requests : "gửi từ"
    devices |o--o{ tasks : "báo xong từ"

    users { int id PK
            string email UK
            string password_hash "Argon2id"
            string full_name
            string role
            int failed_login_attempts
            datetime locked_until
            string totp_secret "AES-GCM, có thể rỗng" }
    children { int id PK
               int parent_id FK
               string child_name
               int birth_year
               string age_group
               string child_view_token }
    devices { string id PK
              int child_id FK
              string device_name
              string device_fingerprint
              string refresh_token_hash
              string shared_hmac_secret_enc "AES-GCM"
              bool is_revoked
              bool is_online
              datetime last_heartbeat_at
              int policy_version_ack
              int entertainment_used_sec
              int study_used_sec }
    enrollment_codes { int id PK
                       int child_id FK
                       string code "8 ký tự, 10 phút"
                       bool consent_confirmed
                       datetime expires_at
                       bool is_used }
    policies { string id PK
               int child_id FK
               int version
               int weekday_limit_minutes
               int weekend_limit_minutes
               text weekly_schedule_json "7x48"
               text app_rules_json
               text web_categories_json
               int offline_weekday_limit_minutes "NC-1"
               int offline_weekend_limit_minutes "NC-1"
               int break_reminder_minutes "NC-4"
               int break_length_minutes "NC-4"
               string hmac_signature }
    events { int id PK
             string idempotency_key UK
             int ts
             string device_id FK
             int child_id FK
             string type
             string subject
             int duration_sec
             string policy_id }
    unlock_requests { int id PK
                      string device_id FK
                      int child_id FK
                      string request_type
                      string subject
                      text reason
                      string status
                      text parent_response_note }
    audit_logs { int id PK
                 int child_id FK
                 int actor_id FK
                 string actor_name
                 string ip_address
                 string action
                 text old_value_json
                 text new_value_json
                 datetime timestamp }
    reminders { int id PK
                int child_id FK
                string title "<=60"
                datetime due_at
                text remind_before_json }
    tasks { int id PK
            int child_id FK
            string title "<=80"
            int reward_minutes "1-120"
            string status
            string child_note
            string parent_note
            string claimed_device_id FK }
    notifications { int id PK
                    int parent_id FK
                    int child_id FK
                    string device_id
                    string kind
                    string message
                    datetime read_at }
    password_resets { int id PK
                      int user_id FK
                      string token_hash UK "SHA-256"
                      datetime expires_at
                      datetime used_at }
```

Bảng `policies` (cột `curfew_*`, `app_budgets_json`, `safesearch_enabled`, `custom_blacklist_json`, `custom_whitelist_json`, `updated_at`) và các cột thời gian `created_at` / `reviewed_at` / `claimed_at` được lược bớt trong hình cho gọn; danh sách đầy đủ ở `models.py`. CSDL cũ được nâng cấp tự động khi khởi động: `init_db()` thêm 4 cột NC-1/NC-4 vào `policies` nếu thiếu (`database.py`, `_add_missing_columns`).

---

## 2. Đặc tả giao thức (chương 5.5)

Quy ước chung:
- Mọi API dưới `/api/v1`, JSON UTF-8. Có chứng chỉ thì chạy HTTPS cổng 8443 (TLS ≥ 1.2), không có thì HTTP 8000 (chỉ khi phát triển).
- **Phụ huynh** xác thực bằng cookie phiên HttpOnly + header `X-CSRF-Token` cho mọi lệnh ghi. **Thiết bị** dùng `Authorization: Bearer <access token 15 phút>`. **Màn hình trẻ trên web** (child-view) dùng `X-Child-View-Token`, chỉ đọc.
- Lỗi trả `{"detail": "..."}` (422 trả mảng `[{loc, msg}]`). Bảng mã lỗi dùng chung ở mục 2.8.

### 2.1 Ghép đôi thiết bị

```mermaid
sequenceDiagram
    actor P as Phụ huynh (web)
    participant S as OGK-Server
    participant A as OGK-Agent (máy trẻ)
    P->>S: POST /enroll/generate-code {child_id, consent_confirmed: true}
    S-->>P: 201 {code: "K7Q2M9XD", expires_in_seconds: 600}
    Note over P,A: Phụ huynh đọc mã cho trẻ / nhập trên máy trẻ
    A->>S: POST /enroll/pair {code, device_name, device_fingerprint}
    S->>S: kiểm mã (tồn tại, chưa dùng, < 10 phút), đánh dấu đã dùng
    S-->>A: 200 {device_id, child_id, access_token, expires_in: 900, refresh_token, hmac_secret, policy}
    A->>A: kiểm HMAC của policy bằng hmac_secret, lưu khóa vào bộ đệm cục bộ (ACL SYSTEM)
```

- Thiếu `consent_confirmed: true` thì 422 (ghi nhận đồng ý của cha mẹ, Nghị định 13/2023).
- Lỗi: mã không tồn tại **404**; mã đã dùng hoặc quá 10 phút **400**; quá 10 lần/phút/IP **429** (`Retry-After`).
- Gia hạn: `POST /enroll/refresh {device_id, refresh_token}` → cặp token mới (refresh xoay vòng, bản cũ hết hiệu lực). Thiết bị bị thu hồi **403**; refresh sai hoặc đã thay **401**.

### 2.2 Heartbeat 60 giây và đồng bộ chính sách

```mermaid
sequenceDiagram
    participant A as Agent
    participant S as Server
    loop mỗi 60 giây
        A->>S: POST /heartbeat {device_id, child_id, policy_version, entertainment_used_sec, study_used_sec}
        S->>S: is_online = true, lưu quota đã dùng
        S-->>A: 200 {latest_policy_version, sync_policy_required, pending_commands[]}
        alt sync_policy_required
            A->>S: GET /policy/{child_id}
            S-->>A: 200 policy + hmac_signature
            A->>A: kiểm HMAC-SHA256, từ chối nếu version thấp hơn bản đang giữ
        end
        opt có lệnh ngoại tuyến
            A->>S: GET /device/requests
            S-->>A: 200 {items:[{id, status, parent_note}]}  (mục 1.1)
        end
    end
```

- Chữ ký HMAC tính trên mọi khóa của chính sách trừ `hmac_signature`, `updated_at`, gồm cả 4 trường mới `offline_*`, `break_*`. Sửa một trường trên đường truyền thì chữ ký không khớp, agent bỏ gói.
- Máy chủ quét mỗi 60 giây: thiết bị đang `is_online` mà không có heartbeat quá **10 phút** thì chuyển ngoại tuyến và sinh thông báo `DEVICE_OFFLINE` cho phụ huynh.
- Lỗi: token hết hạn **401** (agent gọi refresh rồi thử lại); `device_id`/`child_id` trong thân không khớp token **403**; thiết bị bị thu hồi **403**.

### 2.3 Lệnh khẩn qua WebSocket (< 5 giây)

```mermaid
sequenceDiagram
    actor P as Phụ huynh
    participant S as Server
    participant A as Agent
    A->>S: WS /ws/device/{device_id}  (Authorization: Bearer)
    S-->>A: accept, gửi bù các lệnh đang chờ
    P->>S: POST /commands/{child_id}/urgent {type, payload}
    S->>S: kiểm kiểu payload, ghi audit_logs
    alt thiết bị đang nối WS
        S-->>A: {type, payload, issued_at}
    else ngoại tuyến
        S->>S: xếp vào pending_commands (≤ 50/thiết bị, RAM)
        Note over S,A: trả ở heartbeat kế tiếp hoặc khi WS nối lại
    end
    S-->>P: 200 {child_id, command_type, audit_logged, deliveries[]}
```

| Lệnh | Payload | Ai phát |
|---|---|---|
| `LOCK_NOW`, `UNLOCK` | `{}` | Phụ huynh |
| `ADD_TIME` | `{minutes 1–240, task_id?, parent_note?}` | Phụ huynh, duyệt yêu cầu xin giờ, duyệt nhiệm vụ (NC-7) |
| `FOCUS_START` | `{minutes 5–240, reason? ≤120}` | Phụ huynh (NC-6) |
| `FOCUS_STOP` | `{}` | Phụ huynh (NC-6) |
| `SYNC_POLICY` | `{}` | Máy chủ, sau mỗi `PUT /policy` |
| `SYNC_REMINDERS`, `SYNC_TASKS` | `{}` | Máy chủ, khi phụ huynh thêm/xóa nhắc nhở, nhiệm vụ (agent gọi `GET /device/reminders`, `/device/tasks`) |
| `REQUEST_REJECTED` | `{request_id, parent_note}` | Máy chủ, khi từ chối yêu cầu của trẻ |
| `WIPE_LOCAL_CACHE` | `{}` | Máy chủ, khi phụ huynh xóa dữ liệu của trẻ |

- WS: thiếu/sai token hoặc token không thuộc `device_id` → đóng với mã **1008** (policy violation).
- HTTP: payload sai kiểu (ví dụ `minutes: "30"` hoặc 241) **422**; child-view gọi **401**; không phải trẻ của mình **403**; quá 30 lệnh/phút/IP **429**.

### 2.4 Chế độ ngoại tuyến và đẩy lại sự kiện

```mermaid
sequenceDiagram
    participant A as Agent
    participant C as Bộ đệm SQLite cục bộ
    participant S as Server
    A->>C: ghi sự kiện (7 trường + idempotency_key)
    Note over A,S: mất mạng: chỉ ghi cục bộ
    A->>S: POST /events/batch [≤ 500 sự kiện]
    S->>S: bỏ qua idempotency_key đã có
    S-->>A: 201 {inserted_count, skipped_duplicates_count}
    A->>C: đánh dấu đã đồng bộ
```

- Lô > 500 hoặc trường lạ (`extra="forbid"`) **422**; mỗi sự kiện phải đúng `device_id`/`child_id` của token, sai **403**.
- Gửi lại cùng lô nhiều lần không sinh bản ghi trùng (đã kiểm trong `e2e_with_backend.py`).
- Sự kiện `quota_warning` với `subject` = `clock_tamper_detected` / `agent_stopping` / `offline_expired` sinh thông báo `CLOCK_TAMPER` / `AGENT_STOPPED` / `POLICY_EXPIRED`.

### 2.5 Chính sách hết hạn: chọn `SAFE_EDUCATIONAL`

Mất kết nối quá 7 ngày, agent không tin chính sách cũ nữa nhưng cũng không bỏ mặc. Ba lựa chọn đề nêu:

| Lựa chọn | Hành vi | Nhận xét |
|---|---|---|
| FAIL_OPEN | bỏ mọi giới hạn | Trẻ chỉ cần rút mạng là dùng máy tự do: **loại** |
| FAIL_CLOSED | khóa máy | Mạng nhà hay máy chủ hỏng là trẻ không học được (trái NT6): **loại** |
| **SAFE_EDUCATIONAL** (chọn) | giữ lọc web + SafeSearch, ứng dụng học tập vẫn chạy, giải trí giới hạn ở mức phụ huynh đặt trước | Cân bằng an toàn và quyền học tập |

Mức "đặt trước" là `offline_weekday_limit_minutes` / `offline_weekend_limit_minutes` (NC-1, mặc định 30/45 phút), nằm trong chính sách đã ký HMAC nên trẻ không sửa được. Khi chuyển sang chế độ này agent gửi `offline_expired` để phụ huynh nhận thông báo lúc máy kết nối lại.

### 2.6 Yêu cầu của trẻ và phản hồi

`POST /requests` (thiết bị) → thông báo `CHILD_REQUEST` → phụ huynh `POST /requests/{id}/review {status, parent_response_note}`. Duyệt bằng một câu `UPDATE ... WHERE status='PENDING'`, nên bấm hai lần chỉ cộng giờ một lần (lần sau **409**). Kết quả đi xuống bằng `ADD_TIME` hoặc `REQUEST_REJECTED`; agent lỡ WebSocket thì đọc lại ở `GET /device/requests` (50 yêu cầu gần nhất của chính thiết bị).

### 2.7 Endpoint của tính năng nâng cao

| Endpoint | Vai trò | Ghi chú |
|---|---|---|
| `POST/GET /reminders/{child_id}`, `DELETE /reminders/{child_id}/{id}` | Phụ huynh | NC-4. Tạo xong đẩy `SYNC_REMINDERS` |
| `GET /device/reminders` | Thiết bị | Chỉ nhắc nhở chưa đến hạn của đúng trẻ |
| `POST/GET /tasks/{child_id}`, `DELETE .../{id}`, `POST .../{id}/review` | Phụ huynh | NC-7. Duyệt chỉ khi CLAIMED (409 nếu không) |
| `GET /device/tasks`, `POST /device/tasks/{id}/claim {note?}` | Thiết bị | Claim chỉ khi ASSIGNED (409), nhiệm vụ trẻ khác 404 |
| `GET /notifications?unread=0|1`, `POST /notifications/{id}/read`, `POST /notifications/read-all` | Phụ huynh | NC-5. Chỉ thông báo của chính mình |
| `GET /reports/{child_id}/export?period=day|week&format=csv` | Phụ huynh, child-view | NC-3. CSV UTF-8 có BOM, chống chèn công thức |
| `GET /reports/{child_id}/suggestions` | Phụ huynh | NC-8. `[{id, text, evidence, patch}]` |
| `POST /auth/password/forgot {email}`, `POST /auth/password/reset {token, new_password, totp_code?}` | Ẩn danh | NC-11a |

### 2.8 Bảng mã lỗi

| Mã | Khi nào | Phía gọi xử lý |
|:-:|---|---|
| 400 | Mã ghép đôi đã dùng/hết hạn; token đặt lại mật khẩu sai/đã dùng/hết hạn | Tạo mã/yêu cầu mới |
| 401 | Chưa đăng nhập, phiên hết hạn, access token hết hạn, refresh sai, thiếu mã TOTP | Web: về trang đăng nhập. Agent: gọi refresh rồi thử lại |
| 403 | Truy cập trẻ/thiết bị không thuộc mình (IDOR), thiết bị bị thu hồi, sai CSRF | Không thử lại |
| 404 | Không tìm thấy tài nguyên trong phạm vi của mình | Không thử lại |
| 409 | Duyệt/claim lần hai (yêu cầu, nhiệm vụ) | Tải lại danh sách |
| 422 | Sai lược đồ: trường lạ, ngoài khoảng, sai kiểu | Sửa dữ liệu gửi |
| 429 | Vượt giới hạn tần suất (`Retry-After` giây); tài khoản đang bị khóa tạm 15 phút sau 5 lần sai mật khẩu | Chờ rồi thử lại |
| WS 1008 | Token WebSocket không hợp lệ | Refresh token rồi nối lại |

---

## 3. Chương 6.2: hiện thực OGK-Server

1. **Xác thực phụ huynh.** Mật khẩu băm Argon2id (≥ 10 ký tự). Sai 5 lần khóa tạm 15 phút. Giới hạn tần suất theo IP bằng cửa sổ trượt trong RAM: đăng nhập 20/phút, đăng ký 10/phút, ghép đôi 10/phút, refresh 30/phút, lệnh khẩn 30/phút, quên mật khẩu 5/phút, đặt lại 10/phút, toàn bộ `/api` 600/phút. TOTP 2 lớp (RFC 6238), khóa lưu mã hóa AES-GCM, chống dùng lại cùng một mã; giao diện có mã QR dựng ngay trong trình duyệt (NC-2).
2. **Phiên.** Cookie HttpOnly, SameSite=Lax, Secure khi chạy HTTPS, hạn 12 giờ; mọi lệnh ghi cần `X-CSRF-Token` (token chỉ giữ trong bộ nhớ trang web). Đăng xuất hủy phiên phía máy chủ.
3. **Quên mật khẩu (NC-11a).** Trả 202 như nhau dù email có tồn tại hay không. Token 32 byte ngẫu nhiên, **chỉ lưu SHA-256**, hạn 30 phút, dùng một lần; đặt lại xong hủy mọi phiên cũ và mở khóa tạm. Tài khoản bật TOTP bắt buộc nhập mã, nên lộ hộp thư cũng không vượt được lớp 2. Thư gửi nền qua `mailer.py`: SMTP thật nếu cấu hình `OGK_SMTP_*` (starttls/ssl; Gmail bị ngắt kết nối khi `AUTH PLAIN` sai thì tự thử lại `AUTH LOGIN` để báo đúng lỗi đăng nhập), thư có bản HTML (mọi giá trị được thoát ký tự) kèm bản chữ; chưa cấu hình hoặc SMTP lỗi thì thư được ghi dự phòng vào `backend/outbox/*.txt` (đã `.gitignore`). Liên kết `…/?reset=<token>` tự khớp `http://` hay `https://localhost:5173` theo kết nối thật (không tin header Host/Origin, chống đầu độc liên kết), hoặc dùng `OGK_PUBLIC_WEB_URL`. Mỗi tài khoản cách nhau 60 giây giữa hai thư; sai mã TOTP quá 5 lần thì hủy token. Nhập khóa Gmail một lần bằng `python -m app.services.mailer setup`.
4. **Thiết bị.** Access token 15 phút + refresh token xoay vòng (lưu băm). Phụ huynh thu hồi thiết bị thì mọi token của nó bị từ chối ngay.
5. **Phân quyền và chống IDOR.** Ba vai trò: `parent`, `child-view` (chỉ đọc báo cáo của đúng một trẻ), thiết bị. Mọi truy vấn lọc theo chủ sở hữu (`verify_child_ownership`, so `device_id`/`child_id` trong thân với token); có test hồi quy IDOR cho từng nhóm endpoint.
6. **Chính sách.** Mỗi lần sửa tăng `version`, ký lại HMAC-SHA256 bằng khóa riêng của trẻ (lưu mã hóa AES-GCM), đẩy `SYNC_POLICY`. Agent từ chối gói sai chữ ký hoặc phiên bản thấp hơn.
7. **Nhật ký kiểm toán.** Ghi ai, lúc nào, từ IP nào (`request.client.host`; không tin `X-Forwarded-For`, mục 1.3), giá trị cũ → mới cho mọi thay đổi chính sách, lệnh khẩn, duyệt yêu cầu/nhiệm vụ, nhắc nhở. Trẻ xem được cùng nhật ký (NT5).
8. **Báo cáo.** `period=day|week`: tổng thời gian, top 10 ứng dụng, top 10 tên miền, số lần chặn, danh sách yêu cầu, **`daily_series` (7 ngày) và `hourly_series` (24 giờ hôm nay)** để vẽ biểu đồ. Xuất CSV (NC-3) và gợi ý chính sách dựa trên thống kê 7 ngày, không dùng AI (NC-8): giảm hạn mức ngày thường, bật nhắc nghỉ, giới nghiêm sớm hơn, xem lại tên miền bị chặn nhiều. Phụ huynh phải xác nhận trước khi áp dụng.
9. **Thông báo (NC-5).** 6 loại: `CHILD_REQUEST`, `TASK_CLAIMED`, `DEVICE_OFFLINE`, `CLOCK_TAMPER`, `AGENT_STOPPED`, `POLICY_EXPIRED`. Chống lặp: tối đa 1 thông báo mỗi (thiết bị, loại) mỗi giờ. Có chuông đếm số chưa đọc trên web và gửi thư qua `mailer.py`.
10. **Nhiệm vụ và nhắc nhở (NC-4, NC-7).** Vòng đời nhiệm vụ ASSIGNED → CLAIMED → APPROVED/REJECTED, mỗi bước là một câu `UPDATE` có điều kiện nên không thưởng hai lần. Duyệt thì ghi sự kiện `override_granted` và gửi `ADD_TIME` tới đúng máy trẻ đã báo xong.
11. **Lưu trữ 90 ngày.** Tác vụ nền mỗi 6 giờ xóa `events` và `notifications` quá 90 ngày, token đặt lại mật khẩu đã hết hạn. Nút "Xóa toàn bộ dữ liệu của con tôi" xóa sự kiện, yêu cầu, thông báo, nhắc nhở, nhiệm vụ của trẻ và gửi `WIPE_LOCAL_CACHE`.
12. **TLS.** `python scripts/gen_cert.py` tạo chứng chỉ tự ký; có chứng chỉ thì chạy HTTPS 8443, TLS ≥ 1.2 (mặc định của `ssl` Python 3.10+). Mặc định chỉ nghe `127.0.0.1`, tắt auto-reload.

**Kiểm thử tự động:** `backend/tests/test_backend.py` **33/33 đạt** (gồm 8 test mới cho NC-1, NC-3, NC-4, NC-5, NC-6, NC-7, NC-8, NC-11a, mục 1.1–1.3), `agent/e2e_with_backend.py` 25/25 với máy chủ thật.

---

## 4. Chương 7: bảo mật và quyền riêng tư phía máy chủ

| Mối đe dọa | Biện pháp trên máy chủ |
|---|---|
| Dò mật khẩu, dò mã ghép đôi | Argon2id, khóa 15 phút, giới hạn tần suất theo IP, mã 8 ký tự hạn 10 phút |
| Đánh cắp phiên qua XSS | Cookie HttpOnly, CSRF token chỉ trong bộ nhớ, không còn JWT trong `localStorage` |
| Sửa chính sách trên đường truyền | HMAC-SHA256 theo khóa riêng từng trẻ, chống hạ phiên bản |
| Phụ huynh A đọc dữ liệu trẻ của B (IDOR) | Lọc theo chủ sở hữu ở tầng truy vấn, test hồi quy cho mọi endpoint mới |
| Giả mạo thiết bị, bơm sự kiện | Access token ngắn hạn, so khớp `device_id`/`child_id`, thu hồi thiết bị |
| Duyệt hai lần để nhân đôi giờ thưởng | `UPDATE` có điều kiện, trả 409 |
| Lộ hộp thư dẫn tới chiếm tài khoản | Token đặt lại một lần, 30 phút, chỉ lưu băm; tài khoản có TOTP vẫn cần mã |
| Lộ email có đăng ký hay không | `forgot` luôn trả 202 cùng nội dung |
| Giả IP trong nhật ký kiểm toán | Tắt `proxy_headers` của uvicorn (`--no-proxy-headers`) |
| Chèn công thức vào Excel qua CSV | Ô bắt đầu bằng `= + - @` được thêm `'` |

**Dữ liệu tối thiểu:** bảng trường ↔ mục đích ↔ thời hạn ↔ người xem cho cả 12 bảng nằm ở [PRIVACY.md](../PRIVACY.md) mục 2–3.

---

## 5. Hạn chế đã biết (chương 9.1)

- **Phiên đăng nhập, hàng đợi lệnh khẩn và bộ đếm giới hạn tần suất nằm trong RAM** (BE-16): khởi động lại máy chủ thì phụ huynh phải đăng nhập lại và lệnh chưa giao bị mất. Mất lệnh duyệt yêu cầu được bù bằng `GET /device/requests` (mục 2.6); lệnh khóa/mở, giờ tập trung thì không được bù.
- **Chạy HTTP khi phát triển** thì cookie không có cờ `Secure`; triển khai thật phải chạy HTTPS.
- **Một trẻ thuộc đúng một tài khoản phụ huynh** (đúng đề 1 : n : m). Hai phụ huynh cùng quản lý (NC-11b) đã tạm hoãn, đưa vào hướng phát triển.
- **Chạy sau reverse proxy** thì phải bật lại `proxy_headers` kèm `--forwarded-allow-ips=<IP proxy>`, nếu không mọi bản ghi kiểm toán mang IP của proxy.
- Thông báo `DEVICE_OFFLINE` có độ trễ tới ~11 phút (ngưỡng 10 phút + chu kỳ quét 60 giây). Thư chỉ gửi thật khi cấu hình SMTP; mặc định chỉ ghi tệp `.eml`.
- Giờ tập trung trên web chỉ hiện đếm ngược của phiên đang mở trang; máy chủ không lưu trạng thái tập trung (agent là nguồn chuẩn).
- Gợi ý chính sách (NC-8) là quy tắc thống kê đơn giản trên 7 ngày, không học theo thói quen dài hạn.
- `daily_series` / `hourly_series` tính theo **giờ máy chủ**; máy chủ và máy trẻ khác múi giờ thì biểu đồ lệch.
