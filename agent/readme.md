# 🛡️ OpenGuard Kids: Agent (TV1): việc còn lại

> **Hạn chót cả nhóm: 22:00 Thứ Sáu 06/11/2026.** **Đóng băng mã 12:00 Thứ Sáu.** Sau giờ này chỉ sửa lỗi nhỏ và nộp, không thêm tính năng.
> **Người phụ trách:** TV1 (Agent). **Vẽ giao diện** của máy con (HTML/CSS trong `Desktop_ui/`) là việc của TV2; TV1 làm logic, IPC và cung cấp dữ liệu. **Kiểm thử thủ công** (máy ảo, chạy giao diện thật, đo) là việc của TV3, nằm ở [frontend/readme.md](../frontend/readme.md) mục 2B và 2C, **không lặp lại ở đây**.
> **Tài liệu gốc để đối chiếu:** `MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. **Cách chạy dự án:** xem [start_project.md](../start_project.md). **Hợp đồng API giữa các phần** (backend ↔ agent ↔ giao diện): [backend/readme.md](../backend/readme.md) mục 3.0.
> **Chỉ liệt kê việc chưa xong.** Đã xong (xem `git log -- agent/readme.md`): lỗi AG-01…AG-23; giao diện trẻ không gọi thẳng backend/không dữ liệu mẫu/chống XSS; phản hồi của phụ huynh với yêu cầu của trẻ (NT3, `GET /ipc/requests`); gửi yêu cầu ở luồng nền; toast + cửa sổ nổi khi chặn (NT4) và khi khởi động (NT1); rà lược đồ sự kiện 7 trường/9 loại; bộ đo DNS; watchdog F5 bật mặc định; chốt chế độ hết hạn **SAFE_EDUCATIONAL**. **Phân vùng tệp và quy tắc tránh xung đột git:** [backend/readme.md](../backend/readme.md) mục 3.4 (agent logic là của TV1; HTML giao diện máy con là của TV2; không ai sửa tệp của người kia). Test tự động đạt: `test_agent_fixes` 39, `test_child_view` 13, `test_advanced_features` 12, `e2e_with_backend` 25.

Ký hiệu: ☐ chưa làm · 🔍 đã có mã, cần kiểm tra · 🔴 bắt buộc theo đề · 🟡 nên có · ⚪ tùy chọn · NC-n = tính năng nâng cao số n (danh sách chốt ở mục 1).

---

## 1. Tính năng nâng cao: phần Agent

**Đã viết xong + test tự động đạt** (`python test_advanced_features.py`, 12 test): NC-1, NC-4, NC-5, NC-6, NC-7, NC-10 (NC-8 và NC-11 không có việc ở agent; NC-11b nhiều phụ huynh tạm hoãn). Mã nằm ở `features/` (`focus.py`, `reminders.py`), `dns_proxy/doh_firewall.py`, `local_cache/cache_manager.py` (bảng `reminders`, `tasks`, `kv_store`), `sync_client/client.py` (đồng bộ + lệnh), `process_monitor/manager.py` (chặn trong giờ tập trung, nhắc nghỉ), `dns_proxy/rules.py`, `tray_ui/tray_manager.py` (IPC), `tray_ui/child_view.py` + `Desktop_ui/agent_controller.py` (dữ liệu và hành động cho giao diện). **Chưa chạy thử trên máy thật / máy ảo và chưa ghép với backend thật** (backend của TV2 chưa có endpoint mới), nên các mục dưới đây là việc còn lại.

| # | Việc còn lại | Ai | Ghi chú |
|:-:|---|:-:|---|
| 1.1 | **Ghép với backend thật** khi TV2 có endpoint: thêm vào `e2e_with_backend.py` các ca: chính sách có 4 trường mới (chữ ký HMAC khớp), nhắc nhở của phụ huynh tới máy trẻ, nhiệm vụ (tạo → trẻ báo xong → duyệt → `ADD_TIME` kèm `task_id`), `FOCUS_START`/`FOCUS_STOP` < 5 giây | TV1 (sau khi TV2 báo) | Agent đã chịu được backend cũ: endpoint chưa có (404) thì bỏ qua êm, không làm hỏng heartbeat |
| 1.2 | **Chạy thử trên máy ảo**: NC-10 (`--manage-dns --block-doh`, kiểm bằng Chrome/Edge bật "Secure DNS", kiểm luật `OGK-DoH-*` được gỡ khi dừng agent và khi chạy `uninstall_service.ps1`); NC-6 (chặn ứng dụng thật); NC-4 (toast thật) | TV3 kiểm (frontend/readme.md 2C), TV1 hỗ trợ | Chỉ trên máy ảo, có snapshot. Cần Administrator |
| 1.3 | **Giao diện máy con** vẽ phần mới (nhắc nhở, giờ tập trung, nhiệm vụ, mức an toàn khi mất kết nối) dựa trên dữ liệu đã có | TV2 | Xem "Hợp đồng IPC" ngay dưới |
| 1.4 | Cập nhật `Desktop_ui/Readme.md` (của TV3): lệnh chạy `python -m tray_ui.Desktop_ui.desktop_ui`, các IPC mới, giao diện không còn dữ liệu mẫu | TV1/TV3 | |

**Định dạng backend cần trả để agent nhận được** (agent đã cài đặt theo đúng các dạng này; xem thêm backend/readme.md 3.0):
- Chính sách: 4 trường `offline_weekday_limit_minutes`, `offline_weekend_limit_minutes`, `break_reminder_minutes`, `break_length_minutes` phải **có trong gói trả về và nằm trong phần ký HMAC** (agent đưa vào phần ký nếu thấy trong gói). Backend cũ thiếu trường vẫn dùng được (mặc định 30/45 và nhắc nghỉ tắt).
- `GET /api/v1/device/reminders` → `{"items": [{id, title, due_ts | due_at (ISO 8601), remind_before_minutes: [10,5,1]}]}` (cũng nhận mảng trần). Mục phụ huynh đã xóa không còn trong danh sách thì agent hủy nhắc nhở đó.
- `GET /api/v1/device/tasks` → `{"items": [{id, title, reward_minutes, status: ASSIGNED|CLAIMED|APPROVED|REJECTED, parent_note}]}`; `POST /api/v1/device/tasks/{id}/claim {note}` trả 200/201 (hoặc 409 nếu đã ghi nhận, agent coi là xong). Duyệt thì gửi `ADD_TIME {minutes, task_id, parent_note}`; từ chối thì chỉ cần trả `REJECTED` + `parent_note` ở danh sách (agent đồng bộ mỗi heartbeat hoặc ngay khi nhận lệnh `SYNC_TASKS`).
- Lệnh WebSocket/heartbeat: `FOCUS_START {minutes 1–240, reason}`, `FOCUS_STOP {}`, `SYNC_REMINDERS`, `SYNC_TASKS`.
- Sự kiện agent gửi lên `/events/batch` (type `quota_warning`, `subject` là mã ngắn): `clock_tamper_detected`, `agent_stopping`, `offline_expired`, `break_reminder`, `focus_start`, `focus_end`. **Backend không được từ chối các `subject` này** (và dùng 3 mã đầu để sinh thông báo NC-5).

**Hợp đồng IPC / giao diện máy con (TV2 vẽ):**
- Trạng thái giao diện (`get_state()` / `get_latest_state()`) có thêm: `reminders` (mỗi mục `id, source PARENT|CHILD, title, due_ts, remaining_seconds, status ACTIVE|DUE|DONE, local_only, can_delete=false`), `tasks` (`id, title, reward_minutes, status, parent_note, claim_pending`), `focus` (`active, ends_ts, remaining_seconds, started_by PARENT|CHILD, reason`), `offlineLimitMinutes`, `nextReminder` (`title, remaining_seconds`).
- Hàm gọi từ JavaScript (`window.pywebview.api.*`, trên `DesktopAgentController`): `add_reminder(title, minutes)`, `finish_reminder(id)`, `claim_task(task_id, note)`, `start_focus(minutes)`, `stop_focus()`. Mỗi hàm trả `{ok, message?, state}`; `message` là câu thân thiện từ agent (ví dụ "Bố/Mẹ đang đặt giờ tập trung, con chưa thay đổi được nhé."). Tiêu đề nhắc nhở/nhiệm vụ là văn bản tự do: **bắt buộc qua `esc()`** khi đưa vào HTML.
- IPC thô (nếu cần): `GET /ipc/reminders`, `POST /ipc/reminders {title, minutes}`, `POST /ipc/reminders/{id}/done`, `GET /ipc/tasks`, `POST /ipc/tasks/claim {task_id, note}`, `POST /ipc/focus {minutes}`, `POST /ipc/focus/stop`; `/ipc/status` thêm `focus`, `offline_limit_minutes`, `next_reminder`, `block_doh_active`.
- Thông báo (toast) mới: `REMINDER_NT`, `BREAK_NT`, `FOCUS_NT`, `TASK_NT` (chỉ toast, không đưa cửa sổ lên; chặn trong giờ tập trung đi qua `EXPLAINABLE_BLOCK_NT4` nên vẫn đưa cửa sổ lên).

**Hành vi đã chốt (để vấn đáp và báo cáo):** nhắc nhở và giờ tập trung **không tính vào hạn mức** và nhắc nghỉ **không khóa**; nhắc nhở do trẻ tự đặt **chỉ lưu trên máy** (tối thiểu hóa dữ liệu); giờ tập trung chặn game/mạng xã hội/giải trí nhưng ứng dụng học tập, ứng dụng chưa phân loại (trình duyệt) và danh sách miễn trừ NT6 vẫn dùng được; trẻ không dừng được phiên do Bố/Mẹ đặt; chặn DoH ở tầng mạng là **biện pháp giảm thiểu** theo danh sách điểm cuối đã biết (bị tắt mặc định, gỡ sạch khi dừng agent, tài khoản trẻ không tắt được luật vì cần Administrator).

## 2. Việc mã khác của Agent

| # | Mức | Việc | Chi tiết |
|:-:|:-:|---|---|
| 2.1 | 🟡 | Cập nhật `Desktop_ui/Readme.md` (của TV3): lệnh chạy mới `python -m tray_ui.Desktop_ui.desktop_ui`, ghi chú giao diện không còn dữ liệu mẫu, các IPC mới | |
| 2.2 | 🟡 | Phát hiện thiết bị bị thu hồi: khi server từ chối token (401) thì agent dừng đồng bộ và báo cho trẻ | Phối hợp kiểm thử thu hồi thiết bị (frontend/readme.md 2B-II) |

## 3. Kiểm thử thủ công

**Đã chuyển toàn bộ sang [frontend/readme.md](../frontend/readme.md) mục 2B (kiểm thử các tính năng hiện có) và 2C (kiểm thử tính năng nâng cao)** để TV3 theo dõi ở một nơi: máy ảo (cài dịch vụ, khóa, đếm giờ, DNS thật, ACL, RAM), chạy giao diện trẻ thật, watchdog F5 với khay thật, độ trễ DNS, đo hết hạn chính sách SAFE_EDUCATIONAL. TV1 hỗ trợ khi TV3 cần bật cờ hoặc đọc log; lỗi TV3 báo thì TV1 sửa.

## 4. Tài liệu và báo cáo (phần Agent)

| # | Mức | Việc |
|:-:|:-:|---|
| 4.1 | 🔴 | Viết chương Agent trong báo cáo: kiến trúc (service SYSTEM + IPC), đếm giờ, DNS proxy, kiểm soát ứng dụng, đồng bộ (ghép đôi, heartbeat 60 giây, WebSocket, ngoại tuyến), bộ đệm cục bộ + ACL, chống chạy ẩn. Thêm: nhắc nhở, chế độ tập trung, nhiệm vụ, chặn DoH ở tầng mạng. Sườn có sẵn ở `BaoCao_Suon.md` (chương 5.2, 6.1) |
| 4.2 | 🔴 | Nêu rõ **hạn chế đã biết**: trẻ có quyền Administrator thì vượt được; DoH chỉ được **giảm thiểu** bằng luật tường lửa theo danh sách điểm cuối đã biết, không phải bảo đảm tuyệt đối; hết hạn chính sách dùng mức do phụ huynh đặt trước (NC-1) |
| 4.3 | 🔴 | Ghi **phạm vi sử dụng hợp pháp** (đề yêu cầu có trong tài liệu) |
| 4.4 | 🔴 | Chuẩn bị vấn đáp cá nhân: ghép đôi, heartbeat, idempotency key, HMAC + chống hạ cấp phiên bản, ACL, vì sao DNS proxy chặn được tên miền con, bảo vệ lựa chọn **SAFE_EDUCATIONAL** (ghi chú dưới), tại sao nhắc nhở của trẻ chỉ lưu trên máy (tối thiểu hóa dữ liệu) |

**Quyết định đã chốt: chế độ chính sách hết hạn = `SAFE_EDUCATIONAL`** (mất kết nối quá 7 ngày, `--offline-days`): giữ lọc web + SafeSearch, ứng dụng học tập vẫn dùng (NT6), giải trí giới hạn ở **mức phụ huynh đặt trước** (NC-1; mặc định 30 phút ngày thường / 45 phút cuối tuần). Lý do: không khóa trẻ khỏi việc học khi server/mạng nhà hỏng (khác FAIL_CLOSED), nhưng ngắt mạng cũng không giúp trẻ dùng máy tự do (khác FAIL_OPEN). Hạn chế phải nói thẳng khi vấn đáp: nếu phụ huynh chưa đặt thì dùng con số mặc định của nhóm.

## 5. Lịch gợi ý đến hạn chót (tự điều chỉnh)

| Thời điểm | Việc |
|---|---|
| Thứ Tư 04/11, tối | **Đã viết xong mã NC-1, 4, 5, 6, 7, 10 + test** (chưa commit): commit nhỏ theo từng tính năng, `git pull` trước, đẩy lên để TV2 vẽ giao diện và nối backend; báo TV2 đọc mục 1 |
| Thứ Năm 05/11, sáng | Ghép với backend thật khi TV2 có endpoint (1.1); sửa lỗi TV3/TV2 báo |
| Thứ Năm 05/11, chiều | Kiểm cùng TV2 từng tính năng đã nối; đẩy bản cho TV3 kiểm thử lượt 2 trước 18:00 |
| Thứ Năm 05/11, tối | Chạy thử NC-10 trên máy ảo cùng TV3 (1.2) |
| Thứ Sáu 06/11, 12:00 | **Đóng băng mã.** Mục chưa xong chuyển thành "hướng phát triển" trong báo cáo |
| Thứ Sáu 06/11, 12:00 → 20:00 | Chạy lại toàn bộ test; hoàn thiện báo cáo chương Agent; ảnh chụp và số đo |
| Thứ Sáu 06/11, **22:00** | **Nộp** |

## 6. Cách chạy và kiểm thử nhanh

- Chạy dự án: xem [start_project.md](../start_project.md). Giao diện máy con: `python -m tray_ui.Desktop_ui.desktop_ui` (agent phải đang chạy; **mở trong 3 phút đầu** vì watchdog F5 đang bật, hoặc thêm `--no-tray-watchdog` khi chỉ thử agent).
- Bộ test: `python test_agent_fixes.py`, `python test_advanced_features.py`, `python test_child_view.py`, `python test_agent_full.py`, `python dns_proxy/test_dns.py`, `python process_monitor/test_monitor.py`, `python e2e_with_backend.py` (đặt `$env:PYTHONUTF8 = 1`).
- Agent mặc định ở **chế độ an toàn**: không khóa máy, không đổi DNS, không đổi ACL, không đổi tường lửa. Chỉ bật `--enforce`, `--manage-dns`, `--strict-acl`, `--block-doh` trên **máy ảo**.
- Không commit: `agent/data/` (đã vào `.gitignore`), `__pycache__/`, `.venv/`, `*.db*`.
