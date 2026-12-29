# Bộ cài gọi tệp này (đã có quyền quản trị) để đăng ký và khởi động dịch vụ.
param(
    [Parameter(Mandatory)][string]$ServerUrl,
    [string]$PinnedCertSha256 = "",
    [switch]$BlockDoh
)
$ErrorActionPreference = "Stop"
$Name = "OGKAgentService"
$DataDir = Join-Path $env:ProgramData "OpenGuardKids"
$Exe = Join-Path $PSScriptRoot "agent\OGK-Agent.exe"

try {
    Start-Transcript -Path (Join-Path $env:TEMP "ogk-setup.log") -Force | Out-Null
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

    $vars = [ordered]@{
        OGK_AGENT_DATA_DIR     = $DataDir
        OGK_SERVER_URL         = $ServerUrl
        OGK_PINNED_CERT_SHA256 = $PinnedCertSha256
        OGK_BLOCK_DOH          = $(if ($BlockDoh) { "1" } else { "" })
    }
    foreach ($k in $vars.Keys) {
        $value = if ($vars[$k]) { $vars[$k] } else { $null }
        [Environment]::SetEnvironmentVariable($k, $value, "Machine")
    }

    if (-not (Get-Service $Name -ErrorAction SilentlyContinue)) {
        New-Service -Name $Name -BinaryPathName "`"$Exe`"" -StartupType Automatic `
            -DisplayName "OpenGuard Kids Companion Agent Service" `
            -Description "Đồng hành quản lý thời gian dùng máy và lọc DNS cho trẻ em." | Out-Null
    }
    sc.exe failure $Name reset= 86400 actions= restart/5000/restart/5000/restart/5000 | Out-Null

    # Dịch vụ chưa thấy biến môi trường cấp máy cho tới khi khởi động lại Windows nên ghi riêng cho dịch vụ
    $serviceEnv = @($vars.Keys | Where-Object { $vars[$_] } | ForEach-Object { "$_=$($vars[$_])" })
    New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\$Name" -Name "Environment" `
        -PropertyType MultiString -Value $serviceEnv -Force | Out-Null

    Start-Service $Name
    exit 0
} catch {
    Write-Host $_
    exit 1
} finally {
    try { Stop-Transcript | Out-Null } catch {}
}
