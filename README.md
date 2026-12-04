# AI Learning Companion for Students

A local-first AI-powered learning companion designed to help undergraduate students learn more effectively through personalized explanations, textbook-grounded RAG Q&A, intelligent study planning, curated & semantic learning resources, adaptive practice, spaced repetition, and progress analytics.

## Project Objectives

1. **Personalized Explanations:** Adapt academic explanations to each student's level of understanding and learning pace.
2. **Grounded Doubt Resolution (RAG):** Answer study questions using local LLMs grounded in uploaded textbooks, lecture notes, and study materials.
3. **Practice & Study Planning:** Recommend learning resources, generate RAG practice questions, and build availability-aware study plans with spaced repetition.
4. **Performance Tracking:** Track quiz outcomes, adaptive practice, goals, and study timer sessions, highlight strengths and weaknesses, and provide actionable feedback.
5. **Adaptive AI Mentor (Prototype):** Anticipate learning difficulties and adapt teaching strategies using student performance and self-reported needs.

## Technology Stack

| Layer | Technology |
| --- | --- |
| **Language** | Python 3.11 |
| **Backend API** | FastAPI + Uvicorn |
| **Frontend UI** | Streamlit |
| **Database** | PostgreSQL + SQLAlchemy + Psycopg 3 + Alembic |
| **Config & Validation** | Pydantic + Pydantic Settings + python-dotenv |
| **Local LLM** | Ollama (`qwen2.5:3b`) |
| **Embeddings & Vector Search** | `BAAI/bge-small-en-v1.5` (Sentence Transformers) + FAISS CPU |
| **RAG & Document Parsing** | `pypdf`, `python-docx`, `lxml`, Custom Token-Aware Chunker |
| **Analytics & Charts** | Scikit-learn, Pandas, NumPy, Plotly |
| **Testing & VCS** | Pytest, Git, GitHub |

## System Architecture Summary

- **Streamlit Frontend (`frontend/app.py`)** serves the web interface on `http://localhost:8501` (`http://127.0.0.1:8501`) with a modern SaaS layout, grouped sidebar navigation (`Overview`, `Learning`, `Planning`, `Performance`, `Account`), and communicates exclusively with FastAPI over HTTP.
- **FastAPI Backend (`backend/main.py`)** runs on `http://localhost:8000` (`http://127.0.0.1:8000`, `--workers 1`) and handles auth, assessments, document RAG, AI tutor, intelligent AI mentor, goals, deterministic study planning, learning resources, adaptive practice, spaced repetition, study timer, progress analytics, and in-app reminders.
- **PostgreSQL (`study_companion`)** stores structured data across 35 tables (`alembic` head `0004_final_mentor`) using a dedicated non-superuser role (`study_app`).
- **Ollama (`http://127.0.0.1:11434`)** runs `qwen2.5:3b` locally for private, offline-capable AI tutoring and optional practice generation/plan summaries.
- **FAISS CPU + `BAAI/bge-small-en-v1.5`** convert academic text into 384-dimensional normalized embeddings for semantic retrieval and RAG recommendations.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/RAG_ARCHITECTURE.md](docs/RAG_ARCHITECTURE.md), [docs/STUDY_PLANNER_ARCHITECTURE.md](docs/STUDY_PLANNER_ARCHITECTURE.md), and [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) for full details.

## Prerequisites (Windows)

- **Python 3.11** (`py -3.11 --version`)
- **Git** (`git --version`)
- **PostgreSQL** (16, 17, or compatible installed server such as 18) running on `127.0.0.1:5432`
- **Ollama** (`ollama --version`) running on `http://127.0.0.1:11434`

## Installation Instructions

1. **Clone the repository:**
   ```powershell
   git clone https://github.com/ashwitapawar36/AI-learning-companion-for-student.git
   cd AI-learning-companion-for-student
   ```

2. **Create and prepare the Python 3.11 virtual environment:**
   ```powershell
   py -3.11 -m venv .venv
   .venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
   ```

3. **Install project dependencies (includes CPU-only PyTorch index):**
   ```powershell
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   .venv\Scripts\python.exe -m pip check
   ```

## Environment Configuration

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Open `.env` locally and set:
   - `DB_PASSWORD` to your local `study_app` database password.
   - `JWT_SECRET_KEY` to a random string of at least 32 characters (for signing local JWT tokens).
3. Never commit `.env` or share database passwords or JWT secrets in chat, logs, or screenshots.

## Database Setup & Migrations (PostgreSQL + Alembic)

Create a dedicated non-superuser application role (`study_app`) and database (`study_companion`) using `psql` or pgAdmin:

```sql
CREATE USER study_app WITH PASSWORD 'choose_a_strong_local_password';
CREATE DATABASE study_companion OWNER study_app;
```

Do not use the `postgres` superuser in `.env`.

Apply safe schema migrations, seed the 225-question demonstration curriculum, and seed the curated learning resources:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe scripts/seed_question_bank.py
.venv\Scripts\python.exe scripts/seed_learning_resources.py
```

## Model Setup

1. **Pull the local LLM in Ollama:**
   ```powershell
   ollama pull qwen2.5:3b
   ```
2. **Embedding model (`BAAI/bge-small-en-v1.5`):**
   Downloaded automatically and cached locally by `sentence-transformers` on first load (CPU mode).

## Running the Application

## Running the Application

### Quick Start (Recommended)

Launch the environment checks, Ollama readiness check, Alembic status check, FastAPI backend (`http://localhost:8000`), and Streamlit frontend (`http://localhost:8501`) together:
```powershell
.\scripts\start_app.ps1
```

Or open two separate terminals in the repository root for manual startup:

### Start the Backend (`http://localhost:8000`)

Using the helper script:
```powershell
.\scripts\start_backend.ps1
```
Or directly (single worker preserves per-student FAISS thread safety):
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Verify endpoints:
- Root: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/health`
- Database Health: `http://127.0.0.1:8000/health/database`
- Auth & Profile APIs:
  - `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
  - `GET /api/students/profile`, `PUT /api/students/profile`, `GET /api/students/{student_id}`
- Phase 2 Learning, Assessment & Personalization APIs:
  - `GET /api/learning/profile`, `PUT /api/learning/profile`
  - `GET /api/subjects`, `GET /api/subjects/{subject_id}/topics`
  - `POST /api/assessments/start`, `GET /api/assessments/history`, `GET /api/assessments/{assessment_id}`, `POST /api/assessments/{assessment_id}/submit`, `GET /api/assessments/{assessment_id}/results`
  - `GET /api/learning/performance`, `GET /api/learning/performance/subjects`, `GET /api/learning/performance/topics`
  - `GET /api/learning/recommendations`
- Phase 3 Document Ingestion, RAG & Personalized AI Tutor APIs:
  - `POST /api/documents/upload`, `GET /api/documents`, `GET /api/documents/{document_id}`, `GET /api/documents/{document_id}/status`, `GET /api/documents/{document_id}/preview`, `POST /api/documents/{document_id}/reprocess`, `DELETE /api/documents/{document_id}`
  - `GET /api/conversations`, `POST /api/conversations`, `GET /api/conversations/{conversation_id}`, `PATCH /api/conversations/{conversation_id}`, `DELETE /api/conversations/{conversation_id}`, `GET /api/conversations/{conversation_id}/messages`
  - `GET /api/tutor/status`, `GET /api/tutor/modes`, `POST /api/tutor/ask`, `POST /api/tutor/messages/{message_id}/feedback`, `GET /api/tutor/interactions/summary`
- Phase 4 & 5 Study Planner, Resources, Practice, Revision & Intelligent AI Mentor APIs:
  - `POST /api/goals`, `GET /api/goals`, `GET /api/goals/{goal_id}`, `PATCH /api/goals/{goal_id}`, `DELETE /api/goals/{goal_id}`
  - `GET /api/study/availability`, `PUT /api/study/availability`, `GET /api/study-plans/priorities`
  - `POST /api/study-plans/generate`, `GET /api/study-plans`, `GET /api/study-plans/today`, `GET /api/study-plans/{plan_id}`, `POST /api/study-plans/{plan_id}/reschedule`, `PATCH /api/study-plans/{plan_id}`, `PATCH /api/study-plans/activities/{activity_id}`, `DELETE /api/study-plans/{plan_id}`
  - `GET /api/resources`, `POST /api/resources`, `GET /api/resources/recommendations`, `GET /api/resources/saved`, `GET /api/resources/{resource_id}`, `POST /api/resources/{resource_id}/save`, `DELETE /api/resources/{resource_id}/save`, `POST /api/resources/{resource_id}/complete`
  - `POST /api/practice/generate`, `POST /api/practice/start`, `GET /api/practice/history`, `GET /api/practice/{session_id}`, `POST /api/practice/{session_id}/submit`, `GET /api/practice/{session_id}/results`
  - `POST /api/revision/schedule`, `GET /api/revision/due`, `GET /api/revision/upcoming`, `GET /api/revision/history`, `POST /api/revision/{revision_id}/complete`
  - `POST /api/study-sessions/start`, `POST /api/study-sessions/manual`, `GET /api/study-sessions/history`, `GET /api/study-sessions/summary`, `GET /api/study/progress`, `POST /api/study-sessions/{session_id}/pause|resume|heartbeat|complete`
  - `GET /api/reminders`, `PATCH /api/reminders/{reminder_id}`
  - `GET /api/mentor/overview`, `GET /api/mentor/difficulty-indicators`, `GET /api/mentor/recommendations`, `GET /api/mentor/learning-path`, `GET /api/mentor/analytics`, `POST /api/mentor/checkin`, `DELETE /api/mentor/checkin/{checkin_id}`
- Interactive API Docs: `http://localhost:8000/docs`

### Start the Frontend (`http://localhost:8501`)

Using the helper script:
```powershell
.\scripts\start_frontend.ps1
```
Or directly:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

## Diagnostics and Testing

Run the complete unified test suite across the entire application:
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

Run live PostgreSQL integration tests (requires configured `.env` and PostgreSQL):
```powershell
.venv\Scripts\python.exe -m pytest tests/test_db_integration.py -v
```

Run the RAG and Study Planner evaluation benchmarks:
```powershell
.venv\Scripts\python.exe scripts/evaluate_rag.py --with-llm
.venv\Scripts\python.exe scripts/evaluate_study_planner.py
.venv\Scripts\python.exe scripts/rebuild_vector_index.py
```

Run the full environment diagnostic script:
```powershell
.\scripts\check_environment.ps1
```

## Current Implementation Status

- **Phase 0 (Completed):** Project structure, virtual environment, dependency setup, FastAPI health endpoints (`/`, `/health`, `/health/database`), Streamlit connectivity checks, startup/diagnostic scripts, and documentation.
- **Phase 1 (Completed):** Student SQLAlchemy models (`students`, `student_profiles`, `revoked_tokens`), Argon2id password hashing, JWT authentication & persistent logout revocation, protected `/api/auth/*` and `/api/students/*` endpoints, Streamlit registration/login/dashboard/profile pages, and automated tests.
- **Phase 2 (Completed):** Alembic schema migrations (`0001_phase2`), extended Learning Profile with completion tracking, 5 demonstration subjects / 15 topics / 225 validated questions (`scripts/seed_question_bank.py`), server-graded diagnostic Assessment Engine with immutable response snapshots and concurrent submission protection, configurable Knowledge Level Analysis, rule-based Adaptive Learning & Recommendation Engine, and Plotly performance dashboards.
- **Phase 3 (Completed):** Alembic migration (`0002_phase3`), private PDF/DOCX/TXT ingestion with ZIP-bomb & file-signature checks, SHA-256 deduplication, BGE token-bounded chunking (`350` target, `<= 480`), per-student isolated FAISS `IndexIDMap2(IndexFlatIP(384))` persisted with JSON metadata, scope-aware retrieval, injection-resistant RAG Personalized AI Tutor via local Ollama `qwen2.5:3b`, persistent conversations & feedback, Streamlit `My Study Materials` / `AI Tutor` / `Chat History` pages, and RAG evaluation benchmark (`scripts/evaluate_rag.py`).
- **Phase 4 (Implemented & Verified):** Alembic migration (`0003_phase4`, 33 tables total), Academic Goals, Study Availability synced with `daily_study_goal`, Topic Prioritization (`35/25/15/15/10` weights with unassessed protection and cycle-safe prerequisite ordering), Deterministic Study Planner, Non-Destructive Version-Checked Rescheduling, 12 Curated Resources + Custom/RAG Recommendations + Deletion Scrubbing, RAG Candidate Practice Generation (separate from `questions` bank) + Adaptive Practice Engine, Spaced Repetition Scheduler (`1, 3, 7, 14, 30` days), Server-Accounted Study Timer & Manual Logs, Progress Analytics, Deduplicated In-App Reminders, 7 new Streamlit pages with grouped sidebar navigation, and 22-scenario planner evaluation (`scripts/evaluate_study_planner.py`).
- **Phase 5 & Final Integration (Completed):** Alembic migration (`0004_final_mentor`, 35 tables total), Intelligent AI Mentor (`student_checkins`, `mentor_recommendations`, early difficulty detection, 7 adaptive teaching strategies integrated directly into the AI Tutor, topological personalized learning path, proactive deduplicated recommendations, optional check-in with deletion, and learning analytics), unified modern SaaS Streamlit UI redesign (`http://localhost:8501`), and `.\scripts\start_app.ps1` combined launcher.

## Known Limitations

- `BAAI/bge-small-en-v1.5` is English-optimized; non-English study notes have lower retrieval precision.
- Scanned image-only PDFs without embedded text layers fail cleanly with an OCR notice (OCR is not enabled).
- Local CPU LLM generation via `qwen2.5:3b` typically takes `~26–73 s` per tutor turn and `~28 s` for RAG practice generation (`120 s` timeout configured).
- Runs intentionally as a single Uvicorn worker (`--workers 1`) to preserve in-process per-student FAISS lock synchronization.
- Study reminders are in-app only when active (no background push, email, or SMS alerts when closed).
- Topic priority weights (`0.35/0.25/0.15/0.15/0.10`) and spaced repetition intervals (`1,3,7,14,30`) are configurable engineering heuristics, and RAG-generated practice questions undergo structural/citation validation rather than automated semantic grading.
