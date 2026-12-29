# 🛡️ OpenGuard Kids: Agent + Báo cáo (TV1)

**Hạn: 20:00 Thứ Ba 10/11/2026. Đóng băng mã 12:00 Thứ Ba.** Cách chạy: [start_project.md](../start_project.md). Cấu trúc thư mục: [README.md](../README.md). Đề gốc: `docs/MoTa_Doan_QLyViecSuDungPCCuaTre.docx`.

## Việc của TV1

TV1 **viết báo cáo** (bản đầy đủ). TV2 viết phụ một số phần (nhóm thống nhất sau), TV3 chỉ cung cấp kết quả kiểm thử và ảnh.

1. **Đẩy bản tái cấu trúc lên `main` ngay (CN 08/11 tối)** và báo nhóm `git pull` trước khi sửa tiếp (nhiều tệp đã đổi chỗ).
2. **Kiểm cài dịch vụ Windows sau tái cấu trúc** trên máy ảo: `python service.py service install` rồi `start` (lớp dịch vụ nay là `service.OGKWindowsService`). Việc clone mới và chạy thử từ đầu do TV3 làm, lỗi TV3 báo thì TV1 sửa.
3. **Viết báo cáo** (`baocao/Báo cáo OpenGuardKids v1.tex`, sườn `baocao/Sườn báo cáo.md`), hoàn thành bản nháp trước T3 10/11 12:00:
   - Chương Agent: kiến trúc (service SYSTEM chạy agent trong phiên của trẻ + IPC), đếm giờ và giới nghiêm, DNS proxy (SafeSearch, chặn tên miền con, DoH), kiểm soát ứng dụng SHA-256, đồng bộ (ghép đôi, heartbeat 60 giây, WebSocket, ngoại tuyến + `idempotency_key`), bộ đệm cục bộ + DPAPI/AES-GCM + ACL, chống chạy ẩn F5, chế độ hết hạn SAFE_EDUCATIONAL, nhắc nhở / giờ tập trung / nhiệm vụ / chặn DoH / phát hiện VPN-proxy-đổi DNS (NC-9, `features/bypass_detector.py`, tắt bằng `--no-detect-bypass`; giới hạn: chỉ phát hiện theo dấu hiệu đã biết, VPN trong tiện ích trình duyệt không thấy).
   - Khung chung: tóm tắt, kiến trúc, bảng NT1…NT6 và F1…F5 ↔ đã làm / chưa làm, cấu trúc repo, hạn chế (trẻ có quyền Administrator vượt được; DoH chỉ giảm thiểu; phiên và hàng đợi lệnh nằm trong RAM; chứng chỉ TLS tự ký), phạm vi sử dụng hợp pháp, hướng phát triển (nhiều phụ huynh, gói cài `.exe`).
   - Nhận từ TV2 phần Server (nền: [baocao/Báo cáo phần máy chủ.md](../baocao/Báo cáo phần máy chủ.md)) và giao diện mới; nhận từ TV3 kết quả kiểm thử + ảnh; ghép, đánh số hình, biên dịch LaTeX ra PDF không lỗi.
4. **Hỗ trợ TV3 chạy máy ảo** (NC-10 `--manage-dns --block-doh`, NC-6 chặn thật, giao diện pywebview thật, watchdog F5) và **sửa lỗi agent** TV3 báo. Chạy test của phần mình trước khi đẩy.
5. **Kịch bản demo 10 phút** và chạy thử trọn vẹn một lần trên máy sẽ trình bày (ghép đôi → quota 3 phút → khóa → chặn web + trang giải thích → xin thêm giờ → duyệt → nhiệm vụ → xóa dữ liệu).
6. **Chuẩn bị vấn đáp:** ghép đôi, heartbeat, idempotency key, HMAC + chống hạ cấp phiên bản, ACL, vì sao DNS proxy chặn được tên miền con, SAFE_EDUCATIONAL (lý do: không khóa trẻ khỏi việc học khi server hỏng, nhưng ngắt mạng cũng không giúp dùng máy tự do), vì sao nhắc nhở của trẻ chỉ lưu trên máy. Ghi chú: [docs/TakeNote_KyThuat_Agent.md](../docs/TakeNote_KyThuat_Agent.md) (sửa các đường dẫn tệp cũ trong đó).
7. **Gói nộp (T3 10/11 sau 12:00):** chạy lại toàn bộ test, `git tag v1.0`, zip sạch (không `node_modules/`, `.venv/`, `dist/`, `.env`, `*.db`), PDF báo cáo, đối chiếu checklist nộp trong đề. Xóa tay các tệp thừa còn lại: `BaoCao_OpenGuardKids_Backup.tex`, `mota_content.txt`, `takenote_content.txt`. Nếu đề yêu cầu slide hoặc video thì thêm vào.

## Hợp đồng IPC cho giao diện máy con (TV2 vẽ lại, đừng đổi tên khóa)

- `get_state()` / `get_latest_state()`: `reminders` (`id, source, title, due_ts, remaining_seconds, status, local_only, can_delete`), `tasks` (`id, title, reward_minutes, status, parent_note, claim_pending`), `focus` (`active, ends_ts, remaining_seconds, started_by, reason`), `offlineLimitMinutes`, `nextReminder`, cờ thu hồi thiết bị, chế độ thử.
- Hàm JS `window.pywebview.api.*`: `get_state`, `get_latest_state`, `pair_device`, `send_child_request`, `dismiss_notice`, `add_reminder`, `finish_reminder`, `claim_task`, `start_focus`, `stop_focus`, `minimize_to_mini_tray`; mỗi hàm hành động trả `{ok, message?, state}`.
- Mọi dữ liệu đưa vào HTML phải qua `esc()` (tiêu đề nhắc nhở / nhiệm vụ là văn bản tự do). Chi tiết: [tray_ui/Desktop_ui/Readme.md](./tray_ui/Desktop_ui/Readme.md).

## Chạy và kiểm thử nhanh

- Giao diện máy con: `python -m tray_ui.Desktop_ui.desktop_ui` (agent đang chạy; mở trong 3 phút đầu vì watchdog F5, hoặc `--no-tray-watchdog` khi chỉ thử agent).
- Test (từ thư mục `agent`, đặt `$env:PYTHONUTF8 = 1`): `python tests/test_agent_fixes.py`, `test_advanced_features.py`, `test_tester_fixes.py`, `test_child_view.py`, `test_dns.py`, `test_monitor.py`, `e2e_with_backend.py` (`test_agent_full.py` cần Administrator).
- Agent mặc định ở chế độ an toàn; chỉ bật `--enforce`, `--manage-dns`, `--strict-acl`, `--block-doh` trên máy ảo.
