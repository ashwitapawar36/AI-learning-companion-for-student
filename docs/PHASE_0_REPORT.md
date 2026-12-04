# Phase 0 Report — Environment Setup and Project Initialization

## 1. Installed & Reused Software Versions

| Component | Status | Version |
| --- | --- | --- |
| Operating System | Existing | Microsoft Windows 11 Pro (`10.0.26300`, 64-bit) |
| Windows Package Manager | Existing | `winget v1.29.380` |
| Python 3.11 | Installed via `winget` (`Python.Python.3.11`) | `Python 3.11.9` |
| Git | Existing | `git version 2.55.0.windows.3` |
| PostgreSQL Server | Existing (reused) | `PostgreSQL 18.4` (`postgresql-x64-18` service, port `5432`) |
| Ollama | Installed via `winget` (`Ollama.Ollama`) | `0.40.20` (`http://127.0.0.1:11434`) |
| Local LLM | Pulled via Ollama | `qwen2.5:3b` (`1.9 GB`, ID `357c53fb659c`) |
| Embedding Model | Cached via HuggingFace/SentenceTransformers | `BAAI/bge-small-en-v1.5` (384-d CPU) |

## 2. System Specifications Relevant to Model Performance

- **CPU:** 13th Gen Intel(R) Core(TM) i7-13620H (10 cores / 16 logical processors)
- **RAM:** ~15.59 GB total visible physical memory (~4.01 GB free before model loading during initial check)
- **GPU:** Intel(R) UHD Graphics (integrated; no discrete NVIDIA CUDA GPU — CPU PyTorch + `faiss-cpu` selected)
- **Disk Space:** Drive `C:` ~104.97 GB free, Drive `D:` ~234.28 GB free

## 3. Resolved Key Dependencies (`.venv`)

Full exact freeze is recorded in `requirements-lock.txt`. Key direct packages verified with `pip check` (`No broken requirements found.`):

- `fastapi==0.165.1`, `uvicorn==0.55.0`, `streamlit==1.68.0`
- `SQLAlchemy==2.0.36`, `psycopg==3.2.3`, `psycopg-binary==3.2.3`
- `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `python-dotenv==1.2.4`
- `requests==2.34.2`, `httpx==0.29.0`, `python-multipart==0.0.34`
- `ollama==0.6.5`, `langchain==1.5.2`, `langchain-core==1.9.0`, `langchain-community==0.4.2`, `langchain-text-splitters==1.2.0`, `langchain-ollama==1.2.0`, `langchain-huggingface==1.3.0`
- `torch==2.6.0+cpu`, `sentence-transformers==4.1.0`, `transformers==4.51.3`, `huggingface-hub==0.36.0`, `faiss-cpu==1.9.0`
- `pypdf==7.2.0`, `scikit-learn==1.9.1`, `pandas==2.2.3`, `numpy==2.4.6`, `plotly==7.2.0`, `pytest==9.2.0`

> **Environment Note (Windows Smart App Control):** Windows 11 Smart App Control (`VerifiedAndReputablePolicyState=1`) blocked brand-new unsigned `.pyd`/`.dll` binaries from bleeding-edge wheel releases (`SQLAlchemy 2.1.9`, `psycopg-binary 3.3.9`, `pandas 3.1.2`, `faiss-cpu 1.16.0`, `torch 2.15.0+cpu`, `kernels`, `uuid-utils 0.20.0`, `regex 2026.12.2`). Pinning established compatible releases in `requirements.txt` resolved all DLL load blocks cleanly without disabling any Windows security feature.

## 4. Files Created or Modified

- Repository config: `.gitignore`, `.env.example`, `.env` (local only, untracked), `requirements.txt`, `requirements-lock.txt`, `.streamlit/config.toml`
- Backend: `backend/__init__.py`, `backend/config.py`, `backend/database.py`, `backend/main.py`, package `__init__.py` files for `models/`, `schemas/`, `routers/`, `services/`, `utils/`
- Frontend: `frontend/__init__.py`, `frontend/app.py`, `frontend/utils/__init__.py`, `frontend/utils/api_client.py`, `frontend/components/__init__.py`, `.gitkeep` files for `pages/` and `assets/`
- Data directories: `.gitkeep` in `data/uploads/`, `data/knowledge_base/`, `data/vector_store/`, `data/datasets/`
- Scripts: `scripts/start_backend.ps1`, `scripts/start_frontend.ps1`, `scripts/check_environment.ps1`
- Tests: `tests/__init__.py`, `tests/test_phase0.py`, `tests/test_db_integration.py`
- Docs: `README.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_CONTEXT.md`, `docs/PHASE_0_REPORT.md`, `docs/PROJECT_STATUS.md`

## 5. Verification & Test Results

| # | Smoke Check | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Python 3.11 `.venv` working | PASS | `.venv\Scripts\python.exe --version` -> `Python 3.11.9` |
| 2 | Required packages import | PASS | All 25 core packages imported successfully |
| 3 | `pip check` dependency consistency | PASS | `No broken requirements found.` |
| 4 | PostgreSQL running | PASS | `postgresql-x64-18` running on `127.0.0.1:5432` |
| 5 | App DB user `study_app` connects | PASS | `test_postgresql_select_one_integration` passed |
| 6 | `SELECT 1` succeeds | PASS | `check_database_connection()` returned `(True, "Database connection successful.")` |
| 7 | Ollama service responds | PASS | `http://127.0.0.1:11434` (`ollama 0.40.20`) |
| 8 | `qwen2.5:3b` produces real response | PASS | Answered database question in `5.12s` |
| 9 | `BAAI/bge-small-en-v1.5` produces 384-d vector | PASS | Shape `(3, 384)`, `FINITE: True` |
| 10 | FAISS indexes & retrieves sample vectors | PASS | `IndexFlatIP(384)` matched photosynthesis doc (`score=0.8443` / `0.8422`) |
| 11 | FastAPI `/health` succeeds | PASS | HTTP `200` `{"status":"ok","service":"backend",...}` |
| 12 | FastAPI `/health/database` succeeds | PASS | HTTP `200` `{"status":"ok","database":"connected",...}` |
| 13 | Streamlit loads (`http://127.0.0.1:8501`) | PASS | HTTP `200` + `AppTest` rendered with zero exceptions |
| 14 | Streamlit communicates with FastAPI | PASS | `AppTest` showed live `Connected` messages from FastAPI |
| 15 | Secrets/large files excluded from Git | PASS | `git status --ignored -s` confirmed `.env` and `.venv/` ignored |
| 16 | Pytest suite (`tests/`) | PASS | `8 passed in 1.43s` (6 unit + 2 live DB integration tests) |

## 6. Manual Interventions Performed

- User created PostgreSQL role `study_app` and database `study_companion` using local `postgres` credentials, and populated `DB_PASSWORD` in local `.env`.

## 7. Blockers, Pending Downloads, and Known Limitations

- **Blockers:** None.
- **Pending Downloads:** None for Phase 0 (`qwen2.5:3b` and `BAAI/bge-small-en-v1.5` are both cached locally).
- **Known Limitations:**
  - `hf_xet` stalled during initial HuggingFace blob fetch; `HF_HUB_DISABLE_XET=1` is set in `scripts/check_environment.ps1` (once cached, offline load succeeds cleanly).
  - Running inside an Antigravity sandbox hides per-user installs outside the workspace; normal local PowerShell/VS Code terminals work directly.
  - Visual browser rendering was verified via HTTP `200` on `http://127.0.0.1:8501` and Streamlit `AppTest`; user should also open `http://127.0.0.1:8501` in a desktop browser to visually inspect the layout.

## 8. Next-Phase Prerequisites (Phase 1)

- Confirm `main` branch commit & push succeeded.
- Design and create PostgreSQL SQLAlchemy ORM models (students, subjects/topics, study sessions, quiz attempts, mentor check-ins) in `backend/models/` and Pydantic schemas in `backend/schemas/`.
