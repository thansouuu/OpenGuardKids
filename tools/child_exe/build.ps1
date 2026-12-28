# Đóng gói giao diện trẻ thành một file: tools\child_exe\dist\OGK-GocCuaCon.exe
# Dùng môi trường Python tạm riêng, không đụng tới agent\.venv.
param([string]$VenvDir = (Join-Path $env:TEMP "ogk-child-exe-venv"))

$Here = $PSScriptRoot
$Root = Split-Path -Parent (Split-Path -Parent $Here)
$Tray = Join-Path $Root "agent\tray_ui"
$Py = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $Py)) { python -m venv $VenvDir }
& $Py -m pip install --quiet pyinstaller "pywebview>=5.0" "pystray>=0.19" "Pillow>=10"
if ($LASTEXITCODE -ne 0) { throw "Cài thư viện thất bại." }

# Python bản Miniconda/Anaconda để DLL trong Library\bin, PyInstaller không tự gom (thiếu thì exe lỗi "DLL load failed")
$Base = & $Py -c "import sys; print(sys.base_prefix)"
$Dlls = foreach ($Name in "libssl-3-x64", "libcrypto-3-x64", "ffi*", "libbz2", "liblzma", "libmpdec*", "libexpat", "expat", "zlib", "sqlite3") {
    Get-ChildItem (Join-Path $Base "Library\bin\$Name.dll") -ErrorAction SilentlyContinue |
        ForEach-Object { "--add-binary"; "$($_.FullName);." }
}

& $Py -m PyInstaller --noconfirm --clean --onefile --noconsole --name OGK-GocCuaCon @Dlls --add-data "$(Join-Path $Tray 'Desktop_ui\vendor');vendor" `
    --paths $Tray --paths (Join-Path $Tray "Desktop_ui") `
    --distpath (Join-Path $Here "dist") --workpath (Join-Path $Here "build") --specpath (Join-Path $Here "build") `
    (Join-Path $Here "launcher.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller thất bại." }
