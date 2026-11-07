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
python -m pip install fastapi "uvicorn[standard]" sqlalchemy argon2-cffi pyjwt cryptography httpx pytest email-validator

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
Mặc định agent **không** khóa máy và không đổi DNS (chế độ an toàn). Dữ liệu của agent nằm ở `agent\data`.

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
python test_agent_fixes.py        # 39 test
python test_advanced_features.py  # 12 test: nhắc nhở, tập trung, nhiệm vụ, DoH (NC-1,4,5,6,7,10)
python test_child_view.py         # 13 test
python test_agent_full.py
python e2e_with_backend.py        # agent thật + backend thật, DB tạm

cd ..\backend
python test_backend.py
```

## Chế độ nâng cao (chỉ trên máy ảo, cần Administrator)

```powershell
# Khóa máy thật khi hết giờ / ngoài lịch / LOCK_NOW
python service.py --run --enforce --server http://127.0.0.1:8000

# Đổi DNS card mạng về agent, mở trang giải thích chặn ở cổng 8080
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns --block-port 8080

# Chặn DoH/DoT ở tầng mạng bằng Windows Firewall (NC-10, chỉ máy ảo; luật OGK-DoH-* được gỡ khi dừng agent)
python service.py --run --server http://127.0.0.1:8000 --dns-port 53 --manage-dns --block-doh

# Cài thành dịch vụ Windows / gỡ
.\scripts\install_service.ps1 -ServerUrl http://<ip-server>:8000
.\scripts\uninstall_service.ps1
```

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
