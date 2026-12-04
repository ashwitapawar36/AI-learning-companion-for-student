# Project Status — AI Learning Companion for Students

- **Current Phase:** Phase 1 — Student Management, Authentication, and Profiles (Complete & Verified)
- **Completed Phases:** Phase 0, Phase 1
- **Next Phase to Implement:** Phase 2 — Document Ingestion (PyPDF + BGE + FAISS) and Grounded RAG AI Tutor

## Working Features

- **Phase 0 Foundation:** Python 3.11.9 `.venv`, PostgreSQL 18.4 (`study_companion` via `study_app`), Ollama (`0.40.20`) with `qwen2.5:3b`, `BAAI/bge-small-en-v1.5` + `faiss-cpu`, and FastAPI/Streamlit health checks (`/`, `/health`, `/health/database`).
- **Database Models (`backend/models/`):** `students`, `student_profiles` (1-to-1 with check constraint and cascade delete), and `revoked_tokens` (persistent JWT logout invalidation).
- **Authentication & Authorization (`backend/utils/security.py`, `backend/utils/dependencies.py`, `backend/services/auth_service.py`):**
  - Argon2id password hashing (`argon2-cffi==25.1.0`)
  - HS256 JWT issuance/validation with `jti`, `sub`, `iat`, `exp` (`pyjwt==2.15.1`)
  - Persistent logout token revocation via `revoked_tokens`
  - Strict per-student authorization on `/api/students/{student_id}` (`403 Forbidden` on cross-student access)
- **API Endpoints (`backend/routers/`):**
  - `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
  - `GET /api/students/profile`, `PUT /api/students/profile`, `GET /api/students/{student_id}`
- **Streamlit UI (`frontend/`):** Registration page, Login page, Auth-aware Student Dashboard (with Phase 0 connectivity & planned roadmap), and Protected Profile Management page.
- **Automated Tests (`tests/`):** `19 passed` covering Phase 0 unit + live PostgreSQL checks, Phase 1 isolated auth/profile/authorization/logout API tests, and isolated Streamlit `AppTest` UI tests.

## Pending Features

- Phase 2: PDF upload, PyPDF extraction, LangChain text splitting, BGE embeddings, FAISS persistence, and RAG AI Tutor chat.
- Phase 3: Practice quiz generation, grading, and personalized study planner.
- Phase 4: Learning analytics (`scikit-learn`, `pandas`, `plotly`) and My Progress page.
- Phase 5: Adaptive AI Mentor combining performance metrics and self-reported student needs.

## Unresolved Blockers

- None.

## Current Configuration (Without Secrets)

- `APP_NAME`: `AI Learning Companion`
- `APP_ENV`: `development`
- `DB_HOST`: `127.0.0.1`
- `DB_PORT`: `5432`
- `DB_NAME`: `study_companion`
- `DB_USER`: `study_app`
- `OLLAMA_BASE_URL`: `http://127.0.0.1:11434`
- `OLLAMA_MODEL`: `qwen2.5:3b`
- `EMBEDDING_MODEL`: `BAAI/bge-small-en-v1.5`
- `BACKEND_URL`: `http://127.0.0.1:8000`
- `JWT_ALGORITHM`: `HS256`
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`: `60`
- `JWT_SECRET_KEY`: configured locally in `.env` (never committed or displayed)

## Exact Startup Commands

Backend:
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Tests:
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```
