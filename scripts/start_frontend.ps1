$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython. Create it first with: py -3.11 -m venv .venv"
    exit 1
}

$Port = 8501
$Existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($Existing) {
    $Proc = Get-Process -Id $Existing.OwningProcess -ErrorAction SilentlyContinue
    $ProcName = if ($Proc) { $Proc.ProcessName } else { "Unknown" }
    Write-Warning "Port $Port is already in use by process '$ProcName' (PID $($Existing.OwningProcess))."
    Write-Host "Stop the existing process or inspect http://127.0.0.1:$Port before starting another frontend instance."
    exit 1
}

Write-Host "Starting Streamlit frontend at http://127.0.0.1:$Port ..." -ForegroundColor Cyan
& $VenvPython -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port $Port
