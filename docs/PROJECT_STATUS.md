# Project Status — AI Learning Companion for Students

- **Current Phase:** Phase 2 — Student Learning Assessment and Personalization (Complete & Verified)
- **Completed Phases:** Phase 0, Phase 1, Phase 2
- **Next Phase to Implement:** Phase 3 — Document Ingestion (PyPDF + BGE + FAISS) and Grounded RAG AI Tutor

## Working Features

- **Phase 0 & Phase 1 Foundation:** Python 3.11.9 `.venv`, PostgreSQL 18.4 (`study_companion` via `study_app`), Ollama (`0.40.20`) with `qwen2.5:3b`, `BAAI/bge-small-en-v1.5` + `faiss-cpu`, FastAPI/Streamlit health checks, Argon2id + HS256 JWT auth, persistent logout token revocation, and strict per-student authorization.
- **Database Migrations (`alembic/`):** Safe, non-destructive `0001_phase2` Alembic migration supporting both existing Phase 1 databases and fresh installations (`students`, `student_profiles` extended with 8 learning fields, `revoked_tokens`, `subjects`, `topics`, `questions`, `assessment_sessions`, `assessment_responses`, `assessment_results`, `learning_recommendations`).
- **Demonstration Curriculum & Question Bank (`scripts/seed_question_bank.py`):** Idempotently seeds 5 demonstration subjects (`Python Programming`, `Database Management Systems`, `Mathematics`, `Computer Networks`, `Artificial Intelligence`), 15 topics with prerequisites, and 225 validated questions (5 per topic at Beginner, Intermediate, and Advanced).
- **Assessment Engine (`/api/assessments/*`):** Randomized non-duplicate selection, pre-submit answer concealment, atomic conditional state transition + unique constraint duplicate/concurrent submit prevention (`409 Conflict`), server-side weighted scoring, unanswered handling, and immutable response snapshots preserving historical results.
- **Personalization & Analytics (`/api/learning/*`):** Extended Learning Profile with completion %, configurable Knowledge Level Analysis (`0-39%` Beginner, `40-69%` Intermediate, `70-89%` Proficient, `90-100%` Advanced), `Provisional` vs `Established` evidence tracking, unassessed topics excluded from weaknesses, rule-based Adaptive Learning & Recommendation Engine (with optional Ollama feedback phrasing and deterministic fallback), and Plotly visualizations.
- **Automated Tests (`tests/`):** `32 passed` covering Phase 0, Phase 1, Phase 2 backend/migration/security/concurrency/analytics, Streamlit `AppTest` UI flows, and live PostgreSQL integration.

## Pending Features

- Phase 3: PDF upload, PyPDF extraction, LangChain text splitting, BGE embeddings, FAISS persistence, and grounded RAG AI Tutor chat.
- Phase 4: AI-assisted study planning & resource recommendations.
- Phase 5: Adaptive AI Mentor combining performance trends with self-reported student needs.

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
- Knowledge thresholds: Beginner `<= 39.99%`, Intermediate `<= 69.99%`, Proficient `<= 89.99%`, Advanced `>= 90%`

## Exact Startup Commands

Backend:
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Frontend:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Migrations & Seeding:
```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe scripts/seed_question_bank.py
```

Tests:
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```
