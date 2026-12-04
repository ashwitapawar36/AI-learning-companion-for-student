$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== AI Learning Companion - Application Startup ===" -ForegroundColor Cyan

# 1. Verify Virtual Environment
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython. Create it first with: py -3.11 -m venv .venv"
    exit 1
}

# 2. Verify .env presence (never expose credentials)
if (-not (Test-Path (Join-Path $RepoRoot ".env"))) {
    Write-Error "Configuration file '.env' not found. Copy '.env.example' to '.env' and set local credentials first."
    exit 1
}

# 3. Verify Core Python Dependencies
Write-Host "[1/5] Verifying Python packages..." -ForegroundColor Yellow
& $VenvPython -c "import fastapi, uvicorn, streamlit, sqlalchemy, psycopg, alembic, faiss, sentence_transformers"
if ($LASTEXITCODE -ne 0) {
    Write-Error "One or more required packages failed to import. Run: .venv\Scripts\python.exe -m pip install -r requirements.txt"
    exit 1
}

# 4. Verify PostgreSQL Connectivity & Alembic Migration State
Write-Host "[2/5] Checking PostgreSQL connection..." -ForegroundColor Yellow
& $VenvPython -c "from backend.database import check_database_connection; ok, msg = check_database_connection(); print(msg); raise SystemExit(0 if ok else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Error "PostgreSQL is unreachable. Ensure the local PostgreSQL service is running and '.env' credentials match."
    exit 1
}

Write-Host "[3/5] Checking Alembic schema state..." -ForegroundColor Yellow
$AlembicOut = & $VenvPython -c "from sqlalchemy import text; from backend.database import engine; print(engine.connect().execute(text('SELECT version_num FROM alembic_version')).scalar_one())"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Alembic version check failed. Ensure migrations have been applied with: .venv\Scripts\python.exe -m alembic upgrade head"
    exit 1
}
Write-Host "Alembic revision: $AlembicOut"

# 5. Check Ollama Availability (non-fatal: deterministic mentor & planner work offline)
Write-Host "[4/5] Checking local Ollama server..." -ForegroundColor Yellow
$PrevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $VenvPython -c "from backend.services.ollama_service import check_ollama_health; r, m, msg = check_ollama_health(); print(msg); raise SystemExit(0 if (r and m) else 2)"
$OllamaExit = $LASTEXITCODE
$ErrorActionPreference = $PrevEap
if ($OllamaExit -ne 0) {
    Write-Warning "Local Ollama or qwen2.5:3b not ready. AI Tutor & optional summaries will use deterministic fallbacks."
}

# 6. Start Backend (port 8000) & Frontend (port 8501) without duplicate instances
Write-Host "[5/5] Launching services..." -ForegroundColor Yellow

$BackendListen = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($BackendListen) {
    Write-Host "FastAPI backend already listening on http://localhost:8000 (PID $($BackendListen.OwningProcess))." -ForegroundColor Green
} else {
    Start-Process -FilePath $VenvPython -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--workers", "1") -WorkingDirectory $RepoRoot -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Host "Started FastAPI backend at http://localhost:8000" -ForegroundColor Green
}

$FrontendListen = Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($FrontendListen) {
    Write-Host "Streamlit frontend already listening on http://localhost:8501 (PID $($FrontendListen.OwningProcess))." -ForegroundColor Green
} else {
    Start-Process -FilePath $VenvPython -ArgumentList @("-m", "streamlit", "run", "frontend/app.py", "--server.address", "127.0.0.1", "--server.port", "8501", "--server.headless", "true") -WorkingDirectory $RepoRoot -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Host "Started Streamlit frontend at http://localhost:8501" -ForegroundColor Green
}

Write-Host "`nReady for use & demonstration:" -ForegroundColor Cyan
Write-Host "  Frontend UI : http://localhost:8501"
Write-Host "  Backend API : http://localhost:8000"
Write-Host "  API Docs    : http://localhost:8000/docs"
