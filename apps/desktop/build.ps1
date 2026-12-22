$ErrorActionPreference = 'Stop'
$DesktopDirectory = $PSScriptRoot
$Python = Join-Path $DesktopDirectory '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    py -3.12 -m venv (Join-Path $DesktopDirectory '.venv')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& $Python -m pip install -r (Join-Path $DesktopDirectory 'requirements.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location $DesktopDirectory
try {
    & $Python -m PyInstaller --noconfirm --clean --windowed --onefile --name VitalX --collect-all webview vitalx_desktop.py
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
