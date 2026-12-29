# Trình gỡ cài đặt gọi tệp này: dừng và xóa dịch vụ, trả DNS và tường lửa về bình thường. Dữ liệu được giữ lại.
$ErrorActionPreference = "Continue"
$Name = "OGKAgentService"

Stop-Service $Name -Force -ErrorAction SilentlyContinue
sc.exe delete $Name | Out-Null
Get-Process OGK-Agent, OGK-GocCuaCon -ErrorAction SilentlyContinue | Stop-Process -Force

# Mọi card còn trỏ về bộ lọc, kể cả card đang mất kết nối lúc gỡ
Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object { $_.ServerAddresses -contains "127.0.0.1" } | ForEach-Object {
    netsh interface ip set dns name="$($_.InterfaceAlias)" dhcp | Out-Null
}
Get-NetFirewallRule -DisplayName "OGK-DoH-*" -ErrorAction SilentlyContinue | Remove-NetFirewallRule -ErrorAction SilentlyContinue

foreach ($v in "OGK_AGENT_DATA_DIR", "OGK_SERVER_URL", "OGK_PINNED_CERT_SHA256", "OGK_BLOCK_DOH") {
    [Environment]::SetEnvironmentVariable($v, $null, "Machine")
}
