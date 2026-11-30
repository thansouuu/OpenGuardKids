<#
.SYNOPSIS
  Cài đặt OpenGuard Kids Agent thành Windows Service (chạy dưới LocalSystem, tự khởi động lại khi lỗi).

.DESCRIPTION
  Cần chạy bằng PowerShell "Run as administrator" trên máy của trẻ (Windows 10/11).
  Các bước: tạo môi trường Python + cài thư viện, đặt biến môi trường cấp máy, đăng ký dịch vụ,
  cấu hình Service Recovery Options (khởi động lại sau 5 giây), rồi khởi động dịch vụ.

  Dịch vụ KHÔNG tự đếm giờ trong phiên 0 mà chạy agent trong phiên đăng nhập của trẻ (xem agent/readme.md, AG-22).
  Biểu tượng khay hệ thống luôn hiển thị khi agent chạy; không có chế độ ẩn (F5).

.PARAMETER ServerUrl
  Địa chỉ OGK-Server (mặc định http://127.0.0.1:8000). Dùng https:// khi server đã bật TLS.

.PARAMETER DataDir
  Thư mục dữ liệu của agent (mặc định C:\ProgramData\OpenGuardKids). Chỉ SYSTEM/Administrators được ghi.

.PARAMETER PinnedCertSha256
  (Tùy chọn) Vân tay SHA-256 của chứng chỉ máy chủ để ghim (certificate pinning).

.PARAMETER CaFile
  (Tùy chọn) Đường dẫn tệp CA tự ký của phòng lab nếu không dùng ghim.

.PARAMETER AllowInsecureHttp
  Cho phép dùng http:// tới máy chủ ở máy KHÁC (không khuyến nghị, vi phạm yêu cầu TLS 1.2+ của F5).
  http:// tới chính máy này (127.0.0.1 / localhost) luôn được phép để phát triển, kèm cảnh báo.

.PARAMETER AllowWritableInstallDir
  Cho phép cài khi người dùng thường ghi được vào thư mục mã agent (CHỈ dùng trên máy phát triển). Dịch vụ chạy mã
  trong thư mục này bằng quyền SYSTEM, nên ai sửa được tệp .py là chiếm được quyền SYSTEM.

.PARAMETER BlockDoh
  (Tùy chọn, NC-10) Chặn DNS-over-HTTPS/TLS của các máy chủ DoH đã biết bằng Windows Firewall, để trình duyệt không
  vượt bộ lọc DNS. Đồng thời chặn DNS thường (cổng 53) tới mọi máy chủ trừ DNS thượng nguồn của agent, để ứng dụng tự
  đặt DNS riêng (ví dụ 8.8.8.8, hay DNS IPv6 của router) cũng phải đi qua bộ lọc. Chỉ tạo luật mang tiền tố OGK-DoH-;
  dịch vụ tự gỡ các luật này khi agent dừng hoặc khi gỡ cài đặt. Cài lại không kèm -BlockDoh thì tắt tính năng.

.EXAMPLE
  .\install_service.ps1 -ServerUrl https://192.168.1.10:8443 -PinnedCertSha256 ab12...ef -BlockDoh

.EXAMPLE
  .\install_service.ps1 -ServerUrl https://192.168.1.10:8443 -PinnedCertSha256 ab12...ef
#>
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [string]$ServerUrl = "http://127.0.0.1:8000",
    [string]$DataDir = (Join-Path $env:ProgramData "OpenGuardKids"),
    [string]$PinnedCertSha256 = "",
    [string]$CaFile = "",
    [switch]$AllowInsecureHttp,
    [switch]$AllowWritableInstallDir,
    [switch]$BlockDoh
)

$ErrorActionPreference = "Stop"
$AgentDir = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $AgentDir ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"

# --- F5: kênh truyền phải là TLS 1.2+ ---
$Uri = [Uri]$ServerUrl
if ($Uri.Scheme -ne "https") {
    if ($Uri.IsLoopback) {
        Write-Warning "Đang dùng HTTP tới chính máy này. Chỉ để phát triển; khi nghiệm thu hãy dùng https:// kèm -PinnedCertSha256."
    } elseif (-not $AllowInsecureHttp) {
        throw "Máy chủ ở máy khác phải dùng https:// (F5: TLS 1.2+). Nếu cố ý thử nghiệm, thêm -AllowInsecureHttp."
    }
}

# --- Mã agent chạy bằng SYSTEM: người dùng thường không được ghi vào thư mục này ---
# SID: Everyone, Authenticated Users, BUILTIN\Users (dùng SID để không phụ thuộc ngôn ngữ Windows)
$WeakSids = @("S-1-1-0", "S-1-5-11", "S-1-5-32-545")
$WriteMask = [System.Security.AccessControl.FileSystemRights]"WriteData, AppendData"
$Writable = (Get-Acl $AgentDir).GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier]) |
    Where-Object { $_.AccessControlType -eq "Allow" -and $WeakSids -contains $_.IdentityReference.Value -and
        (($_.FileSystemRights -band $WriteMask) -ne 0) }
if ($Writable) {
    $Message = "Người dùng thường đang GHI được vào '$AgentDir'. Hãy chép dự án vào thư mục chỉ quản trị viên ghi được (ví dụ C:\Program Files\OpenGuardKids) rồi cài lại."
    if (-not $AllowWritableInstallDir) { throw "$Message (Máy phát triển: thêm -AllowWritableInstallDir.)" }
    Write-Warning $Message
}

# --- Tài khoản của trẻ không được thuộc nhóm Administrators (F5) ---
Write-Host "==> Thành viên nhóm Administrators (tài khoản của trẻ KHÔNG được có trong danh sách):" -ForegroundColor Cyan
try { Get-LocalGroupMember -SID "S-1-5-32-544" | ForEach-Object { Write-Host "     $($_.Name)" } }
catch { Write-Warning "Không liệt kê được; hãy tự kiểm tra bằng lệnh: net localgroup Administrators" }

Write-Host "==> Tạo môi trường Python và cài thư viện" -ForegroundColor Cyan
if (-not (Test-Path $Py)) { python -m venv $Venv }
& $Py -m pip install --quiet --upgrade pip
& $Py -m pip install --quiet -r (Join-Path $AgentDir "requirements.txt")

Write-Host "==> Hoàn tất cài đặt pywin32 (pythonservice.exe)" -ForegroundColor Cyan
$PostInstall = Join-Path $Venv "Scripts\pywin32_postinstall.py"
if (Test-Path $PostInstall) { & $Py $PostInstall -install | Out-Null }

Write-Host "==> Đặt biến môi trường cấp máy" -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
[Environment]::SetEnvironmentVariable("OGK_AGENT_DATA_DIR", $DataDir, "Machine")
[Environment]::SetEnvironmentVariable("OGK_SERVER_URL", $ServerUrl, "Machine")
if ($PinnedCertSha256) { [Environment]::SetEnvironmentVariable("OGK_PINNED_CERT_SHA256", $PinnedCertSha256, "Machine") }
if ($CaFile) { [Environment]::SetEnvironmentVariable("OGK_CA_FILE", $CaFile, "Machine") }
# NC-10: chặn DoH/DoT bằng Windows Firewall (chỉ luật OGK-DoH-*, dịch vụ gỡ luật khi agent dừng)
if ($BlockDoh) { [Environment]::SetEnvironmentVariable("OGK_BLOCK_DOH", "1", "Machine") }
else { [Environment]::SetEnvironmentVariable("OGK_BLOCK_DOH", $null, "Machine") }

Write-Host "==> Đăng ký dịch vụ OGKAgentService" -ForegroundColor Cyan
$Service = Join-Path $AgentDir "service.py"
& $Py $Service service --startup auto install
sc.exe failure OGKAgentService reset= 86400 actions= restart/5000/restart/5000/restart/5000 | Out-Null

# Dịch vụ không thấy biến môi trường cấp máy vừa đặt cho tới khi khởi động lại Windows, nên ghi thêm vào biến môi
# trường RIÊNG của dịch vụ (được nạp ngay khi dịch vụ khởi động).
$ServiceEnv = @("OGK_AGENT_DATA_DIR=$DataDir", "OGK_SERVER_URL=$ServerUrl")
if ($PinnedCertSha256) { $ServiceEnv += "OGK_PINNED_CERT_SHA256=$PinnedCertSha256" }
if ($CaFile) { $ServiceEnv += "OGK_CA_FILE=$CaFile" }
if ($BlockDoh) { $ServiceEnv += "OGK_BLOCK_DOH=1" }
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\OGKAgentService" -Name "Environment" `
    -PropertyType MultiString -Value $ServiceEnv -Force | Out-Null

Write-Host "==> Khởi động dịch vụ" -ForegroundColor Cyan
Start-Service OGKAgentService
Get-Service OGKAgentService | Format-Table Name, Status, StartType -AutoSize

Write-Host ""
Write-Host "Xong. Nhật ký: $DataDir\agent-service.log và $DataDir\agent-session.log" -ForegroundColor Green
Write-Host "Giao diện của trẻ tự mở trong phiên đang đăng nhập; nhập mã ghép đôi ở đó (thông tin kết nối: $DataDir\public\ipc.json)." -ForegroundColor Green
