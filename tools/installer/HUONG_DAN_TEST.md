# Hướng dẫn test bộ cài OGK-Setup.exe

Bộ cài này **chưa được cài thử lần nào**. Mới kiểm được rằng agent và giao diện sau đóng gói chạy được ở chế độ thử. Việc của người test là tìm xem phần cài đặt, dịch vụ, chặn, khóa và gỡ có chạy đúng không.

> **Chỉ cài trong máy ảo.** Bộ cài đổi DNS, khóa máy và chạy dịch vụ quyền SYSTEM. Không cài lên máy thật của bạn.

## 1. Cần có

| | Yêu cầu |
|---|---|
| Laptop (chạy máy chủ và web) | Git, Python 3.11+, Node.js; mã dự án ở nhánh `feature/installer` (bước 2.1) |
| Máy ảo (đóng vai máy trẻ) | Windows 10/11 x64, chạy trên VirtualBox hoặc VMware, **để mạng mặc định (NAT)** |
| File cài | `OGK-Setup.exe`, khoảng 31 MB (nhận riêng từ trưởng nhóm, không có trên git) |

Trong máy ảo cần 1 tài khoản quản trị và 1 tài khoản **thường** cho trẻ, cả hai **có mật khẩu**.

**Chụp snapshot máy ảo trước khi cài.** Hỏng thì quay lại snapshot.

Kiểm tra file cài không bị hỏng khi tải về. Chạy lệnh dưới, kết quả phải trùng dãy này (không phân biệt hoa thường). Khác thì hỏi lại trưởng nhóm trước khi cài.

```powershell
Get-FileHash .\OGK-Setup.exe
# d26bf67bde4e0df0251eea2e462b35d335cebd8edb2f4ebf1580a72214eb4161
```

## 2. Chuẩn bị laptop

Mọi lệnh chạy trong PowerShell. Ở mỗi khối lệnh, sửa `C:\duong-dan` thành nơi bạn đặt mã dự án.

### 2.1. Lấy mã và cài thư viện (chỉ lần đầu)

Chưa có mã dự án thì tải về (tài khoản GitHub phải có quyền vào repo):

```powershell
cd "C:\duong-dan"
git clone -b feature/installer https://github.com/thansouuu/OpenGuardKids.git
```

Đã có sẵn thì chuyển nhánh: `git fetch`, `git switch feature/installer`, rồi `git pull`.

Cài thư viện:

```powershell
$ROOT = "C:\duong-dan\OpenGuardKids"
cd "$ROOT\agent"
python -m venv .venv
& ".\.venv\Scripts\Activate.ps1"
python -m pip install -r requirements.txt -r ..\backend\requirements.txt
cd "$ROOT\backend"
if (-not (Test-Path .env)) { copy .env.example .env }
cd "$ROOT\frontend"
npm install --legacy-peer-deps
```

### 2.2. Lấy địa chỉ IP của laptop

Chạy `ipconfig`, ghi lại **IPv4 Address** của card đang dùng (Wi-Fi hoặc Ethernet). Dưới đây gọi là `IP_LAPTOP`.

### 2.3. Cửa sổ A: máy chủ

```powershell
$ROOT = "C:\duong-dan\OpenGuardKids"
cd "$ROOT\backend"
& "$ROOT\agent\.venv\Scripts\Activate.ps1"
$env:PYTHONUTF8 = 1
python scripts/gen_cert.py --host IP_LAPTOP
python -m uvicorn main:app --host 0.0.0.0 --port 8443 --ssl-certfile certs/cert.pem --ssl-keyfile certs/key.pem --no-proxy-headers
```

Lệnh `gen_cert.py` in ra một dòng `OGK_PINNED_CERT_SHA256=...`. **Chép lại dãy 64 ký tự** sau dấu `=`. Đó là vân tay chứng chỉ.

Chạy lại `gen_cert.py` sẽ tạo vân tay mới, khi đó phải cài lại bộ cài.

### 2.4. Cửa sổ B: web phụ huynh

```powershell
cd "C:\duong-dan\OpenGuardKids\frontend"
npm run dev:https
```

Mở `https://localhost:5173`, bỏ qua cảnh báo chứng chỉ. Đăng ký tài khoản và tạo hồ sơ trẻ.

### 2.5. Mở cổng (PowerShell quyền Administrator)

```powershell
New-NetFirewallRule -DisplayName "OGK server 8443" -Direction Inbound -Protocol TCP -LocalPort 8443 -Action Allow -Profile Any -RemoteAddress LocalSubnet
```

## 3. Cài trên máy ảo

1. Mở trình duyệt, vào `https://IP_LAPTOP:8443/api/v1/health`, bỏ qua cảnh báo. **Không mở được thì dừng**, lỗi nằm ở mạng hoặc máy chủ, chưa phải bộ cài.
2. Đăng nhập tài khoản quản trị, chạy `OGK-Setup.exe`. Nếu SmartScreen cảnh báo (file chưa ký số): **More info → Run anyway**.
3. Nhập:
   - Địa chỉ máy chủ: `https://IP_LAPTOP:8443`
   - Vân tay chứng chỉ: dãy 64 ký tự ở bước 2.3
4. Ở màn hình tùy chọn, tích **Chặn DNS-over-HTTPS**.
5. Đăng xuất, đăng nhập bằng tài khoản trẻ.

## 4. Các ca kiểm tra

Làm đúng thứ tự. Ghi **Đạt / Không đạt** vào cột cuối.

| # | Thao tác | Kết quả mong đợi | Kết quả |
|---|---|---|---|
| 1 | PowerShell: `Get-Service OGKAgentService` | Trạng thái `Running` | |
| 2 | Đăng nhập tài khoản trẻ, chờ khoảng 30 giây | Cửa sổ trẻ tự mở, có biểu tượng khay | |
| 3 | Lấy mã ghép trên web, nhập vào cửa sổ trẻ | Ghép thành công, web thấy thiết bị | |
| 4 | Trên web, chặn `facebook.com`, đợi 1 phút. Ở máy ảo chạy `nslookup facebook.com` | Trả về `127.0.0.1` | |
| 5 | Mở `facebook.com` bằng trình duyệt | Không vào được, hiện trang giải thích hoặc cảnh báo chứng chỉ | |
| 6 | Bấm **khóa máy** trên web | Máy ảo khóa trong vài giây | |
| 7 | Bấm **mở khóa** trên web, đăng nhập lại Windows | Vào được, không bị khóa lại | |
| 8 | Đóng cửa sổ trẻ bằng nút X | Cửa sổ chỉ ẩn, biểu tượng khay vẫn còn | |
| 9 | Khởi động lại máy ảo, đăng nhập tài khoản trẻ | Dịch vụ và cửa sổ trẻ tự chạy, không phải ghép lại | |
| 10 | Trên web, bấm **cộng giờ** 15 phút | Máy ảo hiện thông báo được cộng 15 phút | |
| 11 | Chạy lại `OGK-Setup.exe`, nhập đúng thông tin như lần đầu (cài đè) | Cài xong không báo lỗi, dịch vụ vẫn `Running` | |
| 12 | Gỡ trong **Settings → Apps → OpenGuard Kids** | `Get-Service OGKAgentService` báo không tồn tại | |
| 13 | Sau khi gỡ, mở một trang web bất kỳ và `facebook.com` | Vào mạng bình thường | |

Gỡ xong, thư mục `C:\ProgramData\OpenGuardKids` vẫn còn. Đây là chủ ý, không phải lỗi.

## 5. Gửi lại cho trưởng nhóm

- Bảng ở mục 4 đã điền, kể cả khi mọi ca đều đạt.
- Số thứ tự ca bị lỗi, việc đã làm, hiện tượng (kèm ảnh chụp).
- Phiên bản Windows của máy ảo và phần mềm máy ảo đang dùng.
- File `ogk-setup.log` trong `%TEMP%` của tài khoản đã cài.
- File `agent-service.log` và `agent-session.log` trong `C:\ProgramData\OpenGuardKids` (mở bằng quyền quản trị).

## 6. Dọn dẹp

- Máy ảo: quay lại snapshot.
- Laptop: nhấn Ctrl+C ở cửa sổ A và B, rồi xóa luật tường lửa (PowerShell quyền Administrator):

```powershell
Remove-NetFirewallRule -DisplayName "OGK server 8443"
```
