# 🎨 OpenGuard Kids: Frontend / Tester (TV3)

**Hạn: 20:00 Thứ Ba 10/11/2026. Đóng băng mã 12:00 Thứ Ba.** Đề gốc: `docs/MoTa_Doan_QLyViecSuDungPCCuaTre.docx`.
Việc của TV3 gồm 3 phần, tất cả có trong file này: **(1) clone mới và chạy thử, (2) kiểm lại 7 lỗi tester đã báo, (3) kiểm các tính năng nâng cao mới bổ sung.** Kết quả gửi TV1 (người viết báo cáo).

## Việc phải làm

1. **CN 08/11 tối: clone mới vào thư mục trống và chạy theo mục "Cách chạy" bên dưới từ đầu** (không dùng môi trường cũ). Thiếu thư viện, lệnh sai, tệp thiếu thì báo TV1 (kèm lỗi in ra). Làm tiếp trên máy ảo Windows 10/11 có snapshot và tài khoản trẻ thường (tài khoản không thuộc Administrators) cho các mục cần quyền Administrator.
2. **T2 09/11 sáng: mục 2D** (7 lỗi đã báo, đã sửa 08/11).
3. **T2 09/11 chiều: mục 2C** (NC-1 … NC-10, NC-11a). TV2 đẩy giao diện mới lên `main` lúc 20:00 T2 09/11; mục nào dựa trên giao diện (duyệt/từ chối yêu cầu, +15 phút, các thẻ nâng cao) thì **thử lại một lần** trên bản mới.
4. **T3 10/11 sáng:** thử lại các lỗi người viết đã sửa theo báo cáo của bạn; 12:00 đóng băng mã.
5. **Gửi TV1 trước 18:00 T3 10/11:** bảng kết quả từng dòng (**đạt / không đạt / chưa kiểm**, không để trống), ảnh hoặc log mỗi mục, danh sách lỗi đã tìm (bước tái hiện, kết quả thực tế, kết quả mong đợi).

**Báo lỗi cho ai:** agent và giao diện máy con (logic) → TV1; backend và web phụ huynh → TV2. Không tự sửa mã của người khác. Ảnh không được lộ email, mật khẩu, token thật hay tên miền người lớn.

## Cách chạy (clone mới, làm lần lượt trong 4 cửa sổ PowerShell)

Gọi `<gốc>` là thư mục vừa clone.

```powershell
# 0. Cài đặt một lần
cd <gốc>\agent
python -m venv .venv
& ".\.venv\Scripts\Activate.ps1"
python -m pip install -r requirements.txt
python -m pip install -r ..\backend\requirements.txt
cd ..\backend ; copy .env.example .env
cd ..\frontend ; npm install --legacy-peer-deps

# A. Backend (cổng 8000). Báo thiếu khóa bí mật thì chạy trước:  $env:OGK_ENV = "lab"
cd <gốc>\backend
& "..\agent\.venv\Scripts\Activate.ps1"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
#   mở http://127.0.0.1:8000/docs để kiểm tra

# B. Agent (watchdog bật: phải mở bước D trong 3 phút, hoặc thêm --no-tray-watchdog)
cd <gốc>\agent
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python service.py --run --server http://127.0.0.1:8000 --verbose
#   Mặc định là "chế độ thử" (không khóa máy, không đổi DNS). Khóa thật / tắt ứng dụng thật: thêm --enforce (chỉ trên máy ảo)

# C. Web phụ huynh (cổng 5173)
cd <gốc>\frontend
npm run dev
#   mở http://localhost:5173, đăng ký tài khoản, tạo hồ sơ trẻ, tạo mã ghép 8 ký tự (hết hạn sau 10 phút)

# D. Cửa sổ của trẻ (nhập mã ghép ở đây)
cd <gốc>\agent
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python -m tray_ui.Desktop_ui.desktop_ui
```

**Chế độ nâng cao (chỉ máy ảo, mở PowerShell bằng Administrator, thay cho bước B):**

```powershell
python service.py --run --enforce --server http://127.0.0.1:8000                                   # khóa máy thật
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns                  # DNS thật + trang giải thích chặn web (cổng 80/443)
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns --block-doh      # thêm chặn DoH (NC-10), luật OGK-DoH-* gỡ khi dừng
python service.py --run --server http://127.0.0.1:8000 --offline-days 0.001                        # thử hết hạn chính sách (NC-1)
```

Trang giải thích chặn qua HTTPS báo "không an toàn" (chứng chỉ tự ký): chọn Nâng cao → Tiếp tục. Lỗi thường gặp: `vite is not recognized` → chạy `npm install --legacy-peer-deps`; `UnicodeEncodeError` → `$env:PYTHONUTF8 = 1`; agent tự dừng sau ~3 phút → chưa mở bước D; cổng DNS 10053 bận → thêm `--dns-port 10054`; xóa DB backend và thư mục `agent\data` để làm lại từ đầu.

**Xem trạng thái agent (tiện khi đo `policy_version`, `is_paired`):**

```powershell
function ipc($p) { $i = Get-Content "<gốc>\agent\data\public\ipc.json" | ConvertFrom-Json
  Invoke-RestMethod "http://127.0.0.1:$($i.port)$p" -Headers @{"X-Local-IPC-Token"=$i.token} }
ipc "/ipc/status"
```

**Bộ test tự động (chạy trước khi kiểm tay, để chắc môi trường đúng):**

```powershell
cd <gốc>\agent ; & ".\.venv\Scripts\Activate.ps1" ; $env:PYTHONUTF8 = 1
python tests/test_agent_fixes.py ; python tests/test_advanced_features.py ; python tests/test_tester_fixes.py ; python tests/test_child_view.py ; python tests/e2e_with_backend.py
cd ..\backend ; python tests/test_backend.py
cd ..\frontend ; npx eslint . ; npx vite build
```

---

## 2D. Kiểm lại 7 lỗi tester đã báo (đã sửa 08/11)

Lấy bản `main` mới nhất, chạy `npm install --legacy-peer-deps` (có thư viện `qrcode` mới), chạy lại backend và agent. **Mỗi lỗi ghi rõ gốc rễ đã tìm ra** để biết cần thử đúng chỗ nào. Muốn thấy giới nghiêm/hạn mức **khóa thật** và ứng dụng **bị tắt thật** thì chạy agent với `--enforce` (chế độ thử chỉ nhắc và giải thích; web và cửa sổ của trẻ sẽ hiện dòng "chế độ thử").

| # | Lỗi đã báo | Gốc rễ | Cách kiểm lại | Kỳ vọng |
|:-:|---|---|---|---|
| 1 | Chưa set được thời gian cho con dùng (mặc định 60 phút) | Hai thanh trượt giới hạn đều có mức thấp nhất **15 phút**, không đặt được "quota 3 phút" như bài kiểm thử yêu cầu | Trang **Chính sách**: nhập số vào ô "Hoặc nhập số phút chính xác" (cả ô hôm nay và hai ô ngày thường / cuối tuần ở lưới lịch tuần); thử 3, 1440, 0, 2000, chữ | Nhận 1 đến 1440 phút, giá trị lưu lại sau khi tải lại trang; 0, 2000, chữ bị bỏ qua; agent nhận trong ≤ 60 giây và khóa đúng hạn khi `--enforce` |
| 2 | Không từ chối được yêu cầu: "Input should be greater than or equal to 1" | Web gửi `extra_minutes: 0` khi từ chối, backend bắt buộc ≥ 1 (cũng làm hỏng **duyệt yêu cầu mở web**) | Trẻ gửi yêu cầu xin giờ rồi phụ huynh **Từ chối** (có/không lý do); trẻ báo chặn nhầm rồi phụ huynh **Duyệt**; duyệt yêu cầu xin giờ | Từ chối thành công; duyệt mở web thành công và tên miền vào danh sách cho phép; duyệt xin giờ vẫn cộng đúng số phút; trẻ thấy "Từ chối/Đã duyệt" kèm lời nhắn |
| 3 | Giờ được dùng trên web không tăng dù đã cho thêm giờ (máy con vẫn ghi nhận) | Web tính giờ được dùng **chỉ từ chính sách**, không cộng số phút phụ huynh cho thêm | Bấm "+15 phút", rồi duyệt một yêu cầu xin 10 phút; xem Tổng quan và Chính sách | Tổng quan hiện `/ 85 phút` (60 + 25) kèm dòng "gồm +25 phút Bố/Mẹ cho thêm"; thanh trượt/ô số vẫn hiện 60 (số cho thêm **không** bị ghi vào chính sách); sang ngày mới số cho thêm về 0 |
| 4 | Giờ giới nghiêm không hoạt động | Logic giới nghiêm của agent đúng (đã chứng minh); nhưng agent chạy **chế độ thử** (không `--enforce`) chỉ thông báo chứ không khóa, không ai báo cho phụ huynh/trẻ biết; web cũng thiếu công tắc bật/tắt giới nghiêm | Chạy agent `--enforce`; ở trang Chính sách đặt giờ giới nghiêm bắt đầu 2 phút nữa; thử tắt công tắc "Bật giờ giới nghiêm"; chạy agent không `--enforce` | `--enforce`: nhận nhắc 1 phút rồi máy **khóa**, tắt công tắc thì không khóa, Tổng quan ghi "Đang tắt"; không `--enforce`: Tổng quan và cửa sổ của trẻ hiện dòng "chế độ thử" |
| 5 | Chặn ứng dụng không có thông báo giải thích | Hộp thoại giải thích bị tắt và chạy ngay trong vòng đếm giờ; thông báo lặp mỗi 2 giây ở chế độ thử; toast dễ bị Windows ẩn | Thêm quy tắc chặn một .exe rồi mở nó (agent chạy lệnh mặc định) | Hiện hộp thoại luôn nằm trên cùng nêu lý do + người đặt luật (một hộp tại một thời điểm), không lặp mỗi vài giây; cửa sổ của trẻ liệt kê trong mục bị chặn |
| 6 | Chặn .exe rồi xóa quy tắc vẫn bị chặn; thêm lại + cho phép vẫn không mở được | Agent khi áp dụng chính sách **chỉ thêm** quy tắc vào bộ phân loại, không bao giờ gỡ (đến khi khởi động lại) | Chặn `game.exe`; mở thấy bị chặn; (a) xóa quy tắc, (b) thêm lại với "Cho phép", (c) chặn lần nữa rồi đổi tên file .exe | (a) và (b): mở được ≤ 60 giây, không cần khởi động lại agent; (c) vẫn nhận diện theo mã băm SHA-256 |
| 7 | Chặn web không có giao diện giải thích | Trang giải thích chỉ chạy khi có cờ `--block-port`, lệnh mặc định không có; DNS đưa trình duyệt về `127.0.0.1` nên không có gì lắng nghe; không có HTTPS; máy chủ đơn luồng dễ đứng | Chạy agent với `--dns-port 53 --manage-dns` (Administrator), thêm một tên miền vào danh sách chặn, mở bằng `http://` rồi `https://` | HTTP: hiện ngay trang giải thích nêu lý do + người đặt luật + nút gửi ý kiến; HTTPS: cảnh báo chứng chỉ, chọn Tiếp tục thì thấy trang giải thích (trừ trang bật HSTS); mở nhiều tab liên tục không bị treo |

---

## 2C. Kiểm các tính năng nâng cao mới bổ sung

Với mỗi mục: làm theo kịch bản, so với kỳ vọng, chụp ảnh. Tính năng nào không kịp kiểm thì ghi "chưa kiểm" và lý do.

| NC | Kịch bản kiểm | Kỳ vọng | Báo lỗi cho |
|:-:|---|---|:-:|
| NC-1 | Trên web đặt mức an toàn 10 phút (ngày thường), lưu; đợi `policy_version` đổi; chạy agent với `--offline-days 0.001`, tắt backend | Giải trí bị giới hạn đúng 10 phút (không phải 30); giao diện trẻ nói "Bố/Mẹ cho phép 10 phút khi mất kết nối"; nối lại thì khôi phục. Thử giá trị ngoài khoảng (-1, 2000): web/server từ chối | TV1 (agent), TV2 (web/server) |
| NC-2 | Bật TOTP, quét mã QR bằng Google/Microsoft Authenticator; đăng xuất, đăng nhập có mã; tắt TOTP | Quét QR được; mã 6 số đúng đăng nhập được; mã sai/cũ bị từ chối; khóa/QR không còn sau khi đóng màn hình thiết lập | TV2 |
| NC-3 | Mở báo cáo tuần, bấm "Tải CSV" và "In / Lưu PDF" | CSV mở bằng Excel đọc đúng tiếng Việt, đúng số liệu so với màn hình, chỉ tên miền cấp hai/tên `.exe`; PDF in gọn, không thanh điều hướng; thử với tài khoản khác → không tải được báo cáo của trẻ khác | TV2 |
| NC-4 | (a) Phụ huynh tạo nhắc nhở "Làm bài Toán, còn 12 phút" cho con. (b) Trẻ tự đặt "Ăn cơm sau 5 phút" trên giao diện trẻ. (c) Đặt nhắc nghỉ 2 phút dùng liên tục, nghỉ 1 phút | Nhắc nhở của Bố/Mẹ xuất hiện trên máy trẻ < 60 giây, đếm ngược đúng, toast tại mốc 10/5/1 phút và lúc đến hạn; nhắc nhở trẻ tự đặt **không** hiện trên web phụ huynh (chỉ trên máy); trẻ không xóa được nhắc nhở của Bố/Mẹ (chỉ "Con đã xong"); nhắc nghỉ hiện một lần rồi không lặp khi chưa nghỉ; nhắc nhở không làm giảm hạn mức và không khóa máy | TV1, TV2 |
| NC-5 | Lần lượt: trẻ xin thêm giờ; trẻ báo xong nhiệm vụ (NC-7); lùi đồng hồ máy ảo; tắt agent / dừng bằng watchdog; ngắt mạng agent > 10 phút | Chuông trên web hiện số chưa đọc và đúng loại thông báo, **mỗi loại không lặp quá 1 lần/giờ**; đánh dấu đã đọc giảm số; phụ huynh khác không thấy thông báo của nhà này; file trong `backend/outbox/` (nếu có SMTP giả) đúng nội dung | TV2 (web/server), TV1 (tín hiệu agent) |
| NC-6 | (a) Phụ huynh bấm "Bắt đầu giờ tập trung 5 phút". (b) Trong phiên mở game, mạng xã hội, rồi ứng dụng học tập và `mail.google.com`. (c) Trẻ tự bắt đầu 5 phút. (d) Khởi động lại agent giữa phiên | Game/mạng xã hội bị chặn kèm lý do "giờ tập trung đến HH:MM, do Bố/Mẹ đặt"; ứng dụng học tập và danh sách miễn trừ (NT6) vẫn dùng được; trẻ **không dừng được** phiên do phụ huynh đặt nhưng dừng được phiên tự đặt; tự kết thúc đúng hạn; khởi động lại vẫn còn phiên; lệnh tới máy < 5 giây | TV1, TV2 |
| NC-7 | Phụ huynh tạo nhiệm vụ "Dọn phòng, +15 phút". Trẻ bấm "Con đã xong". Phụ huynh duyệt (rồi thử nhiệm vụ khác, từ chối kèm lời nhắn). Thử bấm duyệt hai lần | Nhiệm vụ hiện trên máy trẻ; phụ huynh nhận thông báo; duyệt thì hạn mức tăng đúng 15 phút và trẻ thấy "Đã duyệt: +15 phút"; từ chối thì trẻ thấy lời nhắn, không cộng giờ; duyệt hai lần bị từ chối (409), không cộng hai lần; ngắt mạng lúc bấm "Con đã xong" thì khi có mạng vẫn gửi được, không trùng | TV1, TV2 |
| NC-8 | Với dữ liệu 7 ngày (nhập thủ công hoặc kịch bản), mở thẻ "Gợi ý" | Gợi ý nói đúng bằng chứng ("trung bình 40 phút/ngày, hạn mức 60"); "Áp dụng" hiện xác nhận rồi mới đổi chính sách, có dòng trong nhật ký kiểm toán; trẻ chưa có dữ liệu thì không hiện gợi ý ảo | TV2 |
| NC-9 | **Máy ảo.** Agent chạy mặc định (không cần cờ). Lần lượt: (a) Settings → Network → Proxy → bật "Use a proxy server"; (b) cài/bật một VPN hoặc adapter TAP (hoặc chạy `tor.exe`); (c) với `--manage-dns`, đổi DNS card mạng sang 8.8.8.8. Tắt rồi bật lại từng thứ | Trong ~30-60 giây mỗi lần bật: chuông phụ huynh có thông báo "bật proxy / VPN / đổi DNS" (tối đa 1 lần/giờ mỗi loại), có thư; máy con hiện toast "Bố/Mẹ sẽ được báo" (NT1). Không báo oan khi máy sạch hoặc chỉ có card Hyper-V/VMware. Chỉ báo, không tự gỡ VPN | TV1 (agent), TV2 (hiển thị) |
| NC-10 | **Chỉ máy ảo, quyền Administrator, snapshot trước.** Chạy `--manage-dns --block-doh`; trong Chrome/Edge bật "Use secure DNS" với nhà cung cấp mặc định; vào tên miền bị chặn. Dừng agent | Với `--block-doh`: tên miền bị chặn **vẫn bị chặn** dù trình duyệt bật DoH (kết nối DoH bị tường lửa chặn nên trình duyệt quay về DNS hệ thống); không có `--block-doh`: ghi lại việc DoH lách được (đối chứng cho báo cáo). Dừng agent: các luật `OGK-DoH-*` biến mất, mạng bình thường (`Get-NetFirewallRule -DisplayName 'OGK-DoH-*'` rỗng). Tài khoản trẻ không tắt được luật. Ghi nhận khả năng lách bằng DoH tới IP chưa biết | TV1 |
| NC-11a | **Gửi thư thật qua Gmail trên máy** (Gmail đã gửi được; cấu hình bằng `python -m app.services.mailer setup` trong thư mục `backend`; chưa cấu hình thì thư nằm ở `backend/outbox/*.txt`). (a) Ở form đăng nhập bấm "Quên mật khẩu?", nhập email thật và email không tồn tại; (b) mở thư **trên chính laptop đang chạy dự án**, bấm nút "Đặt lại mật khẩu"; đặt mật khẩu mới (thử mật khẩu < 10 ký tự, hai ô không khớp); (c) mở lại liên kết đã dùng; chờ hết hạn (hoặc đổi `expires_at` trong DB); (d) yêu cầu hai lần liên tiếp (lần hai trong 60 giây không có thư mới; đặt `OGK_RESET_COOLDOWN_SECONDS=5` để thử lại nhanh); (e) tài khoản bật TOTP; (f) đang đăng nhập ở tab khác rồi đặt lại; (g) nhập sai mật khẩu 5 lần để bị khóa rồi đặt lại; (h) chạy cả hai chế độ `npm run dev` và `npm run dev:https`; (i) tắt mạng rồi gửi để thử thư dự phòng | Hai trường hợp email cho **cùng một thông báo** (không lộ tài khoản); thư tới hộp thư thật, có nút bấm đúng giao diện (cả bản chữ nếu mở bằng ứng dụng chỉ đọc chữ); liên kết là `http://localhost:5173/?reset=...` ở chế độ HTTP và `https://localhost:5173/?reset=...` ở chế độ HTTPS; thanh địa chỉ **không còn token** sau khi mở liên kết; mật khẩu mới đăng nhập được, mật khẩu cũ và tab đăng nhập cũ bị vô hiệu; liên kết dùng lại/hết hạn/bị thay bởi liên kết mới hiện thông báo thân thiện và lối quay về đăng nhập; tài khoản bật TOTP có thêm ô mã 6 số và **không đặt lại được nếu thiếu/sai mã**; sau khi bị khóa vẫn đăng nhập được ngay khi đặt lại xong; gọi dồn dập bị giới hạn tần suất; mất mạng thì web vẫn báo đã gửi và thư nằm trong `backend/outbox` | TV2 (backend) |

**Sau mỗi lần người viết sửa lỗi:** chạy lại bộ test tự động ở trên và các bước 2D-1 (đặt quota 3 phút), 2D-2 (từ chối / duyệt yêu cầu), 2D-3 (+15 phút) vì chính sách có thêm trường có thể làm hỏng chữ ký HMAC.

## Rà soát trước khi gửi TV1

- [ ] Mọi dòng ở 2D và 2C có kết quả (đạt / không đạt / chưa kiểm) kèm ảnh hoặc log.
- [ ] Console trình duyệt sạch; `npx eslint .` không lỗi.
- [ ] Không có dữ liệu cá nhân thật hay tên miền người lớn trong ảnh.
