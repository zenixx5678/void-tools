#requires -Version 5.1
# Build VOID Tools.exe (PyInstaller, onefile, windowed).
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

Write-Host "[1/3] Installing build dependencies..."
& $py -m pip install --disable-pip-version-check -q -r requirements.txt pyinstaller pillow

Write-Host "[2/3] Generating assets (icon, checkmarks)..."
& $py scripts\make_assets.py

Write-Host "[3/3] Building exe..."
& $py -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "VOID Tools" `
    --icon "$root\assets\void.ico" `
    --add-data "$root\assets;assets" `
    --paths "src" `
    --exclude-module tkinter `
    --exclude-module pytest `
    --exclude-module PIL `
    --distpath "dist" `
    --workpath "build\pyinstaller" `
    --specpath "build" `
    run_void.py

if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
$exe = Join-Path $root "dist\VOID Tools.exe"
if (-not (Test-Path $exe)) { throw "Build artifact not found: $exe" }
$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "Done: $exe ($size MB)"
