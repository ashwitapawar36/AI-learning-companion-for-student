# Project Status — AI Learning Companion for Students

- **Current Phase:** Phase 3 — Document Ingestion, Retrieval-Augmented Generation (RAG) & Personalized AI Tutor (Complete & Verified)
- **Completed Phases:** Phase 0, Phase 1, Phase 2, Phase 3
- **Next Phase to Implement:** Phase 4 — Intelligent Study Planner, Personalized Learning Resources & Adaptive Practice

## Working Features

- **Phase 0 & Phase 1 Foundation:** Python 3.11.9 `.venv`, PostgreSQL 18.4 (`study_companion` via `study_app`), Ollama (`0.40.20`) with `qwen2.5:3b`, `BAAI/bge-small-en-v1.5` + `faiss-cpu`, FastAPI/Streamlit health checks, Argon2id + HS256 JWT auth, persistent logout token revocation, and strict per-student authorization.
- **Phase 2 Assessments & Personalization (`alembic` `0001_phase2`):** Extended Learning Profile with completion %, 5 subjects / 15 topics / 225 validated questions (`scripts/seed_question_bank.py`), server-graded diagnostic assessments with immutable response snapshots and concurrent submit protection, configurable Knowledge Level Analysis, rule-based recommendations, and Plotly dashboards.
- **Phase 3 Study Material Ingestion (`alembic` `0002_phase3`):** Private upload of PDF, DOCX, and TXT study materials (<= 25 MB) with extension/signature/ZIP-bomb guards, student-scoped SHA-256 deduplication, `pypdf`/`python-docx` extraction, academic text normalization, scanned-PDF OCR notice, BGE token-aware chunking (`350` target, `60` overlap, `<= 480` cap), chunk preview, reprocessing, and atomic deletion (disk + DB + FAISS + citation redaction).
- **Phase 3 Vector Store & Semantic Retrieval:** Per-student isolated `faiss.IndexIDMap2(faiss.IndexFlatIP(384))` persisted atomically with JSON metadata, PostgreSQL recovery & CLI rebuild (`scripts/rebuild_vector_index.py`), scope filtering (all/subject/topic/document(s)), follow-up contextualization, and empirically calibrated similarity gating (`RAG_MIN_SIMILARITY_THRESHOLD=0.58`).
- **Phase 3 Personalized AI Tutor & Persistent Chat:** Local Ollama `qwen2.5:3b` generation (`120 s` timeout, `BoundedSemaphore(1)`), Study Material Mode (strict RAG with `[S#]` citation validation & abstention gate) vs General AI Tutor Mode, 8 pedagogical response styles, non-PII Phase 2 profile & relevant-topic adaptation, Ollama-unavailable/timeout excerpt fallback, persistent conversations, feedback tracking, and Streamlit `My Study Materials` / `AI Tutor` / `Chat History` pages.
- **Automated Tests & Benchmark (`tests/` & `scripts/evaluate_rag.py`):** `48` total tests passing (`42` isolated unit/API/security/frontend + `6` live PostgreSQL & migration tests) plus `32`-case RAG evaluation (`96.15%` Hit Rate@5, `100%` abstention, `100%` cross-student isolation).

## Pending Features

- Phase 4: Academic goals, study availability, deterministic study plan generation & rescheduling, learning resources & RAG recommendations, adaptive practice, spaced repetition, study timer, and reminders.
- Phase 5: Proactive AI Mentor combining performance trends with self-reported student needs.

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
- `OLLAMA_TUTOR_TIMEOUT_SECONDS`: `120.0`
- `EMBEDDING_MODEL`: `BAAI/bge-small-en-v1.5`
- `RAG_CHUNK_SIZE_TOKENS`: `350` (`RAG_CHUNK_OVERLAP_TOKENS=60`)
- `RAG_MIN_SIMILARITY_THRESHOLD`: `0.58`
- `MAX_UPLOAD_SIZE_MB`: `25`
- `BACKEND_URL`: `http://127.0.0.1:8000`
- `JWT_ALGORITHM`: `HS256`
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`: `60`

## Exact Startup Commands

Backend (single worker required for per-student FAISS lock safety):
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Frontend:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Migrations & Tests:
```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m pytest tests/ -v
```
