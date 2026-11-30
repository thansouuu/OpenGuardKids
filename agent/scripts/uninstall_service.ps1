<#
.SYNOPSIS
  Gỡ OpenGuard Kids Agent: dừng dịch vụ, xóa dịch vụ, trả DNS card mạng về tự động (DHCP).

.DESCRIPTION
  Cần chạy bằng PowerShell "Run as administrator". Phần mềm này là công cụ đồng hành minh bạch nên luôn có
  thể gỡ bình thường qua script này (không có cơ chế chống gỡ kiểu mã độc).

.PARAMETER RemoveData
  Xóa luôn thư mục dữ liệu của agent (CSDL đệm, khóa lưu trữ, nhật ký). Mặc định giữ lại.
#>
#Requires -RunAsAdministrator
[CmdletBinding()]
param([switch]$RemoveData)

$ErrorActionPreference = "Continue"
$AgentDir = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $AgentDir ".venv\Scripts\python.exe"
$DataDir = [Environment]::GetEnvironmentVariable("OGK_AGENT_DATA_DIR", "Machine")

Write-Host "==> Dừng và xóa dịch vụ" -ForegroundColor Cyan
Stop-Service OGKAgentService -ErrorAction SilentlyContinue
if (Test-Path $Py) { & $Py (Join-Path $AgentDir "service.py") service remove } else { sc.exe delete OGKAgentService | Out-Null }

Write-Host "==> Trả DNS các card mạng về tự động (DHCP)" -ForegroundColor Cyan
Get-NetAdapter | Where-Object Status -eq "Up" | ForEach-Object {
    netsh interface ip set dns name="$($_.Name)" dhcp | Out-Null
    Write-Host "   $($_.Name): DHCP"
}

Write-Host "==> Gỡ luật tường lửa chặn DoH của agent (nếu có)" -ForegroundColor Cyan
Get-NetFirewallRule -DisplayName "OGK-DoH-*" -ErrorAction SilentlyContinue | Remove-NetFirewallRule -ErrorAction SilentlyContinue

Write-Host "==> Xóa biến môi trường cấp máy" -ForegroundColor Cyan
foreach ($name in "OGK_AGENT_DATA_DIR", "OGK_SERVER_URL", "OGK_PINNED_CERT_SHA256", "OGK_CA_FILE", "OGK_BLOCK_DOH") {
    [Environment]::SetEnvironmentVariable($name, $null, "Machine")
}

if ($RemoveData -and $DataDir -and (Test-Path $DataDir)) {
    Write-Host "==> Xóa thư mục dữ liệu $DataDir" -ForegroundColor Cyan
    Remove-Item -Recurse -Force $DataDir
}
Write-Host "Đã gỡ OpenGuard Kids Agent." -ForegroundColor Green
