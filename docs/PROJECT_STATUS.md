# Project Status — AI Learning Companion for Students

- **Current Phase:** Phase 0 — Environment Setup and Project Initialization (Verification Complete)
- **Completed Phases:** Phase 0 (awaiting final Phase 1 approval)
- **Next Phase to Implement:** Phase 1 — Database Schema, Student Profiles, and Core CRUD APIs

## Working Features

- Python 3.11.9 virtual environment (`.venv`) with verified dependencies (`pip check` clean).
- PostgreSQL 18.4 connectivity via dedicated `study_app` user to `study_companion` database.
- Local Ollama (`0.40.20`) running `qwen2.5:3b` on `http://127.0.0.1:11434`.
- Local `BAAI/bge-small-en-v1.5` CPU embeddings (384-d) + `faiss-cpu` similarity search.
- FastAPI backend (`backend/main.py`) with `GET /`, `GET /health`, `GET /health/database`, and OpenAPI `/docs`.
- Streamlit frontend (`frontend/app.py`) on `http://127.0.0.1:8501` with live backend and database status cards plus planned-feature navigation placeholders.
- Diagnostic and startup scripts in `scripts/`, unit and integration tests in `tests/`.

## Pending Features

- Phase 1: Student/course/session/quiz SQLAlchemy models and core APIs + Streamlit onboarding.
- Phase 2: PDF ingestion, chunking, FAISS persistence, and RAG AI Tutor.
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
