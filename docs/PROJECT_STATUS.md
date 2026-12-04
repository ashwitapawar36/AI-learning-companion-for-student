# Project Status — AI Learning Companion for Students

- **Current Phase:** Phase 4 — Intelligent Study Planner, Personalized Learning Resources & Adaptive Practice (Implemented & Verified; awaiting final merge approval)
- **Active Branch:** `feature/phase-4-intelligent-study-planner` (WIP checkpoint `8a8fb73` pushed to GitHub; Phase 4 documentation added cleanly locally)
- **Completed Phases:** Phase 0, Phase 1, Phase 2, Phase 3, Phase 4
- **Next Phase:** Phase 5 — Proactive AI Mentor (not started)

## Working Features

- **Phase 0 & Phase 1 Foundation:** Python 3.11.9 `.venv`, PostgreSQL 18.4 (`study_companion` via `study_app`), Ollama with `qwen2.5:3b`, `BAAI/bge-small-en-v1.5` + `faiss-cpu`, FastAPI/Streamlit health checks, Argon2id + HS256 JWT auth, persistent logout token revocation, and strict per-student authorization.
- **Phase 2 Assessments & Personalization (`alembic` `0001_phase2`):** Extended Learning Profile with completion %, 5 subjects / 15 topics / 225 validated questions (`scripts/seed_question_bank.py`), server-graded diagnostic assessments with immutable response snapshots and concurrent submit protection, configurable Knowledge Level Analysis, rule-based recommendations, and Plotly dashboards.
- **Phase 3 Study Material Ingestion, FAISS & RAG Tutor (`alembic` `0002_phase3`):** Private PDF/DOCX/TXT ingestion (<= 25 MB), ZIP-bomb & file-signature guards, SHA-256 deduplication, BGE token-aware chunking (`350` target, `<= 480`), per-student isolated `IndexIDMap2(IndexFlatIP(384))`, scope-aware retrieval (`RAG_MIN_SIMILARITY_THRESHOLD=0.58`), local Ollama `qwen2.5:3b` grounded AI Tutor with `[S#]` citation validation & abstention, persistent conversations, and feedback tracking.
- **Phase 4 Intelligent Study Planner, Resources, Practice & Revision (`alembic` `0003_phase4`, `33` tables total):**
  - Academic Goals across 7 categories with deterministic category-aware progress calculation.
  - Study Availability bidirectionally synced with `student_profiles.daily_study_goal` and IANA timezones.
  - Explainable Topic Prioritization (`0.35/0.25/0.15/0.15/0.10` weights) keeping unassessed topics cleanly labeled `"Unassessed"` (never marked weak) plus cycle-safe topological ordering.
  - Deterministic Daily/Weekly/Custom/Exam-Prep/Revision Study Planner honoring daily budgets and cross-plan active commitments without overlap.
  - Version-checked Non-Destructive Adaptive Rescheduling preserving completed and manually edited tasks.
  - 12 seeded official learning resources (`scripts/seed_learning_resources.py`), safe `http(s)` custom resource links, semantic RAG recommendations, and automatic Phase 4 link/citation scrubbing upon Phase 3 document/conversation deletion.
  - RAG Practice Question Generator strictly separated from the validated `questions` bank (`practice_questions`) with bank fallback, plus Adaptive Practice Sessions with pre-submit answer concealment, duplicate-submit `409` protection, `>=80%` x2 / `<=40%` difficulty adjustment, and incorrect-item retry.
  - Spaced Repetition Revision Scheduler (`1, 3, 7, 14, 30` days), daily cap (`5`), overdue detection, and same-cycle `409` duplicate protection.
  - Server-accounted Study Timer (`409` concurrent lock, pause/resume/heartbeat/complete, abandonment protection without crediting idle wall-clock hours), manual study logging, unified progress overview, deduplicated in-app reminders, and 7 new Streamlit pages under grouped navigation.
- **Automated Tests & Benchmarks (`tests/` & `scripts/evaluate_study_planner.py`):** `67` automated tests passing (`0` failures, `0` skipped, including `8` live PostgreSQL & isolated PG schema constraint tests), plus `22/22` (`100.0%`) study planner evaluation scenarios passing (`mean 38.15 ms` plan generation latency).

## Pending Features

- **Phase 5:** Proactive AI Mentor combining performance trends, planner/practice adherence, and self-reported student needs.

## Unresolved Blockers

- None.

## Current Configuration (Without Secrets)

- `APP_NAME`: `AI Learning Companion`
- `APP_ENV`: `development`
- `DB_HOST`: `127.0.0.1` (`DB_PORT=5432`, `DB_NAME=study_companion`, `DB_USER=study_app`)
- `OLLAMA_BASE_URL`: `http://127.0.0.1:11434` (`OLLAMA_MODEL=qwen2.5:3b`, `OLLAMA_TUTOR_TIMEOUT_SECONDS=120`)
- `EMBEDDING_MODEL`: `BAAI/bge-small-en-v1.5` (`RAG_CHUNK_SIZE_TOKENS=350`, `RAG_MIN_SIMILARITY_THRESHOLD=0.58`)
- `BACKEND_URL`: `http://127.0.0.1:8000` (`JWT_ALGORITHM=HS256`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`)
- `DEFAULT_STUDY_PLAN_DAYS`: `7` (`MAX_STUDY_PLAN_DAYS=30`, `DEFAULT_STUDY_SESSION_MINUTES=25`, `DEFAULT_BREAK_MINUTES=5`)
- `PRIORITY_*_WEIGHT`: `0.35` gap / `0.25` exam / `0.15` goal / `0.15` revision / `0.10` difficulty
- `REVISION_INTERVALS_DAYS`: `1,3,7,14,30` (`DAILY_REVISION_LIMIT=5`)
- `STUDY_SESSION_ABANDONMENT_HOURS`: `4` (`STUDY_SESSION_HEARTBEAT_GRACE_MINUTES=20`)

## Exact Startup Commands

Backend (single worker required for per-student FAISS lock safety):
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Frontend:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Migrations, Seeding & Verification:
```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe scripts/seed_learning_resources.py
.venv\Scripts\python.exe -m pytest tests/ -v
.venv\Scripts\python.exe scripts/evaluate_study_planner.py
```
