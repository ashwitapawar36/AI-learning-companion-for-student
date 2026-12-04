$ErrorActionPreference = "Continue"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== AI Learning Companion - Phase 0 Environment Diagnostics ===" -ForegroundColor Cyan

# 1. Git
Write-Host "`n[1] Git" -ForegroundColor Yellow
if (Get-Command git -ErrorAction SilentlyContinue) {
    git --version
} else {
    Write-Host "FAIL: git not found on PATH" -ForegroundColor Red
}

# 2. Virtual Environment & Python Version
Write-Host "`n[2] Python Virtual Environment" -ForegroundColor Yellow
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    Write-Host "PASS: Found $VenvPython" -ForegroundColor Green
    & $VenvPython --version
} else {
    Write-Host "FAIL: Virtual environment missing at $VenvPython" -ForegroundColor Red
    exit 1
}

# 3. Required Python Packages
Write-Host "`n[3] Required Python Packages" -ForegroundColor Yellow
@'
modules = [
    "fastapi", "uvicorn", "streamlit", "sqlalchemy", "psycopg",
    "pydantic", "pydantic_settings", "dotenv", "requests", "httpx",
    "ollama", "langchain", "langchain_core", "langchain_community",
    "langchain_text_splitters", "langchain_ollama", "langchain_huggingface",
    "sentence_transformers", "faiss", "pypdf", "docx", "lxml", "sklearn", "pandas",
    "numpy", "plotly", "pytest",
]
failed = []
for m in modules:
    try:
        __import__(m)
    except Exception as exc:
        failed.append((m, str(exc)))
if failed:
    for m, err in failed:
        print(f"FAIL: {m}: {err}")
    raise SystemExit(1)
print(f"PASS: All {len(modules)} core packages imported successfully.")
'@ | & $VenvPython -

# 4. PostgreSQL Connectivity
Write-Host "`n[4] PostgreSQL Connectivity (SELECT 1)" -ForegroundColor Yellow
@'
from backend.database import check_database_connection
ok, msg = check_database_connection()
print(("PASS: " if ok else "FAIL: ") + msg)
raise SystemExit(0 if ok else 1)
'@ | & $VenvPython -

# 5. Ollama & Qwen Model
Write-Host "`n[5] Ollama Service & qwen2.5:3b" -ForegroundColor Yellow
@'
import os, requests
from dotenv import load_dotenv
load_dotenv(".env")
base = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
target_model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
try:
    r = requests.get(f"{base}/api/tags", timeout=5)
    r.raise_for_status()
    names = [m.get("name", "") for m in r.json().get("models", [])]
    print("PASS: Ollama reachable at", base)
    if any(target_model in n for n in names):
        print(f"PASS: Model {target_model} is available.")
    else:
        print(f"FAIL: Model {target_model} not found. Available:", names)
except Exception as exc:
    print("FAIL: Ollama check failed:", type(exc).__name__)
'@ | & $VenvPython -

# 6. Embedding Model & FAISS
Write-Host "`n[6] Embedding Model (BAAI/bge-small-en-v1.5) & FAISS" -ForegroundColor Yellow
$env:HF_HUB_DISABLE_XET = "1"
@'
import numpy as np, faiss
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
texts = [
    "Photosynthesis converts sunlight into chemical energy in plants.",
    "Relational databases store structured data in tables.",
]
vecs = np.asarray(model.encode(texts, normalize_embeddings=True), dtype="float32")
assert vecs.shape == (2, 384), f"Unexpected shape {vecs.shape}"
assert np.isfinite(vecs).all(), "Non-finite values detected"

index = faiss.IndexFlatIP(384)
index.add(vecs)
q = np.asarray(model.encode(["How do plants make energy from light?"], normalize_embeddings=True), dtype="float32")
scores, indices = index.search(q, k=1)
print(f"PASS: Embedding dim={vecs.shape[1]}, top FAISS match index={indices[0][0]}, score={scores[0][0]:.4f}")
'@ | & $VenvPython -

# 7. Local Ports
Write-Host "`n[7] Local Ports (5432, 11434, 8000, 8501)" -ForegroundColor Yellow
foreach ($p in @(5432, 11434, 8000, 8501)) {
    $conn = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) {
        $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        $pname = if ($proc) { $proc.ProcessName } else { "Unknown" }
        Write-Host ("Port {0}: LISTENING ({1}, PID {2})" -f $p, $pname, $conn.OwningProcess)
    } else {
        Write-Host ("Port {0}: FREE" -f $p)
    }
}
