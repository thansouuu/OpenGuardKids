# 🛡️ OpenGuard Kids – Agent (`OGK-Agent`, chạy trên máy Windows của trẻ)

> **Phụ trách:** Thành viên 1 (Lead / Agent)
> **Tech Stack:** Python 3.11+ · `dnslib` · `psutil` · `pywin32` · `cryptography` · SQLite (WAL) · (sẽ thêm) `websockets` · *(`pystray`, `Pillow` dùng cho tray UI của TV3)*
> **Tài liệu gốc bắt buộc bám sát:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`
> **Cập nhật:** 31/10/2026 (lần 2) — **đã sửa** AG-01 … 03, 05 … 09, 11 … 18, 20, 21 (mục 5.1). **Cần xác minh trên Windows thật:** AG-10, 19, 21 (cài đặt), 22 (mục 5.2). AG-04 thuộc TV3. **Việc tiếp theo của TV1: mục 2.1.**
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

> **Thứ tự ưu tiên:** làm từ hàng 1 xuống hàng 10; chỉ sang hàng sau khi hàng trước xong. Mục tiêu tối thiểu cho M3 là hàng 1–8.
> **Lưu ý:** tray UI (biểu tượng khay, toast, cửa sổ giao diện cho trẻ) **không phải việc của TV1** — thuộc TV3 (`frontend/readme.md` mục 2.2). TV1 chỉ cung cấp endpoint IPC (hàng 5).
> **Trạng thái (31/10, lần 2):** cả 10 hàng đã xong về **mã và test** (49 test đạt, kể cả chạy agent thật với server thật). Phần còn thiếu **chỉ là xác minh trên Windows thật** vì cần Administrator / máy ảo (mục 2.1).

| Ưu tiên | Việc | Lỗi | Hạn | Trạng thái |
|:-:|---|---|---|---|
| 1 | Vòng `tick()` chạy nền | AG-02 | M3 | ✅ xong |
| 2 | `device_id`/`child_id` thật; sự kiện vào SQLite để lên server | AG-07 | M3 | ✅ xong |
| 3 | Tính giờ mọi ứng dụng đang dùng, kể cả trình duyệt | AG-06 | M3 | ✅ xong |
| 4 | Khóa máy thật khi hết quota, ngoài lịch, `LOCK_NOW` | AG-03 | M3 | ✅ xong (kiểm chứng bằng `lock_fn` giả; khóa thật cần thử trên VM — mục 2.1) |
| 5 | **Endpoint IPC cho tray UI** + IPC đa luồng, chịu lỗi | AG-08 | **22:00 Chủ Nhật** | ✅ xong (mục 4) — TV3 có thể tích hợp thật |
| 6 | WebSocket client nhận lệnh khẩn | AG-01 | M3 | ✅ xong (LOCK_NOW tới sau 0,03 s) |
| 7 | Sửa SafeSearch để không phá Google Classroom/Docs/Gmail | AG-05 | M3 | ✅ xong |
| 8 | Nối agent với backend có xác thực thiết bị | — | M3 | ✅ chạy tốt với backend hiện tại; agent gửi `Bearer` cho HTTP và header `Authorization: Bearer` cho WebSocket — **đã chạy E2E với backend thật: 21/21 đạt** (`e2e_with_backend.py`) |
| 9 | Khởi động `block_server` và đặt/khôi phục DNS card mạng | AG-10 | khi còn thời gian | ⚠️ mã xong + test bằng đối tượng giả; chưa thử đổi DNS thật |
| 10 | Đổi tên miền cờ bạc thật sang tên trung tính | AG-13 | khi còn thời gian | ✅ xong |

**Các lỗi còn lại trong 5.2 (AG-22, AG-10, AG-19, AG-21) đều là mã đã viết, chỉ chờ xác minh trên Windows thật; AG-04 là của TV3; AG-23 là backlog (NÊN CÓ).**

### 2.1 Việc tiếp theo của TV1 — KHÔNG phải chờ ai

**Xác minh trên máy ảo Windows 10/11** (chụp snapshot trước; cần quyền Administrator; tài khoản của trẻ là tài khoản thường). Đây là việc quan trọng nhất còn lại vì nó quyết định demo chạy được hay không, và là mốc M3 "agent chạy thật".

| # | Kiểm tra | Cách làm | Kỳ vọng |
|:-:|---|---|---|
| 1 | Cài dịch vụ (AG-21) | `.\agent\scripts\install_service.ps1 -ServerUrl http://<ip-server>:8000` | `Get-Service OGKAgentService` = Running; không báo lỗi |
| 2 | Agent chạy trong phiên của trẻ (AG-22) | Đăng nhập tài khoản trẻ; Task Manager → tab Details | `pythonw.exe` chạy với `User name = SYSTEM`, `Session = 1`; trẻ **không** kết thúc được; `agent-service.log` có "Đã chạy agent trong phiên 1" |
| 3 | Dịch vụ tự chạy lại | Kết thúc tiến trình `pythonw.exe` bằng tài khoản admin | ≤ 10 giây sau tiến trình được chạy lại |
| 4 | Đếm giờ thật | Mở Chrome vài phút | `GET /ipc/status` (token ở `<data_dir>\public\ipc.json`): `total_active_seconds` tăng |
| 5 | **Khóa máy thật (AG-03)** | Đặt quota 3 phút trên web; dùng Chrome | Cảnh báo 1 phút → 60 s ân hạn → máy khóa; mở khóa thì khóa lại sau ≤ ~12 s; `LOCK_NOW` từ web khóa trong < 5 s |
| 6 | Ngoài khung giờ | Tắt ô 30 phút hiện tại trên lưới 7×48 | Khóa trong ≤ 5 s (không ân hạn) |
| 7 | DNS card mạng (AG-10) | `ipconfig /all`; `nslookup betting-sim-01.example.com`; mở `http://betting-sim-01.example.com` | DNS = 127.0.0.1; trả 127.0.0.1; thấy trang giải thích (cổng 80); `mail.google.com` vẫn vào được |
| 8 | Trả DNS khi dừng | `Stop-Service OGKAgentService` | Card mạng về DHCP, vẫn vào mạng bình thường |
| 9 | ACL (AG-18) | Dùng tài khoản trẻ đọc/ghi `<data_dir>` | Bị từ chối, trừ đọc `public\ipc.json` |
| 10 | Đo (kế hoạch + đề) | Task Manager; bấm giờ 1 giờ; script đo DNS | RAM agent (mục tiêu < 40 MB); sai số đếm giờ ≤ ±30 s/giờ; độ trễ DNS (đã đo trên máy dev: trung vị 0,3 ms) |
| 11 | Gỡ cài | `.\agent\scripts\uninstall_service.ps1` | Dịch vụ biến mất, DNS về DHCP |

Ghi số đo thật vào `tools/acceptance/results/` (TV3) hoặc vào bảng ở mục 5.2; sửa mọi lỗi phát hiện rồi chuyển hàng tương ứng từ 5.2 sang 5.1.

### 2.2 Việc phụ thuộc người khác (chỉ làm khi họ xong)

| Chờ ai | Khi nào | TV1 làm gì |
|---|---|---|
| **TV2** — xác thực thiết bị (BE-01/02/03) | sau 12:00 Chủ Nhật | `git pull`, chạy `python test_agent_fixes.py` và kịch bản E2E với server thật. Agent đã gửi `Bearer` cho HTTP và header `Authorization` cho WebSocket (khớp backend); chạy `python e2e_with_backend.py` |
| **TV2** — TLS (BE-10) | khi server có HTTPS | Đặt `OGK_PINNED_CERT_SHA256` hoặc `OGK_CA_FILE` rồi thử trên server thật (agent đã được test với máy chủ HTTPS/WSS cục bộ) |
| **TV3** — `tray_app.py` + bản build giao diện trẻ | Chủ Nhật 22:00 – Thứ Hai | Tích hợp: `ipc.json` ở **`<data_dir>\public\ipc.json`**; bật `require_tray_report_seconds` (ví dụ 180) khi tray đã báo `tray-status` đều |

### 2.3 Backlog (NÊN CÓ — làm sau, nếu còn thời gian)
AG-23 (ngân sách theo nhóm ứng dụng) ✅ đã xong ở mục 5.1. Còn lại: báo cáo/đo đạc phần Agent cho TV3.

---

## 3. Hợp đồng giao thức cần chốt ở M0

| Hạng mục | Đề xuất | Trạng thái |
|---|---|---|
| Xác thực HTTP của thiết bị | `Authorization: Bearer <access_token>` cho `/heartbeat`, `/events/batch`, `/requests`, `/policy/{id}` | ☐ chốt |
| Xác thực WebSocket | `ws://…/ws/device/{id}` + header `Authorization: Bearer <access_token>`; sai/thiếu token → server từ chối bắt tay (HTTP 403). `?token=` không còn dùng vì lọt vào log | ✅ agent đã theo |
| Lô sự kiện | Tối đa 500 sự kiện/lô; agent đẩy lặp đến khi hết hàng đợi | ☐ chốt |
| Lệnh khẩn | `LOCK_NOW`, `UNLOCK`, `ADD_TIME` (1–240 phút), `SYNC_POLICY`, `WIPE_LOCAL_CACHE`, `REQUEST_REJECTED` | ☐ chốt |

---

## 4. Endpoint IPC cho tray UI (TV1 cung cấp — hạn **22:00 Chủ Nhật 1/11**) — ✅ đã xong

Tray UI do **TV3** làm (biểu tượng khay, toast, cửa sổ giao diện; ngôn ngữ và cách tổ chức ghi ở `frontend/readme.md` mục 2.2). TV1 cung cấp máy chủ IPC `127.0.0.1` (`LocalIPCServer` trong `tray_ui/tray_manager.py`).

**Quy ước chung:** mọi `/ipc/*` cần header `X-Local-IPC-Token`; `Host` phải là `127.0.0.1[:cổng]` hoặc `localhost[:cổng]` (chống DNS rebinding); body JSON ≤ 64 KB; lỗi trả JSON `{"error": "..."}`.

| Endpoint | Kết quả |
|---|---|
| `GET /ipc/status` | Trạng thái: đồng hồ còn lại, khóa/ân hạn, `is_paired`, `websocket_connected`, `enforcing`, `policy_version`… |
| `GET /ipc/my-day` | "Hôm nay con đã dùng gì": `top_apps`, `top_domains`, `audit_logs`, `status` (NT5, F3) |
| `POST /ipc/request` | `{request_type, subject, reason}` → 201. Xin thêm giờ (`TIME_EXTENSION`) / báo chặn nhầm (`UNBLOCK_DOMAIN`) (NT3) |
| `POST /ipc/pair` | `{code, device_name}` → 201 `{ok, device_id, child_id}`; 400 `{error}` nếu mã sai hoặc máy **đã ghép đôi**. Không trả token/khóa |
| `GET /ipc/notifications?since=<ts>` | `{items: [{ts, title, message, category}]}` với `ts > since`; giữ tối đa 200 mục. `ts` tính bằng giây nên khi poll hãy dùng `since` = ts lớn nhất đã thấy và loại trùng theo (ts, title) |
| `GET /ipc/audit` | `{items: [{id, actor_name, ip_address, action, old_value, new_value, timestamp}]}` — nhật ký đổi luật của phụ huynh (NT5), agent tự tải lại khi ghép đôi và khi chính sách đổi |
| `GET /ipc/blocked` | `{items: [{ts, kind: "domain"\|"app", subject, reason, rule_owner}]}` mới nhất trước, tối đa 100, chỉ ở RAM, gộp chặn lặp cùng đối tượng trong 30 giây (NT4) |
| `POST /ipc/tray-status` | `{visible: true\|false}` → `{ok, agent_stopping}`. `visible=false` thì **agent tự dừng** (F5). Khuyến nghị tray gọi lúc khởi động và lặp lại ≤ 60 giây |
| `GET /`, `/assets/*` | Phục vụ bản build trong `agent/tray_ui/web/` (không cần token); 404 JSON nếu chưa có bản build |

**Cổng và token:** service / `--run` dùng cổng cố định **18153** và ghi **`<data_dir>\public\ipc.json`** = `{host, port, token}` (chỉ khi `publish_ipc_endpoint=True`; `data_dir` là `OGK_AGENT_DATA_DIR` hoặc `agent/data`). Thư mục `public\` là nơi DUY NHẤT tài khoản trẻ đọc được (ACL chặt, AG-18); file bị xóa khi agent dừng bình thường, nên tray cần chịu được trường hợp file cũ trỏ tới cổng đã chết. Tray đọc file rồi mở `http://127.0.0.1:18153/#token=<token>`; trang đọc token từ phần `#` và giữ trong bộ nhớ.
**Lưu ý thiết kế:** `POST /ipc/tray-status {visible:false}` khiến agent tự dừng (F5 chống chạy ẩn) — nghĩa là tiến trình tray của trẻ cũng có thể dừng agent. Điều này phù hợp đề (cấm "chống gỡ kiểu mã độc") nhưng cần nêu rõ khi vấn đáp.
**Watchdog F5 (đang tắt):** tham số `require_tray_report_seconds` (ví dụ 180) làm agent tự dừng nếu tray không báo `tray-status` đúng hạn. Hãy bật khi `tray_app.py` của TV3 đã chạy.

---

## 5. Lỗi agent: đã sửa và còn lại (người sửa: TV1)

### 5.1 Đã sửa (31/10/2026)

Kiểm chứng gồm: **49 test đạt** (test cũ 5 + 8 + 5 và `test_agent_fixes.py` 31, chạy được cả bằng `pytest`); *kiểm tra đột biến* (phá ngược 8 bản sửa trong bản sao thì các test tương ứng lỗi đúng chỗ, tức không "đạt rỗng"); và chạy kịch bản **agent thật + server thật qua HTTP / WebSocket / UDP**: **24/24 phép thử đạt, 0 traceback**.

| ID | Cách sửa | Kiểm chứng |
|---|---|---|
| ✅ AG-01 | Thêm `sync_client/ws_client.py`: client `websockets` đồng bộ, tự nối lại (1 → 30 s), `PING` mỗi 20 s, token trong header `Authorization` (không nằm trong URL), nối vào `start_background_sync`; lệnh có `command_id` chỉ xử lý một lần. | E2E: `LOCK_NOW` tới agent sau **0,03 s** (trước: > 12 s), `UNLOCK` 0,06 s, `ADD_TIME` 0,01 s, `SYNC_POLICY` 0,22 s. 2 test với máy chủ WebSocket cục bộ (nhận lệnh, gửi token, tự nối lại). |
| ✅ AG-02 | `OGKAgentOrchestrator` chạy luồng `ogk-tick-loop` gọi `tick()` mỗi 2 giây; chặn "nhảy vọt" khi máy ngủ (tối đa 5 chu kỳ); bắt lỗi từng chu kỳ; `stop()` dừng luồng và ghi `app_stop` cuối phiên. | E2E: giờ dùng tăng 0 → 4,1 s sau 4 s. |
| ✅ AG-03 | `ScreenTimeManager.lock_workstation()` (giãn cách 10 s, ghi `locked`): hết ân hạn → khóa + kết thúc ứng dụng giải trí/trò chơi; **ngoài khung giờ/lịch tuần → khóa ngay mọi ứng dụng** (kể cả học tập, đã có cảnh báo 10/5/1 phút); `LOCK_NOW` khóa tức thì và vòng tick khóa lại nếu trẻ mở khóa khi cờ còn bật; không thu nhỏ cửa sổ trong lúc ân hạn. Mọi hành động thật chỉ chạy khi `enable_real_actions=True` (service/`--enforce`). | 7 test dùng `lock_fn` giả (ân hạn, cooldown, gia hạn hủy khóa, ngoài lịch, SYSTEM được miễn). **Chưa gọi `LockWorkStation` thật** để khỏi khóa máy dev; xem AG-22. |
| ✅ AG-05 | SafeSearch chỉ khớp **chính xác** tên miền tìm kiếm (`www.google.com`, `google.com`, các ccTLD, `m.youtube.com`…), không khớp tên miền con. | Test + E2E DNS thật: `mail.google.com`, `classroom.google.com` trả IP Google thật; `www.google.com` vẫn → VIP. |
| ✅ AG-06 | Mọi ứng dụng không phải SYSTEM được tính giờ; nhóm `UNCLASSIFIED` (trình duyệt…) trừ vào hạn mức; STUDY/EDUCATION không trừ; cảnh báo giờ giới nghiêm áp cho mọi ứng dụng. | E2E trên máy thật: `chrome.exe` (UNCLASSIFIED) → giải trí 4,1 s sau 4 s (trước: 0). |
| ✅ AG-07 | `set_identity()` khi khởi động/sau ghép đôi (callback `on_paired`); `ScreenTimeManager(on_event=…)` chuyển mọi sự kiện F3 vào `cache.enqueue_f3_event` (bỏ ghi trùng ở callback); RAM giữ tối đa 500. | E2E: sự kiện mang `dev_…` và `child_id` thật; `app_start`, `locked` có trong hàng đợi. |
| ✅ AG-08 | `ThreadingHTTPServer`, timeout 5 s mỗi kết nối, `Content-Length` sai → 400 (> 64 KB → 413), body sai → 400, `Host` lạ → 403, lỗi nội bộ → 500 JSON không traceback; thêm các endpoint ở mục 4; phục vụ file tĩnh có chặn path traversal. | Test + E2E: kết nối treo không chặn `/ipc/status`; `Content-Length: abc` → 400. |
| ✅ AG-13 | Đổi sang `betting-sim-0N.example.com` trong `rules.py`, script và test. | `grep -rn "bet88\|fun88\|w88\|kubet" agent` rỗng; bảng phân loại vẫn 234 mục. |
| ✅ AG-14 | `app_stop` mang thời lượng của phiên vừa kết thúc. | Test: hai phiên 10 s và 7 s → `[10, 7]` (trước: cộng dồn). |
| ✅ AG-09 | Ghi SQLite tách khỏi đường DNS: `local_cache/event_writer.py` (`AsyncEventWriter`: hàng đợi RAM + luồng nền ghi theo lô trong một giao dịch, `cache.enqueue_f3_events_batch` giải mã token một lần/lô); xả trước khi đẩy lô lên server, khi đọc báo cáo và khi dừng; trần 50 000 mục; lệnh WIPE bỏ cả sự kiện chưa ghi. | **Đo trên agent thật + server thật:** truy vấn DNS bị chặn trung vị **7,5 → 0,3 ms** (p95 10,9 → 0,5; max 34,7 → 2,1); sau đợt 3000 gói DNS hồi phục sau **0,6 s** (trước: 3,1 s) và ghi đủ sự kiện (trước: 1225/3000). Test: `put()` < 0,2 ms; ghi lô nhanh hơn ghi từng cái ≥ 10 lần; gài ngược lại → đo được 7,4 ms/sự kiện. |
| ✅ AG-11 | `ScreenTimeManager.export_state/restore_state` + bảng `usage_state`; lưu mỗi 30 s và khi dừng. Khi khởi động, nếu giờ hệ thống thấp hơn mốc đồng hồ tin cậy đã lưu quá 120 s thì **giữ mốc cũ làm neo**, ghi `clock_tamper_detected`, báo `CLOCK_TAMPERED`; sang ngày mới thì đếm lại từ 0. | Test: quota, gia hạn và thống kê từng app còn nguyên sau khởi động lại; lùi giờ rồi khởi động lại không reset quota và đồng hồ tin cậy không lùi; máy tắt qua đêm không bị báo gian lận. |
| ✅ AG-12 | `_check_offline_expiry()` chạy lúc khởi động và mỗi 60 s trong vòng tick: quá `offline_expiry_days` không liên lạc được thì áp `SAFE_EDUCATIONAL` / `FAIL_OPEN` / `FAIL_CLOSED` lên bộ đếm giờ và DNS **đang chạy**, báo cho trẻ. Mỗi heartbeat thành công cập nhật mốc (`touch_last_synced`) và tải lại chính sách thật của phụ huynh. | Test cả 3 chế độ: áp dụng khi đang chạy, trả lại hạn mức 60 phút ngay khi heartbeat thành công. |
| ✅ AG-15 | DNS nghe **UDP + TCP** cùng cổng (forward TCP lên upstream khi client hỏi bằng TCP); nhóm luồng 32 + trần hàng chờ 512, gói dư bị bỏ; lõi `_process()` dùng chung cho UDP/TCP; `_safe_send` không in traceback khi đóng socket. | Test: truy vấn TCP (chặn, SafeSearch, nhiều truy vấn trên một kết nối, AAAA rỗng), kết nối rác; quá tải 300 gói với callback chậm → có gói bị bỏ, số luồng tăng ≤ 6, server phục hồi. |
| ✅ AG-16 | `build_tls12_ssl_context` mặc định **xác thực chứng chỉ** (CA lab qua `OGK_CA_FILE`/`ca_file`, hoặc kho CA hệ điều hành; chỉ tắt bằng `OGK_ALLOW_INSECURE_LAB=1`). Ghim SHA-256 kiểm tra **ngay trên kết nối dùng thật, trước khi gửi byte nào** (`PinnedHTTPSConnection`); với wss thì bắt tay TLS + ghim làm trước rồi mới chạy WebSocket trên socket đó nên token không bao giờ tới máy chủ giả mạo. | Test với máy chủ HTTPS và WSS thật cục bộ (chứng chỉ tự ký): ghim đúng → OK; ghim sai → `CertificatePinningError` và máy chủ không nhận request/handshake nào; không ghim, không CA → bị từ chối; CA lab → OK. |
| ✅ AG-17 | Khóa AES-256 **ngẫu nhiên** 32 byte lưu trong `ogk_storage.key`, bọc DPAPI **phạm vi máy**; khóa suy ra cũ chỉ còn để đọc dữ liệu cũ (tự di chuyển sang khóa mới ở lần ghi sau); bỏ nhánh mã hóa XOR tự chế (thiếu `cryptography` + DPAPI thì báo lỗi rõ ràng). | Test (DPAPI thật trên Windows): khóa khác khóa suy ra từ tên máy, tệp khóa ở dạng DPAPI và không chứa khóa thô, giải mã được sau khởi động lại, đọc được dữ liệu cũ, DB không chứa token thô. |
| ✅ AG-18 | `enforce_directory_acl_windows(strict=True)`: `/inheritance:r /T`, chỉ SYSTEM + Administrators (theo **SID**, chạy đúng trên Windows bản địa hóa) có Full; thư mục con `public\` (chỉ chứa `ipc.json`) mới cấp `Users:RX`. Chỉ bật ở service (`--strict-acl`) vì với tài khoản dev nó sẽ khóa chính bạn. | Test kiểm tra các lệnh `icacls` được dựng đúng (không chạy thật trên thư mục thử). Hiệu lực thật: kiểm tra #9 ở mục 2.1. |
| ✅ AG-20 | Bỏ hai danh sách từ khóa tiêu đề và nhánh phân loại trình duyệt theo tiêu đề; `window_title` được giữ trong chữ ký hàm nhưng bị bỏ qua (NT2). | Test. |
| ✅ AG-19 (mã) | `SvcDoRun` bắt mọi lỗi khởi động và ghi Event Log; log xoay vòng ra `agent-service.log` / `agent-session.log`; vòng heartbeat và vòng tick ghi log thay vì nuốt lỗi. | Mã + test gián tiếp; chạy dưới SCM: kiểm tra #1–#2 ở mục 2.1. |
| ✅ AG-21 (mã) | `requirements.txt`; `scripts/install_service.ps1`, `scripts/uninstall_service.ps1`; `python service.py service install\|start\|stop\|remove`; bỏ các `sys.path.insert` thừa (chỉ còn một dòng có điều kiện cho `pythonservice.exe`); bỏ `import os` lặp. | Cú pháp PowerShell hợp lệ; các lệnh dịch vụ cần Administrator nên chưa chạy thật (mục 2.1 #1, #11). |
| ✅ AG-23 | `ScreenTimePolicy.app_budgets` (client áp dụng khi chính sách đã xác thực HMAC; bỏ qua giá trị âm/không phải số). `ScreenTimeManager` có bộ đếm độc lập `group_seconds_used` theo nhóm (nhóm không có khóa riêng rơi về `BUDGET_FALLBACK`: SOCIAL/UNCLASSIFIED/INAPPROPRIATE/GAMES → ENTERTAINMENT, EDUCATION → STUDY); `None` = không giới hạn. Cảnh báo 10/5/1 phút theo từng nhóm (`APP_BUDGET_LOW`); hết ngân sách của RIÊNG một nhóm thì chỉ chặn/kết thúc ứng dụng thuộc nhóm đó (`APP_BUDGET_EXCEEDED`, sau ân hạn), **không khóa cả máy**; hạn mức ngày chung vẫn áp song song. Gia hạn của phụ huynh cộng cả vào ngân sách nhóm; bộ đếm được lưu/khôi phục qua khởi động lại và reset sang ngày mới; `FAIL_OPEN` offline bỏ ngân sách nhóm. | 4 test mới (35 test đạt): đếm độc lập, học tập không giới hạn, hết GAMES không khóa máy và không ghi lặp `blocked_app`, cảnh báo + gia hạn + khôi phục, áp dụng từ chính sách. |

**Sửa kèm theo (không nằm trong bảng lỗi):** nhật ký đổi luật của phụ huynh được tải về và lưu cục bộ (`fetch_and_cache_audit_logs`; trước đó không gì đổ dữ liệu vào bảng này nên màn hình NT5 của trẻ sẽ rỗng); lệnh `WIPE_LOCAL_CACHE` xóa cả danh sách "vừa bị chặn", thông báo và sự kiện chưa ghi; thông báo chặn cùng tên miền tối đa 1 lần/phút; lịch sử thông báo giới hạn 200 mục; `ThreadingHTTPServer` + timeout cho IPC.

### 5.2 Còn lại — cần xác minh trên Windows thật hoặc của người khác

Ký hiệu: 🔴 nghiêm trọng · 🟠 cao · 🟡 trung bình. "Đã xác nhận" = thấy khi chạy thật; "Từ mã" = chỉ đọc mã.

| ID | Người | Mức | Vị trí | Tình trạng | Việc còn lại |
|---|---|---|---|---|---|
| AG-22 | TV1 | 🔴 | `service.py` (`SessionProcessLauncher`, `Win32SessionApi`, `OGKWindowsService`) | **Kiến trúc Session 0.** Dịch vụ (SYSTEM, phiên 0) không thấy cửa sổ / không khóa được màn hình của trẻ. **Đã viết mã:** dịch vụ chỉ giám sát và chạy `service.py --run --user-session ...` **trong phiên đăng nhập đang hoạt động** bằng token SYSTEM nhân bản (`DuplicateTokenEx` + `SetTokenInformation(TokenSessionId)` + `CreateProcessAsUser`, desktop `winsta0\default`), chạy lại nếu thoát, đổi phiên khi người dùng chuyển, trả DNS về DHCP khi không có phiên nào. Logic giám sát đã test bằng API giả; gọi Win32 thật dưới tài khoản thường dừng gọn ở bước `SetTokenInformation` (thiếu đặc quyền SYSTEM) đúng kỳ vọng. *(Chưa chạy dưới SCM)* | Kiểm tra #1–#5 ở mục 2.1 trên VM. Nếu `CreateProcessAsUser` lỗi, đối chiếu `agent-service.log`. Cách nhanh cho demo: `python service.py --run --enforce` trong phiên người dùng |
| AG-10 | TV1 | 🟠 | `service.py` | `block_server` cổng 80 và đặt/khôi phục DNS card mạng (SYSTEM, `set_dns_to_localhost_all`). Đã test bằng đối tượng giả (khởi động, trả lời, gọi `restore` khi dừng) nhưng **cố ý không đổi DNS thật** trên máy dev. | Kiểm tra #7–#8 ở mục 2.1 |
| AG-19 / AG-21 | TV1 | 🟡 | `service.py`, `scripts/` | Mã và script đã có, cú pháp hợp lệ; chưa cài thật dưới SCM. | Kiểm tra #1, #11 ở mục 2.1 |
| AG-04 | TV3 | 🔴 | `tray_ui/tray_manager.py` (`TrayUIManager`) | Chưa có biểu tượng khay, toast và cửa sổ giải thích chặn thật trên máy trẻ (NT1, NT4, kiểm tra anti-stealth F5). **Thuộc TV3**, không phải TV1. Phần phía agent đã sẵn sàng: endpoint IPC (mục 4), `/ipc/tray-status`, watchdog F5. *(Từ mã)* | Xem `frontend/readme.md` mục 2.2. |

**Hạn chế đã biết (không phải lỗi mã — nên ghi vào báo cáo và chuẩn bị cho vấn đáp):**
- **Trang giải thích chặn chỉ hiển thị được với HTTP.** Với HTTPS, trình duyệt báo lỗi chứng chỉ khi tên miền bị chuyển về 127.0.0.1; nên luôn kèm toast giải thích lý do (NT4) và nêu giới hạn này.
- **Tiến trình tray của trẻ có thể dừng agent** qua `POST /ipc/tray-status {visible:false}` (F5: không hiển thị được biểu tượng thì agent phải dừng). Phù hợp đề (cấm "chống gỡ kiểu mã độc") nhưng đồng nghĩa với việc trẻ có thể chủ động tắt.
- **Khóa mã hóa bọc DPAPI phạm vi máy** bảo vệ khi sao chép CSDL đi nơi khác; bảo vệ trên chính máy này dựa vào ACL chặt (chỉ có hiệu lực sau khi cài dịch vụ với `--strict-acl`).
- Khi agent chưa chạy / không có ai đăng nhập, dịch vụ trả DNS về DHCP (ưu tiên không làm mất mạng thay vì chặn).
- `ipc.json` có thể còn sót (trỏ cổng đã chết) nếu agent bị kết thúc cứng; tray phải tự xử lý.

**Phần đã hoạt động tốt (đã xác nhận khi chạy):** ghép đôi (cả qua `/ipc/pair`); áp dụng chính sách ký HMAC và **từ chối chính sách bị sửa**; làm mới access token và xoay refresh token; DNS chặn đúng tên miền mô phỏng và tên miền con (UDP và TCP), không rò IPv6, chặn DoH và canary, chuyển tiếp đúng tên miền hợp lệ, miền NT6 không bị chặn; bảng phân loại 234 mục (≥ 200); sống sót sau gói tin rác và 3000 gói liên tiếp; IPC từ chối khi thiếu token; yêu cầu xin thêm giờ từ agent tới server; đẩy lô sự kiện lên server thật có `idempotency_key`; chính sách mới từ web tới agent sau 0,22 s qua WebSocket; lệnh `LOCK_NOW` / `UNLOCK` / `ADD_TIME` tới agent sau 0,01–0,06 s; xóa dữ liệu của phụ huynh làm sạch hàng đợi cục bộ. Các test đơn vị cũng đạt: SHA-256 chống đổi tên `.exe`, lịch tuần 7×48, giới nghiêm qua đêm, cảnh báo 10/5/1 phút và ân hạn 60 giây, phát hiện lùi đồng hồ 3 giờ (kể cả qua khởi động lại).

**Chưa kiểm thử được (cần VM Windows / người khác):** chạy dưới SCM; `LockWorkStation` thật; cổng 53/80 với Administrator và đổi DNS card mạng thật; ACL chặt thật; khay hệ thống và toast (TV3); kết nối HTTPS với server thật (backend chưa có TLS — đã test với máy chủ TLS cục bộ); RAM của agent; độ chính xác ±30 giây/giờ; **chạy lại E2E sau khi TV2 xong xác thực thiết bị (BE-01/02/03)**.

---

### 5.3 Đợt rà soát 2/11 (mã, đã test)
- **WebSocket gửi token bằng header** thay vì `?token=` (khớp hợp đồng backend); nối lại sau ghép đôi còn ~1 s (trước ~5 s).
- **Cửa sổ trẻ `tray_ui/desktop_ui.py` viết lại:** logic ở `child_view.py`, giao diện ở `child_window.html`. Bỏ dữ liệu mẫu, bỏ `bet88`, bỏ nút "hoạt động mẫu"/"ngắt ghép đôi", không gọi thẳng backend. Mọi thứ đi qua `/ipc/*` (đọc `ipc.json`), tự làm mới 3 s, escape dữ liệu chống XSS, `pywebview` đã vào `requirements.txt`. Cửa sổ này **không** báo `/ipc/tray-status` vì không phải biểu tượng khay (việc của `tray_app.py`).
- **Test mới:** `test_child_view.py` (9) và `e2e_with_backend.py` (21 phép thử với backend thật).

## 6. Hướng dẫn chạy thử

```powershell
cd agent
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
$env:OGK_AGENT_DATA_DIR = "$env:TEMP\ogk-agent-data"   # tránh ghi dữ liệu vào repo
python test_agent_full.py
python dns_proxy\test_dns.py
python process_monitor\test_monitor.py
python test_agent_fixes.py      # test hồi quy (35 test)
python test_child_view.py       # cửa sổ trẻ (9 test)
python e2e_with_backend.py      # agent thật + backend thật (cần thư viện backend)
# Windows: đặt $env:PYTHONUTF8=1 để console in được tiếng Việt/emoji
```
- **Các test không bao giờ khóa máy, kết thúc tiến trình, đổi DNS hay đổi ACL thật** (dùng `lock_fn` giả, `enable_real_actions=False`, đối tượng giả cho `icacls` / DNS card mạng).
- **Chạy agent thật trong phiên hiện tại:** `python service.py --run --server http://127.0.0.1:8000`. Mặc định *không* khóa/kết thúc gì; thêm `--enforce` để khóa máy thật (**nên thử trên máy ảo**). Tuỳ chọn: `--dns-port 10053`, `--block-port 8080` (trang giải thích chặn), `--dns-port 53 --manage-dns` (đổi DNS card mạng, cần Administrator), `--strict-acl`, `--verbose`.
- **Cài thành dịch vụ Windows (cần Administrator, nên dùng VM):** `.\scripts\install_service.ps1 -ServerUrl http://<ip>:8000` (tuỳ chọn `-PinnedCertSha256`, `-CaFile`, `-DataDir`); gỡ: `.\scripts\uninstall_service.ps1 [-RemoveData]`. Hoặc thủ công: `python service.py service --startup auto install`, rồi `python service.py service start`.
- Thử DNS (không cần Administrator, cổng 10053): `nslookup -port=10053 betting-sim-01.example.com 127.0.0.1`.

| Biến môi trường | Tác dụng |
|---|---|
| `OGK_AGENT_DATA_DIR` | Thư mục dữ liệu (mặc định `agent/data`; cài dịch vụ: `C:\ProgramData\OpenGuardKids`) |
| `OGK_SERVER_URL` | Địa chỉ OGK-Server (mặc định `http://127.0.0.1:8000`) |
| `OGK_PINNED_CERT_SHA256` | Vân tay SHA-256 chứng chỉ máy chủ để ghim |
| `OGK_CA_FILE` | CA tự ký của phòng lab (xác thực đầy đủ chuỗi + tên máy chủ) |
| `OGK_ALLOW_INSECURE_LAB=1` | **Chỉ để thử nghiệm:** tắt xác thực chứng chỉ TLS |
| `OGK_AGENT_STORAGE_KEY` | Khóa mã hóa cục bộ do người vận hành đặt (thay cho khóa ngẫu nhiên bọc DPAPI) |
| `OGK_MANAGE_DNS=0` | Dịch vụ không tự đổi DNS card mạng |

- Đừng commit `agent/data/`, `*.db*`, `__pycache__/`, `agent-*.log`.

## 7. Quy tắc Git và phân vùng file (đến 2/11)

- Đẩy thẳng vào `main`, **`git pull` trước khi sửa**, commit nhỏ và mô tả rõ.
- **TV1:** `agent/`, riêng `agent/tray_ui/tray_manager.py` (máy chủ IPC) do TV1 sửa. **TV3:** các file *mới* `agent/tray_ui/tray_app.py` (tiến trình khay) và `agent/tray_ui/web/` (bản build React, không sửa tay), cùng `tools/acceptance/`. **TV2:** `backend/`, `frontend/src/` sau commit gỡ agent giả của TV3.
- Sửa file ngoài phạm vi của mình: ghi trong commit và báo nhóm qua Zalo trước.
