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

.EXAMPLE
  .\install_service.ps1 -ServerUrl https://192.168.1.10:8443 -PinnedCertSha256 ab12...ef
#>
#Requires -RunAsAdministrator
[CmdletBinding()]
param(
    [string]$ServerUrl = "http://127.0.0.1:8000",
    [string]$DataDir = (Join-Path $env:ProgramData "OpenGuardKids"),
    [string]$PinnedCertSha256 = "",
    [string]$CaFile = ""
)

$ErrorActionPreference = "Stop"
$AgentDir = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $AgentDir ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"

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

Write-Host "==> Đăng ký dịch vụ OGKAgentService" -ForegroundColor Cyan
$Service = Join-Path $AgentDir "service.py"
& $Py $Service service --startup auto install
sc.exe failure OGKAgentService reset= 86400 actions= restart/5000/restart/5000/restart/5000 | Out-Null

Write-Host "==> Khởi động dịch vụ" -ForegroundColor Cyan
Start-Service OGKAgentService
Get-Service OGKAgentService | Format-Table Name, Status, StartType -AutoSize

Write-Host ""
Write-Host "Xong. Nhật ký: $DataDir\agent-service.log và $DataDir\agent-session.log" -ForegroundColor Green
Write-Host "Ghép đôi: tiến trình tray gọi POST /ipc/pair (thông tin kết nối ở $DataDir\public\ipc.json)." -ForegroundColor Green
