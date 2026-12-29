# Báo cáo Rà soát Lỗi Ảnh hưởng Trực tiếp đến Trải nghiệm Người dùng (OpenGuard Kids)

Tài liệu này tổng hợp toàn bộ các lỗi đã được kiểm chứng trực tiếp trong mã nguồn (`agent/`, `tools/installer/`, `backend/`, `frontend/`), phân loại theo mức độ tác động đến trải nghiệm thực tế của **Trẻ (máy Windows)** và **Phụ huynh (Web Dashboard & Bộ cài)**.

> [!IMPORTANT]
> **5 nhóm lỗi mức P0** dưới đây gây hỏng trực tiếp luồng sử dụng chính (mất 100% báo cáo sau khi cài mới, nháy cửa sổ đen mỗi 30 giây, kẹt vòng lặp khóa máy 2 giây không thể xin thêm giờ, mất nút mở khóa trên web, hoặc mất mạng Wi-Fi). Nên ưu tiên sửa nhóm P0 trước khi nộp bài / demo.

---

## Mức P0 — Nghiêm trọng (Làm hỏng luồng sử dụng chính)

### 1. `[Agent ↔ Backend]` Sự kiện `dev_local` trước khi ghép đôi làm kẹt vĩnh viễn toàn bộ báo cáo gửi lên Web phụ huynh (HTTP 403)
- **Trải nghiệm gặp phải:** Ngay sau khi cài `OGK-Setup.exe`, dịch vụ chạy trước 1–5 phút rồi người dùng mới nhập mã ghép đôi 8 ký tự. Sau khi ghép đôi thành công, trạng thái vẫn hiện *Online*, nhưng **100% dữ liệu sử dụng ứng dụng, lịch sử web bị chặn và cảnh báo gian lận không bao giờ xuất hiện trên Web phụ huynh** (suốt 90 ngày).
- **Nguyên nhân trong code:**
  - Khi chưa ghép đôi (`creds is None`), [request_store.py](file:///d:/Project/OpenGuardKids/agent/local_cache/request_store.py#L63-L66) và [L118-L124](file:///d:/Project/OpenGuardKids/agent/local_cache/request_store.py#L118-L124) vẫn ghi các sự kiện `app_start`, `domain_query` vào bảng SQLite `offline_events` với `device_id = "dev_local"`, `child_id = 1`, `synced = 0`.
  - Sau khi ghép đôi (nhận `device_id` thật), `flush_offline_events()` trong [heartbeat.py](file:///d:/Project/OpenGuardKids/agent/sync_client/heartbeat.py#L109-L121) lấy 200 dòng cũ nhất (`ORDER BY ts ASC`), luôn vướng các dòng `"dev_local"` ở đầu hàng đợi.
  - Server [telemetry.py](file:///d:/Project/OpenGuardKids/backend/app/api/telemetry.py#L105-L106) kiểm tra `ensure_device_matches` thấy `dev_local != device.id` nên trả **HTTP 403** cho cả lô; Agent `break` ngay mà không xóa hay cập nhật các dòng `"dev_local"` đó (lỗi tương tự cũng xảy ra với `offline_requests` ở [feature_store.py](file:///d:/Project/OpenGuardKids/agent/local_cache/feature_store.py#L31-L33)).
- **Cách sửa:** Không ghi `offline_events` khi chưa ghép đôi, đồng thời khi ghép đôi xong thì cập nhật/xóa mọi dòng có `device_id != current_device_id` trong `offline_events` và `offline_requests`.

---

### 2. `[Agent]` Nhấp nháy 2 cửa sổ đen/xanh (`powershell.exe` & `tasklist.exe`) cướp bàn phím mỗi 30 giây
- **Trải nghiệm gặp phải:** Cứ mỗi 30 giây trên màn hình của trẻ lại nháy lên 2 cửa sổ console rồi tắt, làm **mất con trỏ gõ phím** khi trẻ đang soạn bài và làm thu nhỏ ứng dụng/game toàn màn hình.
- **Nguyên nhân trong code:** `OGK-Agent.exe` đóng gói dạng `--noconsole` và chạy trong desktop `winsta0\default` của trẻ, nhưng tất cả lệnh gọi tiến trình con đều thiếu cờ `creationflags=subprocess.CREATE_NO_WINDOW`:
  - [bypass_detector.py](file:///d:/Project/OpenGuardKids/agent/features/bypass_detector.py#L60-L62) *(gọi `powershell` và `tasklist` mỗi 30 giây)*
  - [adapter_config.py](file:///d:/Project/OpenGuardKids/agent/dns_proxy/adapter_config.py#L28), [L49](file:///d:/Project/OpenGuardKids/agent/dns_proxy/adapter_config.py#L49), [L76](file:///d:/Project/OpenGuardKids/agent/dns_proxy/adapter_config.py#L76), [L95](file:///d:/Project/OpenGuardKids/agent/dns_proxy/adapter_config.py#L95)
  - [doh_firewall.py](file:///d:/Project/OpenGuardKids/agent/dns_proxy/doh_firewall.py#L48), [acl.py](file:///d:/Project/OpenGuardKids/agent/local_cache/acl.py#L48), [windows_service.py](file:///d:/Project/OpenGuardKids/agent/agent_core/windows_service.py#L59)
- **Cách sửa:** Thêm `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)` vào tất cả lệnh `subprocess` (và dùng `psutil.process_iter` thay cho `tasklist` trong `bypass_detector.py`).

---

### 3. `[Agent]` Ba lỗi khóa máy nghiêm trọng: Cửa sổ "Góc của con" tự trừ giờ giải trí, vòng lặp khóa 2 giây không thể "Xin thêm giờ", và khóa luôn tài khoản Admin của Bố/Mẹ
- **3a. Cửa sổ của trẻ tự đốt hạn mức giải trí & khóa lặp sau 2 giây:**
  - **Vị trí:** [classifier.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/classifier.py#L98-L103), [manager.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L25), [L868-L877](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L868-L877).
  - **Hiện tượng:** `ogk-goccuacon.exe` không có trong `default_system_apps` nên bị xếp loại `UNCLASSIFIED` → **trẻ chỉ mở cửa sổ OpenGuard Kids xem giờ/nhiệm vụ cũng bị trừ vào giờ giải trí** và bị ghi vào Top ứng dụng. Tệ hơn, khi hết giờ và máy bị khóa, thông báo ghi *"Con có thể bấm 'Xin thêm giờ' sau khi mở khóa"*, nhưng khi trẻ nhập mật khẩu Windows vào lại (>10 giây nên đã hết `lock_cooldown_seconds`), chỉ **0–2 giây sau** `tick()` thấy `ogk-goccuacon.exe` (hoặc trình duyệt cũ) liền **khóa sập màn hình lại ngay**, trẻ không thể bấm xin thêm giờ hay chuyển sang phần mềm học tập.
- **3b. Nút "+15 phút" / Duyệt xin thêm giờ vô tác dụng trong giờ giới nghiêm hoặc ô lịch khóa:**
  - **Vị trí:** [manager.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L581-L593), [L768-L785](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L768-L785).
  - **Hiện tượng:** Trong khung giờ nghỉ trưa (`12:00–14:00` mặc định của lịch tuần) hoặc tối sau `21:00`/`22:00`, phụ huynh bấm **"+15 phút"** hoặc duyệt yêu cầu xin giờ → máy con hiện thông báo *"🎉 Bố/Mẹ vừa cộng thêm +15 phút!"*, trẻ mở khóa vào thì **2 giây sau bị khóa lại liên tục** vì `grant_extension()` chỉ cộng quota ngày mà không tạm miễn trừ `is_curfew_active()`.
- **3c. Khóa luôn tài khoản Windows Administrator của phụ huynh trên cùng máy:**
  - **Vị trí:** [windows_service.py](file:///d:/Project/OpenGuardKids/agent/agent_core/windows_service.py#L123-L137), [session_launcher.py](file:///d:/Project/OpenGuardKids/agent/agent_core/session_launcher.py#L234-L275).
  - **Hiện tượng:** Khi máy đang hết giờ hoặc đang `LOCK_NOW`, phụ huynh dùng *Switch User* đăng nhập vào tài khoản Admin của mình để kiểm tra hoặc gỡ phần mềm thì dịch vụ cũng chạy `--enforce` trong phiên Admin và **khóa luôn màn hình của phụ huynh sau 2 giây**.
- **Cách sửa:** Đưa `ogk-goccuacon.exe` / `ogk-agent.exe` vào `default_system_apps` + cấp khoảng đệm 20–30 giây sau khi mở khóa màn hình; cho `grant_extension(minutes)` tạm mở `curfew_override_until_ts = now + minutes * 60`; không gọi `LockWorkStation` trên phiên đăng nhập thuộc nhóm `Administrators`.

---

### 4. `[Web Phụ huynh ↔ Backend]` Trạng thái khóa máy (`isLocked`) chỉ lưu tạm trên RAM trình duyệt — Tải lại trang làm biến mất nút "Mở khóa máy"
- **Trải nghiệm gặp phải:**
  1. Phụ huynh bấm **"Khóa máy ngay"**, sau đó bấm `F5` tải lại trang (hoặc đóng tab, hoặc mở web trên điện thoại) → biến `isLocked` về lại `false`, nút duy nhất trên Dashboard hiện chữ **"Khóa máy ngay"** — **phụ huynh mất hoàn toàn nút "Mở khóa máy"** trong khi máy con đang bị khóa cứng mỗi 10 giây!
  2. Ngược lại, nếu đang khóa mà phụ huynh bấm **"+15 phút"**, Agent đã tự mở khóa (`is_locked_by_parent = False` ở [extras.py](file:///d:/Project/OpenGuardKids/agent/sync_client/extras.py#L201)), nhưng `handleAddTime` trên web không reset `isLocked` nên nút web vẫn kẹt chữ **"Mở khóa máy"**.
- **Nguyên nhân trong code:** [App.jsx](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L32), [L448-L493](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L448-L493); bảng `Device` trong [models.py](file:///d:/Project/OpenGuardKids/backend/app/models.py#L78-L96) không có cột `is_locked`, và [DashboardPage.jsx](file:///d:/Project/OpenGuardKids/frontend/src/pages/DashboardPage.jsx#L224-L227) dùng chung một chuỗi màu CSS y hệt nhau cho cả 2 trạng thái Khóa / Mở khóa.
- **Cách sửa:** Lưu `is_locked` trong DB/Heartbeat (hoặc tách thành 2 nút **Khóa máy** và **Mở khóa** riêng biệt luôn bấm được), đồng thời `setIsLocked(false)` trong `handleAddTime`.

---

### 5. `[Agent & Bộ cài]` Mất sạch Internet khi Wi-Fi kết nối sau lúc bật máy (kèm `--block-doh`), lọt bộ lọc 100% qua IPv6 DNS & kẹt mạng sau khi gỡ
- **Trải nghiệm gặp phải:**
  1. **Mất mạng 100%:** Khi bật máy, dịch vụ chạy trước khi Wi-Fi kịp kết nối (`Status != 'Up'`), `_dns_up()` không đổi DNS card Wi-Fi và không bao giờ chạy lại ([windows_service.py](file:///d:/Project/OpenGuardKids/agent/agent_core/windows_service.py#L88-L96)). Nếu lúc cài tích **Chặn DoH**, tường lửa `OGK-DoH-DNS53` chặn cổng 53 ra router DHCP → **máy mất hoàn toàn Internet** (cũng xảy ra khi tắt/bật lại Wi-Fi).
  2. **Vượt rào 100% trên mạng cáp quang Việt Nam (IPv6):** [adapter_config.py](file:///d:/Project/OpenGuardKids/agent/dns_proxy/adapter_config.py#L76) chỉ đổi DNS IPv4. Trên mạng Viettel/VNPT/FPT cấp IPv6 mặc định, Windows ưu tiên hỏi DNS IPv6 của router → nếu không tích `--block-doh` (mặc định bộ cài không tích), **trình duyệt vào thẳng mọi trang bị chặn**.
  3. **Mất mạng sau khi gỡ cài đặt:** [remove.ps1](file:///d:/Project/OpenGuardKids/tools/installer/remove.ps1#L9-L11) chỉ trả DHCP cho các card đang `Status -eq "Up"` lúc bấm Uninstall; card nào đang tắt (ví dụ rút dây LAN hoặc tắt Wi-Fi) sẽ kẹt cứng DNS `127.0.0.1`.
- **Cách sửa:** Quét định kỳ các card mạng mới `Up` để trỏ DNS; xử lý thêm IPv6 (`::1` hoặc vô hiệu hóa DNS IPv6 tĩnh khi lọc); khi gỡ cài đặt thì reset toàn bộ các card đang trỏ `127.0.0.1` bất kể `Up`/`Disconnected`.

---

## Mức P1 — Cao (Hỏng tính năng quan trọng, vỡ giao diện, cướp tiêu điểm)

### 6. `[Web Phụ huynh & Giao diện trẻ]` Kẹt cứng luồng thu hồi & ghép đôi lại thiết bị
- **Ba lỗi nối tiếp nhau:**
  1. **Web không có nút gỡ thiết bị:** Backend đã có `/api/v1/enroll/revoke/{id}`, nhưng [DevicesPage.jsx](file:///d:/Project/OpenGuardKids/frontend/src/pages/DevicesPage.jsx#L1-L59) chỉ hiện *"Đã ghép đôi: X máy"* mà không có danh sách máy hay nút **Gỡ thiết bị** (và trước khi ghép đôi, thanh tiêu đề [PortalShell.jsx](file:///d:/Project/OpenGuardKids/frontend/src/layout/PortalShell.jsx#L53-L71) hiển thị câu lỗi ngữ pháp *"máy Chưa ghép đôi đang ngoại tuyến, lần cuối Chưa có dữ liệu"*).
  2. **Cửa sổ trẻ ẩn vĩnh viễn ô nhập mã ghép đôi sau khi bị thu hồi:** Khi bị thu hồi, `is_paired` vẫn là `True` nên [main_desktop_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/main_desktop_view.py#L779-L790) rơi vào nhánh `else if (revoked)` **không vẽ form nhập mã**, lại hướng dẫn *"nhập ở đây sau khi phần mềm khởi động lại"* — nhưng khởi động lại vẫn không bao giờ hiện ô nhập!
  3. **Ghép lại sang hồ sơ trẻ mới bị lỗi `PolicyIntegrityError`:** [pairing.py](file:///d:/Project/OpenGuardKids/agent/sync_client/pairing.py#L55-L70) ghi đè `device_state` trước rồi mới kiểm tra `initial_policy`, nếu hồ sơ mới có `version` thấp hơn hồ sơ cũ (`v1 < v5`) sẽ văng lỗi từ chối chính sách cũ nửa chừng.

---

### 7. `[Giao diện trẻ]` Vỡ nát toàn bộ giao diện "Góc của con" & Mini Tray khi mất Internet
- **Trải nghiệm gặp phải:** Dự án hỗ trợ chế độ Offline, nhưng khi máy con mất Internet (hoặc test mạng LAN không ra ngoài), cả cửa sổ chính lẫn ô nhỏ góc trái bị vỡ hoàn toàn: **cả 6 tab và 3 hộp thoại popup hiện chồng đè lên nhau cùng lúc**, các biểu tượng SVG phóng to tràn kín màn hình.
- **Nguyên nhân trong code:** [main_desktop_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/main_desktop_view.py#L85) và [mini_tray_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/mini_tray_view.py#L24) tải Tailwind trực tiếp từ `<script src="https://cdn.tailwindcss.com"></script>` mà không nhúng CSS cục bộ và không có CSS dự phòng cho `.hidden`.

---

### 8. `[Giao diện trẻ]` Treo Windows khi Sign out / Restart, tự bật cửa sổ đè lên bài học do tracker ngầm & phình đĩa `%TEMP%`
- **Các lỗi vòng đời cửa sổ trong [window_manager.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/window_manager.py) & [desktop_ui.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/desktop_ui.py):**
  1. **Chặn tắt máy / đăng xuất Windows:** `on_main_closing` ([window_manager.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/window_manager.py#L48-L52)) luôn trả `False`, khiến WinForms đặt `Cancel = True` kể cả khi Windows đang `Sign out` / `Restart`, làm hiện màn hình *"OpenGuard Kids is preventing you from restarting"*.
  2. **Tự bật cửa sổ 1160×760 đè lên màn hình khi đọc web bình thường:** Mở Firefox (tự hỏi `use-application-dns.net`) hoặc mở trang báo/học tập có nhúng nút Like `facebook.com`/`tiktok.com` đều phát sự kiện `EXPLAINABLE_BLOCK_NT4` ([dns_server.py](file:///d:/Project/OpenGuardKids/agent/dns_proxy/dns_server.py#L165-L183)) → [window_manager.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/window_manager.py#L251-L256) gọi `open_or_focus_desktop_ui()` kéo cửa sổ lớn đè lên màn hình đang học mỗi 20–60 giây.
  3. **Mini Tray mất ghim trên cùng & bị tắt hẳn bằng `Alt+F4`:** `_bring_window_to_front_windows` gọi `HWND_NOTOPMOST` ([L68](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/window_manager.py#L68)) làm ô nhỏ mất cờ `on_top=True` ngay lần thu nhỏ đầu tiên.
  4. **Mở trùng nhiều tiến trình & phình `%TEMP%`:** Không có Mutex chống mở trùng `OGK-GocCuaCon.exe`; mỗi lần mở tạo một thư mục `%TEMP%\ogk_wv2_<pid>` nặng 50–150 MB không bao giờ xóa ([desktop_ui.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/desktop_ui.py#L16-L18)) và gặp lỗi *"Microsoft Edge can't read and write to its data directory"* nếu mở qua UAC Admin.
  5. **Quá tải IPC/SQLite ngầm:** Cả cửa sổ chính lẫn ô nhỏ (kể cả lúc đang ẩn) cùng gọi `get_latest_state()` mỗi 2.5–3 giây ([agent_controller.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/agent_controller.py#L121)), bắn ~350 request HTTP/phút và ép SQLite gom báo cáo 7 ngày liên tục mỗi 1.3 giây.

---

### 9. `[Agent]` Watchdog chống chạy ẩn (F5) tự tắt nhầm Agent và khóa bảo vệ 30 phút khi laptop ngủ (Sleep)
- **Trải nghiệm gặp phải:**
  1. Gập màn hình laptop đi ngủ >3 phút rồi mở lên: `time.time() - last > 180` đúng ngay lập tức ([ipc_handlers.py](file:///d:/Project/OpenGuardKids/agent/agent_core/ipc_handlers.py#L59-L66)) → Agent tự sát, giết luôn cửa sổ *Góc của con* đang mở và gửi cảnh báo giả `agent_stopping` cho phụ huynh. Nếu gập/mở 3 lần trong 10 phút, dịch vụ **tạm dừng toàn bộ bảo vệ suốt 30 phút** ([session_launcher.py](file:///d:/Project/OpenGuardKids/agent/agent_core/session_launcher.py#L158-L161)).
  2. Khi bật máy đứng ở màn hình đăng nhập Windows chưa ai vào, dịch vụ vẫn chạy Agent (nhưng chưa mở được Tray UI) nên cứ **3 phút lại tự dừng và bắn 1 cảnh báo giả** lên phụ huynh ([session_launcher.py](file:///d:/Project/OpenGuardKids/agent/agent_core/session_launcher.py#L242-L265)).

---

### 10. `[Web Phụ huynh ↔ Agent]` 4 ô nhập "Lý do giải thích minh bạch cho con" không hề tới được máy của trẻ + Lỗi quản lý tên miền
- **4 ô lý do bị "hỏng ngầm":** Phụ huynh sửa lý do và nhận thông báo xanh *"Đã cập nhật lý do..."*, nhưng trẻ không bao giờ thấy:
  1. *Sửa lời nhắn duyệt yêu cầu* ([App.jsx](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L348-L355)): chỉ lưu `localStorage`.
  2. *Sửa lý do chặn nhóm nội dung web* ([App.jsx](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L397-L408)): chỉ lưu `localStorage`.
  3. *Lý do chặn/mở tên miền tùy chỉnh* ([App.jsx](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L427-L430)): chỉ lưu `localStorage`.
  4. *Lý do chặn ứng dụng `.exe`* ([AppRulesTable.jsx](file:///d:/Project/OpenGuardKids/frontend/src/components/policies/AppRulesTable.jsx#L298-L309)): có lưu lên DB nhưng [classifier.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/classifier.py#L215-L238) trên máy con bỏ qua trường `reason` và luôn hiện câu cứng.
- **3 lỗi danh sách tên miền tùy chỉnh:**
  1. Phụ huynh duyệt yêu cầu `UNBLOCK_DOMAIN` của con: [reports.py](file:///d:/Project/OpenGuardKids/backend/app/api/reports.py#L212-L230) thêm vào whitelist nhưng không xóa khỏi blacklist, còn [ogkAdapter.js](file:///d:/Project/OpenGuardKids/frontend/src/services/ogkAdapter.js#L409-L416) đọc blacklist trước → duyệt xong trên Web vẫn hiện **"Đang chặn"**!
  2. Không có nút **Xóa** tên miền đã thêm trong [PoliciesPage.jsx](file:///d:/Project/OpenGuardKids/frontend/src/pages/PoliciesPage.jsx#L269-L366) (và nếu lỡ đổi `google.com`/`youtube.com` sang *Cho phép* thì mất luôn SafeSearch không sao xóa lại được).
  3. Dán nguyên URL `https://...` vào ô tên miền vẫn hiện thông báo xanh thành công giả rồi 300ms sau bị server trả lỗi 422 ([App.jsx](file:///d:/Project/OpenGuardKids/frontend/src/App.jsx#L387-L442)).

---

## Mức P2 — Trung bình (Sai lệch số liệu, mất trạng thái tab, lỗi thao tác form)

### 11. `[Agent & Backend & Web]` Sai lệch số liệu thời gian, đồng hồ đếm ngược & cảnh báo lịch tuần
- **Số phút hôm qua / máy cũ cộng dồn sang hôm nay:** Khi máy con chưa bật trong ngày mới (hoặc có máy cũ ngoại tuyến), `GET /auth/me` ([auth.py](file:///d:/Project/OpenGuardKids/backend/app/api/auth.py#L444-L457)) và [ogkAdapter.js](file:///d:/Project/OpenGuardKids/frontend/src/services/ogkAdapter.js#L379-L386) vẫn lấy nguyên `entertainment_used_sec` cũ cộng vào hôm nay (báo *"Đã hết giờ"* ngay sáng sớm).
- **Dùng 1 ứng dụng liên tục hiện `0 phút` trên biểu đồ & vắt phiên qua ngày hôm sau:** `ScreenTimeManager` chỉ ghi `APP_STOP` khi trẻ chuyển sang cửa sổ khác ([manager.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L684-L702)), không đóng phiên khi máy khóa/idle hoặc qua 00:00 → chơi 1 game liên tục 45 phút thì biểu đồ Top 10 vẫn hiện `0 phút`, và sáng hôm sau mở máy lại bị cộng 45 phút của tối hôm trước vào ngày mới.
- **Hết sạch giờ nhưng giao diện trẻ vẫn báo "Còn 1 phút" (`1p`):** Do công thức làm tròn lệch `(used_ent + 0 + 59) // 60 - (used_ent // 60) == 1` trong 59/60 trường hợp ở [child_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/child_view.py#L156-L162).
- **Lịch tuần 7×48 khóa sập máy không báo trước, không có 60 giây lưu bài:** `get_minutes_until_curfew()` ([manager.py](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L521-L537)) bỏ qua bảng `weekly_schedule` 7×48, và khi chạm ô khóa thì đặt `grace_period_remaining_seconds = 0.0` ([L780-L784](file:///d:/Project/OpenGuardKids/agent/process_monitor/manager.py#L780-L784)) làm trẻ mất bài đang làm dở.
- **Lệch múi giờ UTC vs UTC+7:** [reports.py](file:///d:/Project/OpenGuardKids/backend/app/api/reports.py#L296-L344) dùng giờ cục bộ của máy chạy server không ghim `UTC+7`; nhật ký đổi luật trên máy trẻ hiển thị chuỗi ISO UTC thô lệch 7 tiếng và cắt cụt JSON ở 80 ký tự ([child_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/child_view.py#L72-L80), [L217-L225](file:///d:/Project/OpenGuardKids/agent/tray_ui/child_view.py#L217-L225)).

---

### 12. `[Web Phụ huynh, Giao diện trẻ & Bộ cài]` Các lỗi thao tác trực tiếp trên giao diện
| Khu vực | Hiện tượng lỗi trải nghiệm | Vị trí mã nguồn |
|---|---|---|
| **Web — Giờ tập trung** | Bắt đầu *Giờ tập trung* rồi chuyển sang tab khác quay lại là **mất đồng hồ đếm ngược và mất nút "Kết thúc sớm"** (trong khi máy trẻ không có quyền tự tắt); thiếu mốc 5 phút. | [AdvancedFeatures.jsx](file:///d:/Project/OpenGuardKids/frontend/src/components/advanced/AdvancedFeatures.jsx#L16-L70) |
| **Web — Ô nhập số phút** | Không bấm `Backspace` xóa hết số cũ để gõ số mới được (xóa `60` còn `6`, gõ `3` thành `63`), không cho đặt `0` phút. | [PoliciesPage.jsx](file:///d:/Project/OpenGuardKids/frontend/src/pages/PoliciesPage.jsx#L397-L411), [WeeklyScheduleGrid.jsx](file:///d:/Project/OpenGuardKids/frontend/src/components/schedule/WeeklyScheduleGrid.jsx#L97-L120) |
| **Web — Quên mật khẩu** | Mở link email `/?reset=...` trên trình duyệt đang đăng nhập sẵn bị bỏ qua, vào thẳng Dashboard thay vì form đổi mật khẩu. | [ParentPortal.jsx](file:///d:/Project/OpenGuardKids/frontend/src/layout/ParentPortal.jsx#L30-L36), [AuthPage.jsx](file:///d:/Project/OpenGuardKids/frontend/src/pages/AuthPage.jsx#L10-L25) |
| **Web — Đa tab CSRF** | Đăng nhập lại ở tab 2 làm tab 1 bị lặp lỗi đỏ `403 Mã bảo vệ CSRF` mỗi 10 giây vì gửi `X-CSRF-Token` cũ ngay cả trên `GET /auth/me`. | [api.js](file:///d:/Project/OpenGuardKids/frontend/src/services/api.js#L19-L24), [security.py](file:///d:/Project/OpenGuardKids/backend/app/core/security.py#L352) |
| **Web — Tiêu đề & Thông báo** | Yêu cầu xin giờ hiện thiếu đơn vị (**"Xin thêm 15"** thay vì *"Xin thêm 15 phút"*); bấm chuông cảnh báo VPN/chỉnh giờ dẫn sang `/logs` trống không có thông tin cảnh báo; đếm ngược mã ghép 10 phút bị đứng khi chuyển tab. | [ogkAdapter.js](file:///d:/Project/OpenGuardKids/frontend/src/services/ogkAdapter.js#L82), [NotificationBell.jsx](file:///d:/Project/OpenGuardKids/frontend/src/components/notifications/NotificationBell.jsx#L10-L20), [usePortal.js](file:///d:/Project/OpenGuardKids/frontend/src/hooks/usePortal.js#L98-L118) |
| **Trẻ — Tìm kiếm & Gửi yêu cầu** | Gõ tìm kiếm trong *"Website bị chặn"* rồi bấm *"Xin mở trang"* lại mở nhầm trang đầu danh sách chưa lọc; gửi yêu cầu thất bại không báo lỗi mà tự đóng popup xóa mất nội dung trẻ vừa gõ; chân trang luôn ghi `Giới nghiêm —` và *"Chưa bật nhóm nội dung nào"*. | [main_desktop_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/main_desktop_view.py#L578-L615), [L827-L843](file:///d:/Project/OpenGuardKids/agent/tray_ui/Desktop_ui/main_desktop_view.py#L827-L843), [child_view.py](file:///d:/Project/OpenGuardKids/agent/tray_ui/child_view.py#L114-L119) |
| **Trẻ — Trang Block Page** | Bấm gửi yêu cầu mở chặn trên trình duyệt bị lỗi 403/400 vẫn hiện `alert` báo *"Đã gửi thành công tới Bố Mẹ!"*. | [block_server.py](file:///d:/Project/OpenGuardKids/agent/dns_proxy/block_server.py#L124-L137) |
| **Bộ cài `OGK-Setup.exe`** | Ghi *"Vân tay chứng chỉ (SHA-256) có thể để trống"* làm phụ huynh bỏ trống với server chứng chỉ tự ký, cài xong đến bước ghép đôi mới văng chuỗi lỗi SSL Python khó hiểu. | [setup.iss](file:///d:/Project/OpenGuardKids/tools/installer/setup.iss#L27-L29), [pairing.py](file:///d:/Project/OpenGuardKids/agent/sync_client/pairing.py#L46-L48) |
