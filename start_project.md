# Chạy dự án OpenGuard Kids (Windows, PowerShell)

Thư mục gốc: `E:\giáo trình\Mạng máy tính\OpenGuardKids`

Mở **4 cửa sổ PowerShell riêng** và chạy theo thứ tự A → B → C → D. Dùng chung môi trường Python `agent\.venv` (đã có đủ thư viện cho backend, agent và cửa sổ trẻ), **không cần conda**. Dấu `(base)` ở đầu dòng lệnh không ảnh hưởng.

## 0. Cài đặt lần đầu (chỉ làm khi máy mới hoặc thiếu thư viện)

```powershell
# Python: tạo môi trường và cài thư viện
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent"
python -m venv .venv
& ".\.venv\Scripts\Activate.ps1"
python -m pip install -r requirements.txt
python -m pip install -r ..\backend\requirements.txt

# Backend: tạo .env (tự sinh khóa bí mật khi OGK_ENV=lab)
cd ..\backend
copy .env.example .env      # bỏ qua nếu đã có file .env

# Frontend
cd ..\frontend
npm install --legacy-peer-deps
```

## A. Backend (cổng 8000)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\backend"
& "..\agent\.venv\Scripts\Activate.ps1"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Kiểm tra: mở http://127.0.0.1:8000/docs. Nếu báo thiếu khóa bí mật, chạy trước `$env:OGK_ENV = "lab"`.

## B. Agent (DNS cổng 10053, IPC cổng 18153)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python service.py --run --server http://127.0.0.1:8000 --verbose
```

Dòng cần thấy: `✔ OGK-Agent đang chạy. IPC: 127.0.0.1:18153 · DNS: 127.0.0.1:10053`.
**Watchdog F5 (chống chạy ẩn) đã BẬT:** phải mở cửa sổ của trẻ (bước D) trong vòng **3 phút**, nếu không agent tự dừng. Khi chỉ muốn thử agent/backend mà không mở bước D, thêm `--no-tray-watchdog` vào lệnh trên.
Mặc định agent **không** khóa máy, không tắt ứng dụng và không đổi DNS (**chế độ thử**). Dữ liệu của agent nằm ở `agent\data`.
Ở chế độ thử, giờ giới nghiêm, hết hạn mức và chặn ứng dụng chỉ **nhắc và giải thích**; cửa sổ của trẻ và trang web phụ huynh đều hiện dòng "chế độ thử" để không ai nhầm là tính năng hỏng. **Muốn máy bị khóa/ứng dụng bị tắt thật (kiểm thử giới nghiêm, hạn mức, chặn .exe) hãy thêm `--enforce`** (nên làm trên máy ảo hoặc khi chắc chắn có cách mở khóa).

**Giải thích khi chặn (NT4), bật sẵn khi chạy lệnh trên:**
- *Chặn ứng dụng:* hiện hộp thoại luôn nằm trên cùng nêu lý do và người đặt luật (tắt bằng `--no-block-popup`).
- *Chặn web:* trình duyệt bị đưa về `127.0.0.1`, agent mở sẵn trang giải thích ở cổng **80 (HTTP)** và **443 (HTTPS)** (tắt bằng `--no-block-page`, chỉ HTTP bằng `--no-block-https`). Trang web HTTPS bị chặn sẽ hiện cảnh báo "không an toàn" vì chứng chỉ tự ký, chọn **Nâng cao → Tiếp tục** để xem trang giải thích (riêng trang bật HSTS như google.com thì trình duyệt không cho bỏ qua). Cổng 80/443 đang bận thì agent báo trong log và vẫn chạy.
- Để trình duyệt **thực sự bị chặn** thì DNS của máy phải trỏ vào agent: chạy `--dns-port 53 --manage-dns` (cần Administrator, xem phần "Chế độ nâng cao"). Cổng DNS mặc định 10053 chỉ dùng cho `tools\acceptance\dnsq.py`, không áp dụng cho trình duyệt.

## C. Web phụ huynh (cổng 5173)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\frontend"
npm run dev
```

Mở http://localhost:5173. Đăng ký tài khoản (ghi lại email và mật khẩu), tạo hồ sơ trẻ, tạo mã ghép 8 ký tự (hết hạn sau 10 phút).

## D. Cửa sổ của trẻ (nhập mã ghép ở đây)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python -m tray_ui.Desktop_ui.desktop_ui
```

---

## Kiểm tra nhanh sau khi chạy

```powershell
# Hàm xem trạng thái agent (dán vào cửa sổ PowerShell đang dùng)
function ipc($p) { $i = Get-Content "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent\data\public\ipc.json" | ConvertFrom-Json
  Invoke-RestMethod "http://127.0.0.1:$($i.port)$p" -Headers @{"X-Local-IPC-Token"=$i.token} }

ipc "/ipc/status"     # is_paired = True, websocket_connected = True, policy_version > 0
ipc "/ipc/my-day"     # đã dùng gì hôm nay
ipc "/ipc/blocked"    # các trang đã bị chặn, kèm lý do
ipc "/ipc/audit"      # nhật ký đổi luật
```

## Test DNS (không dùng nslookup, vì nslookup trên Windows không ổn định với cổng khác 53)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids"
& ".\agent\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python tools\acceptance\dnsq.py casino-sim-01.example.com www.google.com mail.google.com wikipedia.org
# Kỳ vọng: tên miền bị chặn -> 127.0.0.1 | www.google.com -> 216.239.38.120 | còn lại -> IP thật
# Cổng khác 10053: python tools\acceptance\dnsq.py 10054 <tên miền>...

# Đo nghiệm thu DNS (50 tên miền chặn + 20 tên miền giáo dục + DoH + SafeSearch + HMAC), kết quả ghi vào tools\acceptance\results\
python tools\acceptance\dns_acceptance.py --mode engine              # không cần agent
python tools\acceptance\dns_acceptance.py --mode proxy --port 10053  # hỏi DNS proxy của agent đang chạy
```

Tên miền chặn chỉ có hiệu lực sau khi bạn thêm nó vào danh sách chặn trên web phụ huynh và chính sách đã đồng bộ.

## Mở web phụ huynh bằng điện thoại (cùng mạng LAN)

Làm các bước chạy HTTPS ở mục dưới, riêng bước web chạy như sau:

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\frontend"
$env:OGK_WEB_HOST = "0.0.0.0"
npm run dev:https
```

Trên điện thoại mở `https://<IP của máy tính>:5173` (xem IP bằng `ipconfig`), chấp nhận cảnh báo chứng chỉ tự ký. Nếu Windows hỏi tường lửa, chỉ cho phép mạng **Riêng tư (Private)**. Backend giữ nguyên `127.0.0.1` vì web chuyển tiếp hộ. Dùng xong thì tắt web và chạy `Remove-Item Env:OGK_WEB_HOST`. Chỉ dùng trên mạng gia đình hoặc phòng lab, không dùng Wi-Fi công cộng.

## Chạy bằng HTTPS (F5: TLS 1.2+, chứng chỉ tự ký, agent ghim chứng chỉ)

Cách A/B/C/D ở trên chạy HTTP (nhanh, dùng để phát triển). Muốn chạy **HTTPS đầy đủ** (để demo/chấm bảo mật), làm theo thứ tự:

```powershell
# 1. Sinh chứng chỉ tự ký một lần (cho localhost, 127.0.0.1; thêm IP LAN nếu máy con ở máy khác: --host 192.168.1.10)
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\backend"
& "..\agent\.venv\Scripts\Activate.ps1"
python scripts/gen_cert.py                    # in ra OGK_PINNED_CERT_SHA256=<vân tay>; chép lại dòng này

# 2. Backend HTTPS (https://127.0.0.1:8443). Thêm $env:OGK_REQUIRE_HTTPS="1" để ép HTTPS (HTTP bị chuyển hướng 308)
python main.py

# 3. Web HTTPS (https://localhost:5173), chuyển tiếp API sang https://127.0.0.1:8443
cd ..\frontend
npm run dev:https

# 4. Agent ghim chứng chỉ (dán vân tay ở bước 1)
cd ..\agent
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
$env:OGK_PINNED_CERT_SHA256 = "<vân tay SHA-256 ở bước 1>"
python service.py --run --server https://127.0.0.1:8443 --verbose
```

Lần đầu mở `https://localhost:5173` trình duyệt báo "không an toàn" vì chứng chỉ **tự ký**: chọn Nâng cao → Tiếp tục. Muốn hết cảnh báo, dùng `mkcert` (cài chứng chỉ gốc vào máy rồi trỏ `OGK_CERT_DIR` tới thư mục chứa `cert.pem`/`key.pem` do nó tạo). Quay lại HTTP thì dùng lại `npm run dev` + `uvicorn ... --port 8000`.

Kiểm tra nhanh (đều đã có test tự động trong `tests/test_backend.py`):

```powershell
curl.exe -sk -D - -o NUL https://127.0.0.1:8443/api/v1/health      # thấy strict-transport-security, content-security-policy, x-content-type-options...
curl.exe -s -m 4 http://127.0.0.1:8443/api/v1/health                # HTTP thường tới cổng HTTPS: bị từ chối
```

## Quên mật khẩu (gửi thư thật khi demo trên máy)

Chạy tất cả trên laptop, nhưng thư vẫn gửi **thật** qua Gmail (laptop cần có internet).

**Chuẩn bị một lần (làm trước ngày demo):**
1. Tài khoản Google: bật **Xác minh 2 bước**, rồi vào https://myaccount.google.com/apppasswords tạo "Mật khẩu ứng dụng" (16 ký tự).
2. Nhập vào dự án bằng lệnh (mật khẩu gõ không hiện, tự ghi vào `backend\.env`, không lên Git, rồi tự gửi một thư thử):

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\backend"
& "..\agent\.venv\Scripts\Activate.ps1"
python -m app.services.mailer setup
```
Nhận được thư thử trong hộp thư (xem cả mục Thư rác) là xong. Kiểm tra lại bất cứ lúc nào: `python -m app.services.mailer check`, gửi thử: `python -m app.services.mailer send <email>`.

**Khi demo:** chạy backend như bình thường (HTTP hoặc HTTPS), vào web, bấm "Quên mật khẩu?", nhập email đã đăng ký. Thư có nút "Đặt lại mật khẩu"; **mở thư ngay trên laptop đang chạy dự án** (liên kết trỏ `localhost`, điện thoại hay máy khác không mở được).
- Liên kết **tự khớp** kiểu đang chạy: chạy `npm run dev` → `http://localhost:5173/?reset=...`; chạy `npm run dev:https` → `https://localhost:5173/?reset=...`. Không cần cấu hình thêm.
- Bấm gửi lại trong vòng 60 giây sẽ **không có thư mới** (chống làm phiền). Khi demo muốn gửi liên tục, đặt `$env:OGK_RESET_COOLDOWN_SECONDS = "5"` **trước khi chạy backend**.
- Mất mạng hoặc Gmail từ chối: web vẫn báo "đã gửi" (cố ý, không lộ tài khoản), nhưng thư được **lưu dự phòng** vào `backend\outbox\*.txt`; mở tệp mới nhất để lấy liên kết, demo không bị đứng. Lý do lỗi xem ở cửa sổ chạy backend hoặc bằng `python -m app.services.mailer send <email>`.
- Chưa cấu hình `python -m app.services.mailer setup` thì không có thư thật nào được gửi, thư chỉ nằm trong `backend\outbox`.

## Lệnh khẩn qua API (khóa, mở khóa, cộng giờ)

```powershell
$B = "http://127.0.0.1:8000/api/v1"
$login = Invoke-RestMethod "$B/auth/login" -Method Post -ContentType "application/json" -Body (@{email="<email>"; password="<mật khẩu>"} | ConvertTo-Json)
$H = @{Authorization="Bearer $($login.access_token)"; "X-CSRF-Token"=$login.csrf_token}
$childId = 1     # đổi nếu hồ sơ trẻ của bạn có id khác
function cmd($type, $payload) { Invoke-RestMethod "$B/commands/$childId/urgent" -Method Post -Headers $H -ContentType "application/json" -Body (@{type=$type; payload=$payload} | ConvertTo-Json) }

cmd "LOCK_NOW" @{reason="Đến giờ ăn cơm"}
cmd "UNLOCK" @{}
cmd "ADD_TIME" @{minutes=15}
```

## Chạy bộ kiểm thử tự động

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent"
& ".\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python tests/test_agent_fixes.py        # 39 test
python tests/test_advanced_features.py  # 18 test
python tests/test_tester_fixes.py       # 10 test: lỗi tester báo (chặn/ bỏ chặn, giải thích, giới nghiêm): nhắc nhở, tập trung, nhiệm vụ, DoH (NC-1,4,5,6,7,10)
python tests/test_child_view.py         # 13 test
python tests/test_requirement_gaps.py   # 22 test: giao diện trẻ, báo cáo, lời nhắn khẩn, phân loại, nhóm ứng dụng, đồng hồ, chống chạy ẩn, xóa dữ liệu
python tests/test_agent_full.py
python tests/e2e_with_backend.py        # agent thật + backend thật, DB tạm

cd ..\backend
python -m pytest tests/test_backend.py   # 50 test
```

## Chế độ nâng cao (chỉ trên máy ảo, cần Administrator)

```powershell
# Khóa máy thật khi hết giờ / ngoài lịch / LOCK_NOW
python service.py --run --enforce --server http://127.0.0.1:8000

# Đổi DNS card mạng về agent (trình duyệt bị chặn thật; trang giải thích chạy sẵn ở cổng 80/443). KHÔNG đổi cổng trang giải thích
# bằng --block-port: DNS luôn đưa trình duyệt về cổng 80/443 nên cổng khác sẽ không bao giờ hiện ra
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns

# NC-9 phát hiện VPN / proxy / đổi DNS: BẬT MẶC ĐỊNH (chỉ đọc trạng thái hệ thống và báo phụ huynh); tắt bằng --no-detect-bypass
# Chặn DoH/DoT ở tầng mạng bằng Windows Firewall (NC-10, chỉ máy ảo; luật OGK-DoH-* được gỡ khi dừng agent)
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns --block-doh

# Cài thành dịch vụ Windows / gỡ (xem điều kiện bên dưới)
.\scripts\install_service.ps1 -ServerUrl https://<ip-server>:8443 -PinnedCertSha256 <vân tay>
.\scripts\uninstall_service.ps1
```

**Điều kiện cài dịch vụ (máy ảo của trẻ):**
- Chép dự án vào thư mục người dùng thường **không ghi được**, ví dụ `C:\Program Files\OpenGuardKids`. Dịch vụ chạy mã ở đó bằng SYSTEM, nên script sẽ từ chối cài nếu thư mục ghi được (chỉ máy phát triển mới dùng `-AllowWritableInstallDir`).
- Cài Python **cho mọi người dùng** (Install for all users). Giao diện của trẻ chạy bằng tài khoản của trẻ nên tài khoản này phải đọc được Python và thư mục dự án.
- Tài khoản của trẻ là tài khoản **thường**. Nếu thuộc nhóm Administrators, agent gửi cảnh báo `CHILD_IS_ADMIN` cho phụ huynh.
- Máy chủ ở máy khác bắt buộc `https://`.
- Dịch vụ tự mở giao diện + biểu tượng khay trong phiên đang đăng nhập (bằng token của trẻ) và mở lại nếu bị tắt; không cần chạy bước D.

## Vai trò admin (quản trị hệ thống)

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids\backend"
python scripts/set_role.py <email đã đăng ký> admin     # trả lại: ... parent
```

`admin` chỉ dùng được `GET /api/v1/admin/overview` (số liệu tổng hợp, tài khoản đang bị khóa tạm) và `POST /api/v1/admin/users/{id}/unlock`. `admin` **không** đọc được dữ liệu của trẻ nhà khác.

## Bảng phân loại nộp kèm báo cáo

```powershell
cd "E:\giáo trình\Mạng máy tính\OpenGuardKids"
python tools\export_classification.py    # ghi baocao\Bảng phân loại OpenGuardKids.csv
```
(chạy bằng Python của `agent\.venv`)

## Làm lại từ đầu (xóa dữ liệu)

Tắt tất cả cửa sổ bằng Ctrl+C rồi:

```powershell
# Xóa DB backend (mất tài khoản, trẻ, thiết bị, chính sách)
Remove-Item "E:\giáo trình\Mạng máy tính\OpenGuardKids\backend\ogk_server.db","E:\giáo trình\Mạng máy tính\OpenGuardKids\backend\ogk_server.db-shm","E:\giáo trình\Mạng máy tính\OpenGuardKids\backend\ogk_server.db-wal" -Force -ErrorAction SilentlyContinue

# Xóa dữ liệu ghép đôi của agent
Remove-Item -Recurse -Force "E:\giáo trình\Mạng máy tính\OpenGuardKids\agent\data"
```

Sau đó chạy lại từ bước A, đăng ký tài khoản mới và ghép đôi lại.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `vite is not recognized` | Chưa cài thư viện: `npm install --legacy-peer-deps` rồi `npm run dev` |
| Backend lỗi `No module named ...` | Chưa kích hoạt `.venv` hoặc thiếu thư viện: chạy mục 0 |
| Backend báo thiếu khóa bí mật | `$env:OGK_ENV = "lab"` trước lệnh uvicorn |
| Console in lỗi tiếng Việt (`UnicodeEncodeError`) | `$env:PYTHONUTF8 = 1` |
| Agent tự dừng sau ~3 phút (log `Không nhận được báo cáo hiển thị từ tray`) | Chưa mở bước D (giao diện trẻ + biểu tượng khay) hoặc thiếu `pystray`/`Pillow`. Mở bước D, hoặc chỉ khi phát triển thì thêm `--no-tray-watchdog` |
| Agent báo `Không thể bind cổng UDP` | Cổng 10053 bị chiếm: thêm `--dns-port 10054` và dùng cổng đó khi chạy `tools\acceptance\dnsq.py` |
| Đã xóa DB mà agent vẫn "đã ghép đôi" | Xóa thư mục `agent\data` rồi chạy lại agent |
