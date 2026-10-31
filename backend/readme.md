# 🛡️ OpenGuard Kids – Backend (`OGK-Server`)

> **Phụ trách:** Thành viên 2 (Backend Developer)
> **Tech Stack:** Python 3.11+ · FastAPI · SQLite (WAL) · SQLAlchemy · Pydantic · Argon2id · AES-256-GCM · HMAC-SHA256 · WebSocket
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`
> **Cập nhật:** 31/10/2026 — kế hoạch đến Thứ Hai 2/11 và danh sách lỗi **chưa sửa** (từ lần chạy thử 30/10).
>
> ⚠️ **Làm theo đúng thứ tự ưu tiên trong readme này.** Xong việc đứng trên mới chuyển sang việc đứng dưới; các hạn cứng vẫn giữ nguyên. Chỉ được nhảy sang việc phía dưới khi bị chặn bởi người khác (và phải báo nhóm).

---

## 1. Kế hoạch chung của nhóm đến Thứ Hai 2/11 (giống nhau ở 3 readme)

| Mốc | Thời điểm | Nội dung |
|---|---|---|
| **M0** | Thứ Bảy 31/10 (tối) | Cả nhóm chốt **hợp đồng giao thức** (mục 3). TV3 gắn tag git `child-simulator-v1` rồi đẩy commit gỡ "agent giả" khỏi web. |
| **M1** | Chủ Nhật 1/11, 12:00 (mốc nội bộ) | TV2 xong **BE-01, BE-02, BE-03** (xác thực thiết bị) và đẩy lên `main`. |
| **M2** | **Chủ Nhật 1/11, 22:00 — HẠN CỨNG** | TV2 xong **toàn bộ lỗi backend** (BE-01 … BE-18) kèm test hồi quy. **TV1 cung cấp đủ endpoint IPC cho tray UI** (`agent/readme.md` mục 4). Ngay sau đó cả nhóm chạy **E2E lần đầu**: agent thật + backend đã sửa + web. |
| **M3** | Thứ Hai 2/11, tối | TV1: tập tối thiểu của agent chạy thật. TV3: giao diện trẻ + tray bản đầu, bộ đo nghiệm thu, sườn báo cáo. TV2: lỗi frontend, tái cấu trúc, thiết kế lại web (một phần hoặc ý tưởng). |

**Phân vai ngắn gọn**
- **TV1 (Lead / Agent):** viết nốt agent và nối với backend.
- **TV2 (Backend — bạn đang đọc file này):** sửa lỗi backend (hạn cứng M2) → lỗi frontend → tái cấu trúc → thiết kế lại web.
- **TV3 (Frontend):** ưu tiên (1) gỡ "agent giả" khỏi web, (2) tray UI / giao diện trẻ, (3) kiểm thử và đo đạc, song song viết **sườn** báo cáo. *(Tray UI và giao diện trẻ là việc của TV3; TV1 chỉ cung cấp endpoint IPC.)*

---

## 2. Việc của TV2 (Backend) — làm lần lượt 2.1 → 2.2 → 2.3

> **Thứ tự ưu tiên:** 2.1 (hạn cứng) trước, rồi 2.2, rồi 2.3. Trong mỗi mục, làm lần lượt theo số thứ tự.

### 2.1 Bắt buộc, hạn **22:00 Chủ Nhật 1/11**
Toàn bộ lỗi ở mục 5. **Làm lần lượt theo thứ tự ưu tiên 1 → 5:**
1. **BE-01, BE-02, BE-03** — xác thực thiết bị (HTTP + WebSocket). *Xong trước 12:00 Chủ Nhật*, vì TV1 đang chờ để nối agent.
2. **BE-04, BE-05, BE-12** — kiểm tra đầu vào (vài dòng Pydantic/if).
3. **BE-07, BE-08, BE-09, BE-10, BE-06** — nhóm bảo mật F5 (CSRF, rate limit, khóa bí mật, TLS, cookie).
4. **BE-11, BE-13 … BE-17** — các mục còn lại.
5. **BE-18** — biến các phép tấn công đã dùng khi chạy thử thành test hồi quy trong `test_backend.py`.

**Nguyên tắc:** *giữ nguyên URL và hình dạng JSON của API* trong lúc sửa, để agent và web không phải sửa theo.

### 2.2 Sau 22:00 Chủ Nhật (có thể tính sau) — làm lần lượt 1 → 3
1. **Lỗi frontend** (mục 6 của `frontend/readme.md`): FE-02 (nhúng 2 component), FE-03 (nút xóa dữ liệu, `+15 phút`, checkbox đồng ý, cột audit), FE-05 (đổi tên miền cờ bạc), FE-01 (lint), FE-04, FE-06, FE-07.
   *Chỉ bắt đầu sau khi TV3 đã đẩy commit gỡ agent giả, và nhớ `git pull` trước.*
2. **Tái cấu trúc để dễ bảo trì và an toàn.** Nếu thiếu thời gian, **chỉ cần làm một trong hai: backend hoặc frontend**, và **ghi rõ trong commit**: mở đầu bằng `[REFACTOR-BE]` hoặc `[REFACTOR-FE]`, nêu đã làm phần nào và bỏ phần nào. Gợi ý:
   - Backend: tách `routers/*` thành `routers` (HTTP) / `services` (nghiệp vụ) / `repositories` (truy vấn); gom cấu hình vào `config.py`; tách xác thực khỏi `security.py`.
   - Frontend: tách `ParentPortal.jsx` (2082 dòng) thành các trang và component; gom gọi API vào `services/`.
3. **Thiết kế lại giao diện web**: làm được một phần trước tối Thứ Hai hoặc ghi lại ý tưởng là đủ. Dùng chung bảng màu với giao diện trẻ của TV3 (hai không gian màu: Phụ huynh Navy/Indigo; Góc của con xanh ngọc/cam ấm, không dùng đỏ cảnh báo).

### 2.3 Nếu xong sớm
Hỗ trợ TV1 phần **WebSocket client của agent (AG-01)**, vì bạn nắm giao thức.

---

## 3. Hợp đồng giao thức cần chốt ở M0 (và ghi vào đây khi đã thống nhất)

| Hạng mục | Đề xuất | Trạng thái |
|---|---|---|
| Xác thực HTTP của thiết bị | `Authorization: Bearer <access_token thiết bị>` cho `/heartbeat`, `/events/batch`, `/requests`, `/policy/{id}` | ☐ chốt |
| Xác thực WebSocket | `ws://…/ws/device/{id}` kèm header **`Authorization: Bearer <access_token>`** khi bắt tay (agent Python đặt được header). `?token=<access_token>` chỉ là dự phòng cho trình duyệt — **tránh dùng**, vì uvicorn/proxy ghi cả query string vào log nên token bị lộ. Kiểm tra token **trước** `accept()`; sai/thiếu token, token của thiết bị khác hoặc thiết bị đã thu hồi → **từ chối bắt tay** (client nhận HTTP 403). *Không thể gửi mã đóng 4401 trước `accept()`.* Token chỉ kiểm tra lúc kết nối: agent kết nối lại phải dùng access token mới; Phụ huynh thu hồi thiết bị thì server chủ động đóng kết nối đang mở (mã 1008) | ☐ chốt |
| Nguồn `device_id`/`child_id` | Lấy từ token, **không tin** giá trị trong body; body vẫn giữ trường cũ nhưng lệch token → 403 | ☐ chốt |
| Giới hạn lô sự kiện | Tối đa 500 sự kiện/lô (vượt → 422); agent đẩy lặp đến khi hết hàng đợi | ☐ chốt |
| Lệnh khẩn | `LOCK_NOW`, `UNLOCK`, `ADD_TIME` (`minutes` 1–240), `SYNC_POLICY`, `WIPE_LOCAL_CACHE`, `REQUEST_REJECTED` | ☐ chốt |

---

## 4. Hướng dẫn chạy backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi pyjwt cryptography httpx pytest email-validator
copy .env.example .env    # chỉ lần đầu: OGK_ENV=lab -> server tự sinh khóa bí mật vào backend/.env
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000

# HTTPS / TLS 1.2+ (BE-10) — tạo chứng chỉ tự ký 1 lần, in ra OGK_PINNED_CERT_SHA256 cho agent:
python gen_cert.py                       # thêm --host <IP LAN> nếu máy con kết nối từ máy khác
python main.py                           # có certs/ -> HTTPS cổng 8443; không có -> HTTP cổng 8000
```

- API: `http://127.0.0.1:8000` · Swagger: `/docs` · Demo tích hợp sẵn: `/demo` · Sức khỏe: `/api/v1/health`
- Kiểm thử: `python test_backend.py` hoặc `pytest test_backend.py` (hiện 22/22 đạt: mỗi lỗi BE-01…BE-17 có test hồi quy `test_beXX_*`, BE-10 chạy uvicorn THẬT qua HTTPS). Test và `demo_flow.py` tự dùng khóa ngẫu nhiên riêng, không cần `.env`..
- Khóa bí mật (BE-09, `config.py`): `OGK_JWT_SECRET`, `OGK_MASTER_AES_KEY`, `OGK_DEFAULT_POLICY_HMAC_SECRET` — **không còn giá trị mặc định trong mã**, mỗi khóa >= 32 ký tự. Đọc từ biến môi trường, rồi tới `backend/.env` (đã gitignore). Thiếu khóa → server **dừng khởi động**, trừ khi `OGK_ENV=lab` (tự sinh khóa ngẫu nhiên và lưu vào `backend/.env`). Xem `backend/.env.example`.
- ⚠ Sau BE-09, CSDL cũ (`ogk_server.db`, `demo_ogk.db`) không giải mã được khóa thiết bị và token cũ hết hiệu lực: **xóa file `.db` cũ và ghép đôi lại**.
- Biến khác:
  - `OGK_DATABASE_URL` (mặc định đường dẫn tuyệt đối `backend/ogk_server.db` — BE-17).
  - `OGK_HOST` (mặc định `127.0.0.1`; `0.0.0.0` để máy con trong LAN kết nối, nên kèm TLS), `OGK_RELOAD=1` khi code (BE-17).
  - `OGK_TLS_CERTFILE` / `OGK_TLS_KEYFILE` (mặc định `backend/certs/`), `OGK_COOKIE_SECURE=1` khi chạy sau proxy giải mã TLS (BE-06).
- Giới hạn tần suất theo IP (BE-08): đăng nhập 20/phút, đăng ký 10/phút, ghép đôi 10/phút, làm mới token 30/phút, toàn `/api` 600/phút → HTTP 429 kèm `Retry-After`.
- Trạng thái trong RAM (BE-16): phiên đăng nhập, hàng đợi lệnh chờ (tối đa 50/thiết bị) — restart server sẽ đăng xuất mọi phụ huynh và mất lệnh chưa gửi; chính sách vẫn tự đồng bộ lại qua heartbeat.
- Đừng commit `*.db`, `*.db-wal`, `*.db-shm`, `__pycache__/`.

---

## 5. Lỗi backend CHƯA SỬA (tất cả hạn **22:00 Chủ Nhật 1/11**, người sửa: TV2)

Kết quả chạy thử 30/10: test sẵn có 4/4 đạt, nhưng khi chạy **server thật** với 36 phép tấn công/biên thì **20 phép lỗi**. Ký hiệu: 🔴 nghiêm trọng · 🟠 cao · 🟡 trung bình · ⚪ thấp. "Đã xác nhận" = tái hiện được khi chạy thật; "Từ mã" = chỉ đọc mã.

| ID | Mức | Vị trí | Mô tả và cách tái hiện | Hướng sửa |
|---|---|---|---|---|
| BE-01 ✅ 3c60ccf | 🔴 | `routers/telemetry.py` (`/heartbeat`, `/events/batch`), `routers/reports.py` (`POST /requests`) | **Không xác thực thiết bị.** Đã xác nhận: không gửi token vẫn nhận 200/201. Chỉ cần biết `device_id` là ghi đè được quota đã dùng (`entertainment_used_sec=999999`), bơm sự kiện giả, tạo yêu cầu xin giờ giả danh trẻ. | `Depends(get_current_device)`; lấy `device_id`/`child_id` từ token. |
| BE-02 ✅ dc58840 | 🔴 | `routers/telemetry.py` `@router.websocket("/ws/device/{id}")` | **WebSocket không xác thực.** Đã xác nhận: kết nối không token và nhận ngay lệnh `SYNC_POLICY` chứa **toàn bộ chính sách + `hmac_signature`**. Ai biết `device_id` cũng nghe được lệnh khẩn và chiếm kết nối của agent thật. | Bắt buộc token, kiểm tra **trước** `websocket.accept()`; đóng mã 4401 nếu sai. |
| BE-03 ✅ cfb567c | 🔴 | `routers/telemetry.py` `ingest_events_batch` | Đã xác nhận: (a) `child_id`/`device_id` do client tự khai nên ghi được vào hồ sơ trẻ của phụ huynh khác; (b) `device_id` không tồn tại trả **HTTP 500**; (c) thiết bị **đã thu hồi** vẫn ghi được sự kiện; (d) nhận lô 5000 sự kiện, không giới hạn. | Gắn token (BE-01), kiểm tra `device.child_id == item.child_id`, từ chối thiết bị bị thu hồi, `max_length` cho lô. |
| BE-04 ✅ 39972e7 | 🟠 | `routers/telemetry.py:181` | Đã xác nhận: `ADD_TIME` với `minutes="abc"` trả **500**; `minutes` âm hoặc rất lớn vẫn được chấp nhận. | Pydantic: `int`, khoảng `1..240`, trong `UrgentCommandRequest`. |
| BE-05 ✅ 53db0fb | 🟠 | `routers/reports.py` `review_unlock_request` | Đã xác nhận: duyệt **lại cùng một yêu cầu** lần 2 vẫn trả 200 và **cộng giờ lần nữa**. | Chỉ duyệt khi `status == "PENDING"`, ngược lại trả 409. |
| BE-06 ✅ 6f296dc | 🟠 | `routers/auth.py:164` | Cookie `Secure=True` nhưng server chạy **HTTP**. Đã xác nhận: đăng nhập bằng cookie qua `http://` trả 401. Vì vậy frontend phải lưu JWT vào `localStorage` (`frontend/src/services/api.js`). | Chạy HTTPS (BE-10) rồi dùng cookie là chính; hoặc bật `Secure` theo biến môi trường khi dev. |
| BE-07 ✅ 2ba37d0 | 🟠 | `security.py:240` | **CSRF chỉ kiểm tra khi client gửi header.** Đã xác nhận: `POST /auth/children` bằng cookie, không có `X-CSRF-Token` → 201. | Với phương thức ghi dùng cookie, bắt buộc có header và so khớp. |
| BE-08 ✅ 0bc1070 | 🟠 | toàn bộ | **Không có rate limit theo IP** (F5 yêu cầu). Đã xác nhận: 120 lần dò mã `/enroll/pair` trong 0,4 giây đều trả 404; 60 lần đăng nhập sai đều trả 401, không có 429. Mã ghép đôi chỉ còn 36^5 khả năng (tiền tố cố định `OGK`). | `slowapi` hoặc middleware; giới hạn riêng `/auth/login`, `/enroll/pair`. |
| BE-09 ✅ 1d30cb0 | 🟠 | `security.py:36`, `security.py:44`, `routers/policy.py:56` | Khóa JWT, khóa AES chính và khóa HMAC mặc định **ghi cứng trong mã** (F5 cấm); `get_child_hmac_secret` còn rơi về khóa đoán được. *(Từ mã)* | Bắt buộc biến môi trường, thiếu thì dừng (trừ khi `OGK_ENV=lab`); bỏ nhánh rơi về khóa mặc định. |
| BE-10 ✅ 75902e3 | 🟠 | `main.py` | **Server chỉ chạy HTTP**, không có TLS (F5 yêu cầu TLS 1.2+); ghim chứng chỉ của agent chưa kiểm chứng được. *(Từ mã)* | Chứng chỉ tự ký + `uvicorn --ssl-keyfile/--ssl-certfile`; đưa fingerprint vào `OGK_PINNED_CERT_SHA256`. |
| BE-11 ✅ 16093f1 | 🟡 | `routers/auth.py:126-154` | Đã xác nhận: thông báo khác nhau giữa email không tồn tại và sai mật khẩu → dò được email. | Cùng một thông báo; đếm lần sai theo IP. |
| BE-12 ✅ dfe6284 | 🟡 | `routers/policy.py` `update_policy`, `schemas.py` | Đã xác nhận: `custom_whitelist=["*"]` được chấp nhận (agent khớp mọi tên miền → **mở toàn bộ web**); `custom_blacklist=["111.vn"]` cũng được nhận. Tên miền trong `UNBLOCK_DOMAIN` của trẻ đi thẳng vào whitelist khi duyệt, không kiểm tra định dạng. | Regex tên miền, cấm `*`, giới hạn độ dài, từ chối miền thuộc NT6 trong blacklist. |
| BE-13 ✅ 7b08a9c | 🟡 | `routers/auth.py` | TOTP **chưa có tác dụng**: `totp_code` không được kiểm tra; secret sinh bằng `token_hex` nên app Authenticator không dùng được. *(Từ mã)* | `pyotp.random_base32()` và `totp.verify` khi đăng nhập. |
| BE-14 ✅ f816b72 | 🟡 | `routers/enroll.py` | `device_id = "dev_" + token_hex(4)` (32 bit) làm khóa chính: dễ đoán, va chạm sẽ gây 500. *(Từ mã)* | `token_urlsafe(12)`; bắt `IntegrityError` rồi thử lại. |
| BE-15 ✅ aec00a9 | 🟡 | `routers/policy.py:272-273`, `reports.py:185` | `policy.id` là khóa chính nhưng bị đổi tên mỗi lần cập nhật. Chạy được nhưng `events.policy_id` cũ trỏ tới id không còn tồn tại. | Giữ `id` cố định, thêm cột `version`. |
| BE-16 ✅ be71dbd | 🟡 | `ws_manager.py`, `security.py` | `pending_commands` và `ACTIVE_SESSIONS` ở RAM: restart là mất; `pending_commands` không giới hạn độ dài. *(Từ mã)* | Giới hạn kích thước; ghi chú trong báo cáo. |
| BE-17 ✅ 5eac439 | ⚪ | `database.py`, `main.py` | DB ở đường dẫn **tương đối**; `uvicorn.run(host="0.0.0.0", reload=True)`; retention nuốt lỗi `except: pass`. *(Từ mã)* | Đường dẫn tuyệt đối; `127.0.0.1`; ghi log lỗi. |
| BE-18 ✅ | ⚪ | `test_backend.py` | Test chỉ dùng `TestClient` và đường "đẹp", nên 4/4 đạt vẫn che giấu các lỗi trên. | Biến các phép thử BE-01 … BE-08 thành test hồi quy. |

**Phần đã hoạt động tốt (đã xác nhận khi chạy):** Argon2id và khóa 15 phút sau 5 lần sai; logout hủy phiên; chặn IDOR giữa hai phụ huynh (403); từ chối trường lạ và kiểu sự kiện lạ trong lô sự kiện (422); từ chối `curfew_start="abc"`, hạn mức âm hoặc quá lớn (422); xoay vòng refresh token; idempotency key; WAL và foreign keys bật.

**Đã sửa:** toàn bộ BE-01 … BE-18 (31/10) — mỗi lỗi có test hồi quy `test_beXX_*` trong `test_backend.py`. Thêm 1 lỗi ngoài danh sách: agent kết nối lại WebSocket bị kết nối cũ gỡ mất (d742451, `test_ws_reconnect_keeps_new_connection`). *Khi sửa xong, ghi `✅ <commit>` vào cột ID tương ứng.*

---

## 6. Rà soát trước khi nộp (Tư duy hệ thống & bảo mật 20%, Đạo đức 15%)

- [ ] Không commit `*.db*`, `__pycache__/`, `.pytest_cache/`, `~$*.docx`.
- [ ] Không còn khóa bí mật ghi cứng; CORS chỉ mở `http://localhost:5173` và `http://127.0.0.1:5173`.
- [ ] Không có tên miền người lớn hay tên miền cờ bạc thật trong mã, dữ liệu mẫu và ảnh chụp (`grep -rn "bet88\|fun88\|w88\|kubet"` phải rỗng).
- [ ] `/events/batch` chỉ lưu đúng 7 trường F3, subject là tên miền cấp hai hoặc tên `.exe`.
- [ ] Xóa `print()` debug và mã chú thích cũ.

---

## 7. Cấu trúc thư mục hiện tại

```text
backend/
├── main.py           # FastAPI, CORS, gắn router, tác vụ nền xóa dữ liệu quá 90 ngày
├── database.py       # SQLite engine, WAL, foreign_keys
├── models.py         # 8 bảng ORM
├── schemas.py        # Pydantic, lược đồ 7 trường F3, rút gọn tên miền cấp hai, ma trận 7×48
├── security.py       # Argon2id, AES-GCM, HMAC, JWT/CSRF, kiểm tra IDOR
├── ws_manager.py     # kết nối WebSocket và hàng đợi lệnh chờ
├── routers/          # auth, enroll, policy, telemetry, reports
├── static/demo.html  # giao diện demo tích hợp
├── demo_flow.py      # kịch bản CLI mô phỏng luồng đầy đủ
└── test_backend.py   # bộ kiểm thử
```

## 8. Tính năng chính và lược đồ CSDL

- **Xác thực và hồ sơ gia đình** (`auth.py`): đăng ký, đăng nhập (khóa 15 phút sau 5 lần sai), phiên 12 giờ, `GET /auth/me`, thêm hồ sơ trẻ (1 phụ huynh : n trẻ : m thiết bị), chống IDOR bằng `verify_child_ownership`.
- **Ghép đôi thiết bị** (`enroll.py`): mã 8 ký tự hạn 10 phút (có xác nhận đồng ý theo Nghị định 13/2023), access token 15 phút, refresh token chỉ lưu bản băm SHA-256, khóa HMAC mã hóa AES-GCM.
- **Chính sách** (`policy.py`): hạn mức ngày thường/cuối tuần, giới nghiêm, lịch tuần 7×48, danh mục web, SafeSearch, quy tắc app theo SHA-256, danh sách miễn chặn NT6; mỗi lần sửa tăng `version`, ký lại HMAC, ghi audit log, đẩy `SYNC_POLICY`.
- **Nhịp tim, sự kiện và lệnh khẩn** (`telemetry.py`, `ws_manager.py`): heartbeat 60 giây, lô sự kiện chống trùng bằng `idempotency_key`, lệnh khẩn qua WebSocket.
- **Yêu cầu của trẻ, báo cáo, audit, xóa dữ liệu** (`reports.py`, `main.py`): xin thêm giờ / báo chặn nhầm, báo cáo top 10 app/tên miền, nhật ký thay đổi luật, xóa dữ liệu của con và tự xóa sau 90 ngày.

| STT | Bảng | Chức năng |
|---|---|---|
| 1 | `users` | Tài khoản phụ huynh/quản trị, băm Argon2id, trường khóa tạm, `totp_secret` |
| 2 | `children` | Hồ sơ trẻ, `age_group`, `child_view_token` (chỉ đọc) |
| 3 | `devices` | Thiết bị đã ghép đôi, `refresh_token_hash`, `shared_hmac_secret_enc` |
| 4 | `enrollment_codes` | Mã ghép đôi dùng một lần, hạn 10 phút |
| 5 | `policies` | Chính sách có `version` và `hmac_signature` |
| 6 | `events` | Đúng 7 trường F3 + `idempotency_key` |
| 7 | `unlock_requests` | Yêu cầu xin thêm giờ / mở web bị chặn nhầm |
| 8 | `audit_logs` | Ai, lúc nào, từ IP nào, giá trị cũ → mới |

---

## 9. Quy tắc Git và phân vùng file (đến 2/11)

- Đẩy thẳng vào `main`, **`git pull` trước khi sửa**, commit nhỏ và mô tả rõ.
- **TV1:** `agent/` (trừ các file mới của TV3). **TV2:** `backend/` và, *sau khi TV3 đã đẩy commit gỡ agent giả*, `frontend/src/` (trừ thư mục `frontend/child/` của TV3). **TV3:** `frontend/child/` (mới), `tools/acceptance/` (mới), `agent/tray_ui/tray_app.py` và `agent/tray_ui/web/` (mới), tài liệu báo cáo, và commit gỡ agent giả ở M0.
- Commit tái cấu trúc phải bắt đầu bằng `[REFACTOR-BE]` hoặc `[REFACTOR-FE]` và nêu rõ phần đã làm, phần bỏ.
- Sửa file ngoài phạm vi của mình: ghi trong commit và báo nhóm qua Zalo trước.
