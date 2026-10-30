# 🛡️ OpenGuard Kids – Agent (`OGK-Agent`, chạy trên máy Windows của trẻ)

> **Phụ trách:** Thành viên 1 (Lead / Agent)
> **Tech Stack:** Python 3.11+ · `dnslib` · `psutil` · `pywin32` · `cryptography` · SQLite (WAL) · (sẽ thêm) `websockets` · *(`pystray`, `Pillow` dùng cho tray UI của TV3)*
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
| **M2** | **Chủ Nhật 1/11, 22:00 — HẠN CỨNG** | TV2 xong toàn bộ lỗi backend. **TV1 cung cấp đủ endpoint IPC cho tray UI** (mục 4). Ngay sau đó cả nhóm chạy **E2E lần đầu**: agent thật + backend đã sửa + web. |
| **M3** | Thứ Hai 2/11, tối | TV1: tập tối thiểu của agent chạy thật (mục 2). TV3: giao diện trẻ + tray bản đầu, bộ đo nghiệm thu, sườn báo cáo. TV2: lỗi frontend, tái cấu trúc, thiết kế lại web. |

**Phân vai ngắn gọn**
- **TV1 (Lead / Agent — bạn đang đọc file này):** viết nốt agent và nối với backend.
- **TV2 (Backend):** sửa lỗi backend (hạn cứng M2) → lỗi frontend → tái cấu trúc → thiết kế lại web.
- **TV3 (Frontend):** ưu tiên (1) gỡ "agent giả" khỏi web, (2) tray UI / giao diện trẻ, (3) kiểm thử và đo đạc, song song viết **sườn** báo cáo. *(Tray UI và giao diện trẻ là việc của TV3; TV1 chỉ cung cấp endpoint IPC.)*

---

## 2. Việc của TV1 (Agent) — làm lần lượt theo thứ tự ưu tiên trong bảng

> **Thứ tự ưu tiên:** làm từ hàng 1 xuống hàng 10; chỉ sang hàng sau khi hàng trước xong. Ước lượng thô toàn bộ danh sách lỗi khoảng 10 ngày công nên **không thể xong hết trước Thứ Hai**: mục tiêu tối thiểu cho M3 là hàng 1–8; các hàng còn lại làm khi còn thời gian; mọi thứ khác nằm ở "Đợt 3" bên dưới.
> **Lưu ý:** tray UI (biểu tượng khay, toast, cửa sổ giao diện cho trẻ) **không phải việc của TV1** — thuộc TV3 (`frontend/readme.md` mục 2.2). TV1 chỉ cung cấp endpoint IPC để TV3 nối vào (hàng 5).

| Ưu tiên | Việc | Lỗi | Hạn | Ghi chú |
|:-:|---|---|---|---|
| 1 | Vòng `tick()` chạy nền trong service | AG-02 | M3 | Điều kiện để quota, cảnh báo, chặn app hoạt động. |
| 2 | Dùng `device_id`/`child_id` thật; đưa sự kiện vào SQLite để lên server | AG-07 | M3 | Thay `telemetry_events.append` bằng `cache.enqueue_f3_event`. |
| 3 | Tính giờ mọi ứng dụng đang dùng, kể cả trình duyệt | AG-06 | M3 | Quota phải đếm "thời gian dùng máy thực". |
| 4 | Khóa máy thật (`LockWorkStation`) khi hết quota, ngoài lịch, `LOCK_NOW` | AG-03 | M3 | Tiêu chí: quota 3 phút khóa đúng hạn; ngoài khung giờ khóa trong 5 giây. |
| 5 | **Cung cấp endpoint IPC cho tray UI** (mục 4) và làm IPC đa luồng, chịu lỗi | AG-08 | **22:00 Chủ Nhật (hạn cứng)** | TV3 đang làm tray UI bằng IPC giả cho đến hạn này; tích hợp thật vào Thứ Hai. |
| 6 | WebSocket client nhận lệnh khẩn | AG-01 | M3 | Tiêu chí: lệnh < 5 giây. Dùng hợp đồng ở mục 3. Nếu TV2 xong sớm sẽ hỗ trợ. |
| 7 | Sửa SafeSearch để không phá Google Classroom/Docs/Gmail | AG-05 | M3 | Sửa nhanh, ảnh hưởng rất lớn. |
| 8 | Nối agent với backend đã có xác thực thiết bị | — | M3 | Sau M1 (TV2 đẩy BE-01/02/03). |
| 9 | Khởi động `block_server` và đặt/khôi phục DNS card mạng | AG-10 | khi còn thời gian | |
| 10 | Đổi tên miền cờ bạc thật sang tên trung tính | AG-13 | khi còn thời gian | Vài phút; cùng file `rules.py` với AG-05 nên có thể làm chung. |

**Đợt 3 — sau 2/11:** AG-09, AG-11, AG-12, AG-14 … AG-21.

---

## 3. Hợp đồng giao thức cần chốt ở M0

| Hạng mục | Đề xuất | Trạng thái |
|---|---|---|
| Xác thực HTTP của thiết bị | `Authorization: Bearer <access_token>` cho `/heartbeat`, `/events/batch`, `/requests`, `/policy/{id}` | ☐ chốt |
| Xác thực WebSocket | `ws://…/ws/device/{id}?token=<access_token>`; sai token → đóng mã 4401 | ☐ chốt |
| Lô sự kiện | Tối đa 500 sự kiện/lô; agent đẩy lặp đến khi hết hàng đợi | ☐ chốt |
| Lệnh khẩn | `LOCK_NOW`, `UNLOCK`, `ADD_TIME` (1–240 phút), `SYNC_POLICY`, `WIPE_LOCAL_CACHE`, `REQUEST_REJECTED` | ☐ chốt |

---

## 4. Endpoint IPC cho tray UI (TV1 cung cấp — hạn **22:00 Chủ Nhật 1/11**)

Tray UI do **TV3** làm (biểu tượng khay, toast, cửa sổ giao diện; ngôn ngữ và cách tổ chức ghi ở `frontend/readme.md` mục 2.2). TV1 chỉ chịu trách nhiệm phần máy chủ IPC `127.0.0.1` có token (`LocalIPCServer` trong `tray_ui/tray_manager.py`).

Đã có: `GET /ipc/status`, `GET /ipc/my-day`, `POST /ipc/request`. Cần thêm (đề xuất, có thể điều chỉnh khi chốt ở M0):

| Endpoint | Mục đích |
|---|---|
| `POST /ipc/pair` | Nhập mã 8 ký tự lúc cài đặt (chỉ khi chưa ghép đôi). *Không* làm endpoint hủy ghép đôi, để trẻ không tự gỡ agent. |
| `GET /ipc/notifications?since=<ts>` | Danh sách thông báo (cảnh báo 10/5/1 phút, lý do bị chặn, lệnh từ phụ huynh) để tray hiển thị. |
| `GET /ipc/audit` | Nhật ký thay đổi luật của phụ huynh (NT5), lấy từ `local_audit_history`. |
| `GET /ipc/blocked` | Danh sách tên miền/ứng dụng vừa bị chặn kèm lý do và người đặt luật (NT4). |
| `POST /ipc/tray-status` | Tray báo "biểu tượng đã hiển thị" / "không hiển thị được". Service tự dừng nếu tray không báo trong một khoảng hợp lý (F5 chống chạy ẩn). |
| `GET /` và `/assets/*` | Phục vụ bản build giao diện của TV3 (đặt trong `agent/tray_ui/web/`). |

Cần chốt thêm ở M0: cổng cố định (`18153`) hay ghi vào file chỉ đọc để tray biết cổng; cách cấp token (đề xuất: tray mở `http://127.0.0.1:<port>/#token=<ipc_token>`, trang đọc từ phần `#` và giữ trong bộ nhớ).

---

## 5. Lỗi agent CHƯA SỬA (người sửa: TV1)

Kết quả chạy thử 30/10: các test sẵn có đạt hết (`test_agent_full.py` 5/5, `test_dns.py` 8/8, `test_monitor.py` 5/5) nhưng chúng dùng đối tượng giả. Khi **chạy agent thật** nối **server thật qua HTTP**, DNS nghe **UDP thật**: 29 phép thử, 18 đạt, 11 báo lỗi (1 phép do script thử của tôi so sánh sai kiểu nên thực tế **10 lỗi thật**). Ký hiệu: 🔴 nghiêm trọng · 🟠 cao · 🟡 trung bình · ⚪ thấp. "Đã xác nhận" = thấy khi chạy thật; "Từ mã" = chỉ đọc mã.

| ID | Đợt | Mức | Vị trí | Mô tả | Hướng sửa |
|---|---|---|---|---|---|
| AG-01 | 1 | 🔴 | `sync_client/client.py` (`_ws_thread` khai báo, không dùng) | **Không có WebSocket client.** Đã xác nhận: gửi `LOCK_NOW` từ API phụ huynh, sau 12 giây agent vẫn chưa nhận (`delivered_via_ws=false`); lệnh chỉ tới khi heartbeat chạy (60 giây). F4 "lệnh khẩn < 5 giây" **không đạt**. | Luồng `websockets` kết nối `/ws/device/{id}?token=…`, tự nối lại, gọi `handle_remote_command`. |
| AG-02 | 1 | 🔴 | `service.py` (`OGKAgentOrchestrator.start`) | **Không có vòng lặp gọi `ScreenTimeManager.tick()`** — chỉ `run_live_monitor.py` gọi. Đã xác nhận: danh sách luồng không có luồng tick, quota vẫn 0 sau 3 giây. Hậu quả: không đếm giờ, không chặn app, không cảnh báo 10/5/1 phút, không ân hạn. | Luồng nền gọi `tick(elapsed)` mỗi 1–5 giây, bọc `try/except` có ghi log. |
| AG-03 | 1 | 🔴 | `sync_client/client.py:563-571`, `process_monitor/manager.py:392-412` | **Không có khóa máy thật.** `LOCK_NOW` chỉ đặt cờ `is_locked_by_parent`; không có `LockWorkStation`. Hết giờ `_enforce_limit` chỉ thu nhỏ cửa sổ — trẻ mở lại được ngay. "Quota 3 phút khóa đúng hạn" và "ngoài khung giờ khóa trong 5 giây" **không đạt**. *(Từ mã)* | `ctypes.windll.user32.LockWorkStation()` khi hết quota/ngoài lịch/`LOCK_NOW`, lặp lại khi trẻ đăng nhập lại; đóng tiến trình giải trí sau ân hạn. |
| AG-04 | → TV3 | 🔴 | `tray_ui/tray_manager.py` (`TrayUIManager`) | Chưa có biểu tượng khay, toast và cửa sổ giải thích chặn thật trên máy trẻ (NT1, NT4, kiểm tra anti-stealth F5). **Thuộc TV3**, không phải TV1. *(Từ mã)* | Xem `frontend/readme.md` mục 2.2. TV1 chỉ cung cấp endpoint IPC (mục 4). |
| AG-05 | 1 | 🔴 | `dns_proxy/rules.py:437-453` | **SafeSearch chiếm toàn bộ `*.google.com`.** Đã xác nhận bằng `evaluate_domain`: `mail.google.com`, `classroom.google.com`, `accounts.google.com`, `docs.google.com`, `drive.google.com`, `translate.google.com` đều bị trả về IP SafeSearch `216.239.38.120`; tương tự mọi `*.bing.com`. Gmail, Classroom, Docs của trẻ sẽ **hỏng** — trái NT6 và tiêu chí "0 dương tính giả". | So khớp **chính xác** tên tìm kiếm (`www.google.com`, `google.com`, `www.google.com.vn` …) thay cho `endswith("." + g_dom)`; tương tự cho Bing. |
| AG-06 | 1 | 🔴 | `process_monitor/manager.py:346-350`, `classifier.py` | **Trình duyệt không được tính giờ.** Đã xác nhận trên máy thật: `chrome.exe` là `UNCLASSIFIED`; sau `tick()` cả `study_seconds_used` và `entertainment_seconds_used` vẫn bằng 0. Chỉ app thuộc STUDY/ENTERTAINMENT/GAMES/SOCIAL mới được cộng, và quota ngày chỉ trừ vào "giải trí". "Đếm thời gian sử dụng thực" (±30 giây/giờ) **không đạt**. | Cộng mọi thời gian hoạt động vào tổng giờ dùng máy; phân loại chỉ để áp ngân sách theo nhóm. |
| AG-07 | 1 | 🟠 | `service.py:109-114` | `ScreenTimeManager` tạo **không truyền `device_id`/`child_id`** nên mọi sự kiện mang `dev_local`/`child_local` (đã xác nhận). `telemetry_events` chỉ nằm trong RAM — `app_start`/`app_stop`/`quota_warning`/`locked` **không bao giờ vào SQLite**, nên không lên server (đã xác nhận). | Truyền id thật sau khi ghép đôi; dùng `cache.enqueue_f3_event`. |
| AG-08 | 1 | 🟠 | `tray_ui/tray_manager.py:120`, `:100` | **IPC dùng `HTTPServer` một luồng.** Đã xác nhận: giữ một kết nối chưa gửi xong request thì `/ipc/status` bị **treo** (ReadTimeout). `Content-Length` không phải số làm `int()` ném `ValueError` ngoài `try` → in traceback, ngắt kết nối, không trả mã lỗi (đã xác nhận). | `ThreadingHTTPServer` + `timeout` socket; đưa `int(...)` vào `try`, trả 400. |
| AG-09 | 3 | 🟠 | `service.py` `_on_dns_packet_event`, `local_cache/cache_manager.py` | **Mỗi truy vấn DNS ghi một dòng SQLite**, mỗi lần mở kết nối mới + `PRAGMA`. Đã đo: truy vấn bị chặn trung vị **7,5 ms** (p95 10,9; max 34,7) — vượt mục tiêu < 5 ms. Sau đợt 3000 gói liên tiếp DNS không trả lời ~3 giây rồi hồi phục; chỉ ~1225 sự kiện được ghi. Hàng đợi phình: mỗi heartbeat chỉ đẩy 100 sự kiện (còn 1146 chưa đồng bộ sau một lần đẩy). | Ghi bất đồng bộ theo lô; gom `domain_query` theo (tên miền, phút); đẩy lặp đến khi hết; giới hạn kích thước hàng đợi. |
| AG-10 | 2 | 🟠 | `service.py` | Không khởi động **`block_server`** (trang giải thích chặn) và không gọi **`adapter_config`** (đặt DNS card mạng về 127.0.0.1, khôi phục khi dừng). Chạy tay dùng cổng 10053, service dùng cổng 53; nếu không đổi DNS hệ thống thì bộ lọc không có tác dụng với trình duyệt. *(Từ mã)* | Khởi động cùng service; gọi `adapter_config` khi start/stop; xử lý lỗi khi cổng 53 bận. |
| AG-11 | 3 | 🟠 | `process_monitor/manager.py:62-70` | Quota chỉ ở RAM và mốc đồng hồ tin cậy lấy từ `time.time()` **lúc khởi động**: trẻ lùi giờ rồi khởi động lại service là qua mặt chống chỉnh đồng hồ; restart cũng làm mất quota đã dùng. *(Từ mã)* | Lưu quota và `last_known_ts` vào SQLite; khi khởi động so sánh, nếu giờ lùi thì giữ giờ cũ và ghi sự kiện. |
| AG-12 | 3 | 🟠 | `local_cache/cache_manager.py:400-438`, `sync_client/client.py:155-164` | Chính sách **hết hạn khi mất kết nối** (`is_offline_expired`; `SAFE_EDUCATIONAL`/`FAIL_OPEN`/`FAIL_CLOSED`) chỉ áp dụng **lúc agent khởi động**; khi agent chạy liên tục nhiều ngày mất mạng không có chỗ nào kiểm tra lại. *(Từ mã)* | Kiểm tra định kỳ trong vòng heartbeat và áp lại chính sách. |
| AG-13 | 2 | 🟠 | `dns_proxy/rules.py:155-163` (+ `test_dns.py`, `dns_server.py:243`, `query_dns.py`, `run_live.py`) | `GAMBLING_SIM_DOMAINS` dùng **tên miền cờ bạc có thật** (`bet88.com`, `fun88.com`, `w88.com`, `kubet.com`). Phụ lục đề bài chỉ cho dùng miền trung tính; bộ 50 tên miền kiểm thử nộp kèm có thể bị trừ điểm. | Thay bằng `casino-sim-0N.example.com`; `grep -rn "bet88\|fun88\|w88\|kubet"` phải rỗng. |
| AG-14 | 3 | 🟡 | `process_monitor/manager.py:323-327` | `app_stop` ghi `duration_sec` = **tổng cộng dồn cả ngày** của ứng dụng, không phải thời lượng phiên; backend cộng mọi `app_stop` nên báo cáo bị thổi phồng. *(Từ mã)* | Tính từ lần `app_start` gần nhất. |
| AG-15 | 3 | 🟡 | `dns_proxy/dns_server.py` | DNS chỉ nghe **UDP**, không có TCP:53; mỗi gói tạo một luồng mới, không giới hạn. Đã xác nhận: gói rác và 3000 gói liên tiếp không làm sập, chỉ chậm. *(Phần TCP: từ mã)* | Thêm listener TCP; dùng `ThreadPoolExecutor` có giới hạn. |
| AG-16 | 3 | 🟡 | `sync_client/client.py:85-97,169-177` | `build_tls12_ssl_context` mặc định **tắt kiểm tra chứng chỉ** (`CERT_NONE`); ghim chứng chỉ chạy bằng kết nối riêng rồi `urlopen` kết nối khác. Chưa kiểm thử được vì server chưa có HTTPS. *(Từ mã)* | Kiểm tra fingerprint ngay trên kết nối dùng thật, hoặc nạp CA tự ký vào `ca_file`. |
| AG-17 | 3 | 🟡 | `local_cache/cache_manager.py:84-90,116-122` | Khóa mã hóa cục bộ suy ra từ `COMPUTERNAME` + `PROCESSOR_IDENTIFIER` (ai trên máy cũng biết); nhánh dự phòng "XOR stream" tự chế. *(Từ mã)* | DPAPI chế độ máy làm đường chính; bỏ nhánh XOR. |
| AG-18 | 3 | 🟡 | `local_cache/cache_manager.py:172-180` | ACL chỉ `icacls … /grant:r SYSTEM, Administrators` mà **không `/inheritance:r`**, nên nhóm `Users` kế thừa vẫn có thể ghi. *(Từ mã)* | Thêm `/inheritance:r`, cấp `Users:(OI)(CI)RX` nếu cần đọc. |
| AG-19 | 3 | 🟡 | `service.py:309-318` | `SvcDoRun` không bắt lỗi: `AntiAbuseVisibilityError`, cổng 53 bận… làm dịch vụ chết mà không ghi log. Chưa thử cài và chạy dưới SCM. *(Từ mã)* | `try/except` + `servicemanager.LogErrorMsg`. |
| AG-20 | 3 | ⚪ | `process_monitor/classifier.py:258-298` | `WindowTracker` luôn truyền `window_title=""` nên nhánh phân loại trình duyệt theo tiêu đề không bao giờ chạy (đúng NT2 nhưng là mã chết). | Xóa hoặc ghi chú; phân loại trình duyệt qua DNS/danh mục. |
| AG-21 | 3 | ⚪ | toàn thư mục | **Không có `requirements.txt`, script cài/gỡ service**; mọi module dùng `sys.path.insert` thủ công; `import os` lặp trong `client.py`. | Thêm `requirements.txt` (`dnslib psutil pywin32 cryptography websockets pystray pillow`), script cài service. |

**Phần đã hoạt động tốt (đã xác nhận khi chạy):** ghép đôi bằng mã 8 ký tự qua HTTP thật; áp dụng chính sách ký HMAC và **từ chối chính sách bị sửa**; làm mới access token và xoay refresh token; DNS chặn đúng tên miền mô phỏng và tên miền con, không rò IPv6, chặn DoH và canary, chuyển tiếp đúng tên miền hợp lệ, miền NT6 không bị chặn; bảng phân loại 234 mục (≥ 200); sống sót sau gói tin rác; IPC từ chối khi thiếu token; yêu cầu xin thêm giờ từ agent tới server; đẩy lô sự kiện lên server thật có `idempotency_key`. Các test đơn vị cũng đạt: SHA-256 chống đổi tên `.exe`, lịch tuần 7×48, giới nghiêm qua đêm, cảnh báo 10/5/1 phút và ân hạn 60 giây, phát hiện lùi đồng hồ 3 giờ (khi chạy liên tục).

**Chưa kiểm thử được:** cài và chạy như Windows Service dưới SCM; cổng 53 với quyền Administrator; đổi DNS card mạng thật; khay hệ thống và toast (chưa có mã); khóa máy; chống đổi tên `.exe` trên tiến trình thật; kết nối HTTPS có ghim chứng chỉ; RAM của agent; độ chính xác ±30 giây/giờ. *(Bộ đo của TV3 sẽ phủ các mục này khi agent chạy thật.)*

**Đã sửa:** chưa có mục nào. *Khi sửa xong, ghi `✅ <commit>` vào cột ID tương ứng.*

---

## 6. Hướng dẫn chạy thử

```powershell
cd agent
python -m venv .venv
.venv\Scripts\activate
python -m pip install dnslib psutil pywin32 cryptography
$env:OGK_AGENT_DATA_DIR = "$env:TEMP\ogk-agent-data"   # tránh ghi dữ liệu vào repo
python test_agent_full.py
python dns_proxy\test_dns.py
python process_monitor\test_monitor.py
```
- Chạy DNS proxy thử (không cần quyền Administrator, cổng 10053): `python dns_proxy\dns_server.py`, rồi `nslookup -port=10053 adult-sim-01.example.com 127.0.0.1`.
- Dùng cổng 53 và đổi DNS card mạng cần mở terminal bằng quyền Administrator.
- Đừng commit `agent/data/`, `*.db*`, `__pycache__/`.

## 7. Quy tắc Git và phân vùng file (đến 2/11)

- Đẩy thẳng vào `main`, **`git pull` trước khi sửa**, commit nhỏ và mô tả rõ.
- **TV1:** `agent/`, riêng `agent/tray_ui/tray_manager.py` (máy chủ IPC) do TV1 sửa. **TV3:** các file *mới* `agent/tray_ui/tray_app.py` (tiến trình khay) và `agent/tray_ui/web/` (bản build React, không sửa tay), cùng `tools/acceptance/`. **TV2:** `backend/`, `frontend/src/` sau commit gỡ agent giả của TV3.
- Sửa file ngoài phạm vi của mình: ghi trong commit và báo nhóm qua Zalo trước.
