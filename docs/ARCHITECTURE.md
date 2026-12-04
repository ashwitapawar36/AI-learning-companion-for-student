# System Architecture — AI Learning Companion for Students

## 1. Overview

The **AI Learning Companion for Students** is a local-first modular application designed to support personalized learning, grounded academic doubt resolution, intelligent study planning, curated & RAG-grounded learning resources, adaptive practice, spaced repetition, progress analytics, and proactive mentoring.

## 2. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| **Frontend UI** | Streamlit (`frontend/app.py`, `frontend/pages/`, `frontend/components/`) | Grouped navigation (`Learning`, `Planning`, `Performance`, `Account`) spanning Phase 1–4 pages (`Dashboard`, `AI Tutor`, `My Study Materials`, `Learning Resources`, `Adaptive Practice`, `Chat History`, `Academic Goals`, `My Study Planner`, `Revision Schedule`, `Study Timer`, `My Performance`, `Take Assessment`, `Assessment Results`, `Assessment History`, `Study Progress`, `Personalized Recommendations`, `My Profile`, `Learning Profile`). Communicates exclusively via FastAPI REST endpoints (`frontend/utils/api_client.py`). |
| **Backend API** | FastAPI + Uvicorn (`backend/main.py`, `backend/routers/`, `backend/services/`) | Single-worker (`--workers 1`) validation, Argon2id/JWT auth, subject/topic catalog, diagnostic assessments, RAG tutor & document ingestion, goals, deterministic study planner & rescheduling, learning resources & deletion scrubbing, RAG practice generation, adaptive practice, spaced repetition, server-accounted study timer, progress overview, and deduplicated reminders across `73` OpenAPI routes. |
| **Configuration** | Pydantic Settings (`backend/config.py`) | Loads `.env` safely (DB URL via `URL.create`, JWT settings, knowledge-level thresholds, RAG chunk/retrieval thresholds, Ollama timeout & token budgets, and Phase 4 validated priority weights & revision intervals) without exposing secrets. |
| **Relational Database** | PostgreSQL + SQLAlchemy + Alembic (`backend/database.py`, `backend/models/`, `alembic/`) | Persistent storage across **33 tables** (`alembic` head `0003_phase4`): 19 Phase 1–3 tables plus 14 Phase 4 tables (`academic_goals`, `study_availability`, `study_plans`, `study_plan_activities`, `learning_resources`, `saved_resources`, `resource_recommendations`, `practice_questions`, `practice_sessions`, `practice_responses`, `revision_schedules`, `revision_history`, `study_sessions`, `study_reminders`). |
| **Local LLM Inference** | Ollama (`qwen2.5:3b`) | Bounded single-concurrency CPU generation (`BoundedSemaphore(1)`) for personalized AI tutor responses, optional RAG practice question candidates, and optional plan summaries/assessment feedback with deterministic fallbacks. |
| **Embeddings & Vector Search** | `BAAI/bge-small-en-v1.5` + FAISS CPU | Converts cleaned document chunks (`<= 480` BGE tokens) into 384-dimensional normalized vectors inside per-student isolated `IndexIDMap2(IndexFlatIP(384))` indexes (`storage/vector_indexes/`) powering both AI Tutor RAG and personalized resource recommendations. |
| **RAG & Ingestion Pipeline** | `pypdf`, `python-docx`, `lxml`, Custom Chunking & Citation Validator | Validates signatures/ZIP bounds, extracts & cleans PDF/DOCX/TXT text, retrieves scoped chunks, wraps untrusted content in prompt delimiters, validates `[S#]` citations, and scrubs Phase 4 links when source documents are deleted. |
| **Planner, Practice & Analytics** | Python Services + Scikit-learn, Pandas, NumPy, Plotly | Deterministic weighted topic prioritization (`35/25/15/15/10`), topological ordering with cycle safety, cross-plan daily budget enforcement, version-checked non-destructive rescheduling, spaced repetition (`1,3,7,14,30`), and study telemetry. |

## 3. Data & Mentor Workflow (Phases 1–5)

```text
Student (Streamlit UI)
   │
   ▼ HTTP / JSON
FastAPI Backend (--workers 1)
   ├──► PostgreSQL (33 tables: Profiles, Assessments, Docs, Goals, Plans, Practice, Revisions, Sessions)
   ├──► RAG Pipeline (PyPDF/DOCX/TXT -> Chunks -> BGE-Small -> FAISS CPU)
   ├──► Deterministic Engine (Topic Priority, Planner, Rescheduler, Spaced Repetition, Progress)
   └──► Local LLM (Ollama qwen2.5:3b, BoundedSemaphore(1) with deterministic fallbacks)
```

- **Phase 0 (Completed):** Environment setup, PostgreSQL/Ollama/BGE/FAISS verification, FastAPI health endpoints, and Streamlit connectivity dashboard.
- **Phase 1 (Completed):** `Student`, `StudentProfile`, and `RevokedToken` SQLAlchemy models, Argon2id + JWT authentication, `/api/auth/*` and `/api/students/*` endpoints with authorization, and Streamlit registration/login/dashboard/profile UI.
- **Phase 2 (Completed):** Alembic migrations (`0001_phase2`), extended Learning Profile with completion tracking, 5-subject / 15-topic / 225-question bank (`scripts/seed_question_bank.py`), server-graded diagnostic Assessment Engine with immutable response snapshots, Knowledge Level Analysis, rule-based Adaptive Learning & Recommendation Engine, and Plotly dashboard analytics.
- **Phase 3 (Completed):** Alembic migration (`0002_phase3`), private PDF/DOCX/TXT ingestion (`document_parser_service.py`, `chunking_service.py`), per-student FAISS `IndexIDMap2` (`vector_store_service.py`), scope-aware semantic retrieval (`retrieval_service.py`), injection-hardened grounded AI Tutor (`rag_service.py`, `tutor_service.py`, `ollama_service.py`), citation validator & deletion redaction, persistent chat history & feedback, and Streamlit Study Materials / AI Tutor / Chat History pages. See [docs/RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) and [docs/RAG_EVALUATION.md](RAG_EVALUATION.md).
- **Phase 4 (Current — Implemented & Verified):** Alembic migration (`0003_phase4`), Academic Goals, Study Availability, Topic Prioritization, Deterministic Daily/Weekly/Custom/Exam/Revision Planner, Non-Destructive Adaptive Rescheduling, Curated & RAG Learning Resources + Document-Deletion Scrubbing, RAG Practice Question Generation (isolated from validated `questions` bank) + Adaptive Practice Sessions, Spaced Repetition Revision Scheduler, Server-Accounted Study Timer & Manual Logs, Progress Analytics, Deduplicated In-App Reminders, and 7 new Streamlit pages. See [docs/STUDY_PLANNER_ARCHITECTURE.md](STUDY_PLANNER_ARCHITECTURE.md) and [docs/STUDY_PLANNER_EVALUATION.md](STUDY_PLANNER_EVALUATION.md).
- **Phase 5 (Planned):** Proactive AI Mentor combining performance signals with self-reported student needs.
