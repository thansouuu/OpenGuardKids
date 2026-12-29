# Tạo tools\installer\dist\OGK-Setup.exe (cần Inno Setup 6). Dùng môi trường Python tạm riêng.
param([string]$VenvDir = (Join-Path $env:TEMP "ogk-setup-venv"))

$Here = $PSScriptRoot
$Root = Split-Path -Parent (Split-Path -Parent $Here)
$Agent = Join-Path $Root "agent"
$Tray = Join-Path $Agent "tray_ui"
$Py = Join-Path $VenvDir "Scripts\python.exe"
$Dist = Join-Path $Here "build\dist"
$Work = Join-Path $Here "build\work"

if (-not (Test-Path $Py)) { python -m venv $VenvDir }
& $Py -m pip install --quiet pyinstaller -r (Join-Path $Agent "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Cài thư viện thất bại." }

# Python bản Miniconda/Anaconda để DLL trong Library\bin, PyInstaller không tự gom
$Base = & $Py -c "import sys; print(sys.base_prefix)"
$Dlls = foreach ($Name in "libssl-3-x64", "libcrypto-3-x64", "ffi*", "libbz2", "liblzma", "libmpdec*", "libexpat", "expat", "zlib", "sqlite3") {
    Get-ChildItem (Join-Path $Base "Library\bin\$Name.dll") -ErrorAction SilentlyContinue |
        ForEach-Object { "--add-binary"; "$($_.FullName);." }
}
$Common = @("--noconfirm", "--clean", "--onedir", "--noconsole", "--distpath", $Dist, "--workpath", $Work, "--specpath", $Work)

$Packages = foreach ($p in "agent_core", "local_cache", "dns_proxy", "process_monitor", "sync_client", "features", "tray_ui", "websockets") {
    "--collect-submodules"; $p
}
& $Py -m PyInstaller @Common @Dlls @Packages --name OGK-Agent --paths $Agent `
    --hidden-import service --hidden-import win32timezone (Join-Path $Here "agent_entry.py")
if ($LASTEXITCODE -ne 0) { throw "Đóng gói agent thất bại." }

& $Py -m PyInstaller @Common @Dlls --add-data "$(Join-Path $Tray 'Desktop_ui\vendor');vendor" --name OGK-GocCuaCon --paths $Tray --paths (Join-Path $Tray "Desktop_ui") `
    (Join-Path $Root "tools\child_exe\launcher.py")
if ($LASTEXITCODE -ne 0) { throw "Đóng gói giao diện thất bại." }

$Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6", "${env:ProgramFiles(x86)}\Inno Setup 6", "$env:ProgramFiles\Inno Setup 6") |
    ForEach-Object { Join-Path $_ "ISCC.exe" } | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "Chưa có Inno Setup 6. Cài: winget install JRSoftware.InnoSetup" }
& $Iscc /Qp (Join-Path $Here "setup.iss")
if ($LASTEXITCODE -ne 0) { throw "Tạo bộ cài thất bại." }
