# AI Learning Companion for Students

A local-first AI-powered learning companion designed to help undergraduate students learn more effectively through personalized explanations, textbook-grounded RAG Q&A, adaptive practice, progress analytics, and proactive AI mentoring.

## Project Objectives

1. **Personalized Explanations:** Adapt academic explanations to each student's level of understanding and learning pace.
2. **Grounded Doubt Resolution (RAG):** Answer study questions using local LLMs grounded in uploaded textbooks, lecture notes, and study materials.
3. **Practice & Study Planning:** Recommend learning resources, generate practice questions, and build personalized study plans.
4. **Performance Tracking:** Track quiz outcomes and study sessions, highlight strengths and weaknesses, and provide actionable feedback.
5. **Adaptive AI Mentor (Prototype):** Anticipate learning difficulties and adapt teaching strategies using student performance and self-reported needs.

## Technology Stack

| Layer | Technology |
| --- | --- |
| **Language** | Python 3.11 |
| **Backend API** | FastAPI + Uvicorn |
| **Frontend UI** | Streamlit |
| **Database** | PostgreSQL + SQLAlchemy + Psycopg 3 |
| **Config & Validation** | Pydantic + Pydantic Settings + python-dotenv |
| **Local LLM** | Ollama (`qwen2.5:3b`) |
| **Embeddings & Vector Search** | `BAAI/bge-small-en-v1.5` (Sentence Transformers) + FAISS CPU |
| **RAG & Document Parsing** | LangChain + PyPDF |
| **Analytics & Charts** | Scikit-learn, Pandas, NumPy, Plotly |
| **Testing & VCS** | Pytest, Git, GitHub |

## System Architecture Summary

- **Streamlit Frontend (`frontend/app.py`)** serves the web interface on `http://127.0.0.1:8501` and communicates exclusively with FastAPI over HTTP.
- **FastAPI Backend (`backend/main.py`)** runs on `http://127.0.0.1:8000` and handles configuration, database connectivity, and future AI/RAG/analytics endpoints.
- **PostgreSQL (`study_companion`)** stores structured application data via SQLAlchemy and Psycopg 3 using a dedicated non-superuser role (`study_app`).
- **Ollama (`http://127.0.0.1:11434`)** runs `qwen2.5:3b` locally for private, offline-capable LLM inference.
- **FAISS CPU + `BAAI/bge-small-en-v1.5`** convert academic text into 384-dimensional normalized embeddings for semantic retrieval.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) for full details.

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

Apply safe schema migrations and seed the 225-question demonstration curriculum:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe scripts/seed_question_bank.py
```

## Model Setup

1. **Pull the local LLM in Ollama:**
   ```powershell
   ollama pull qwen2.5:3b
   ```
2. **Embedding model (`BAAI/bge-small-en-v1.5`):**
   Downloaded automatically and cached locally by `sentence-transformers` on first load (CPU mode).

## Running the Application

Open two separate terminals in the repository root.

### Start the Backend (`http://127.0.0.1:8000`)

Using the helper script:
```powershell
.\scripts\start_backend.ps1
```
Or directly (works even if PowerShell script execution is restricted):
```powershell
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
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
- Interactive API Docs: `http://127.0.0.1:8000/docs`

### Start the Frontend (`http://127.0.0.1:8501`)

Using the helper script:
```powershell
.\scripts\start_frontend.ps1
```
Or directly:
```powershell
.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

## Diagnostics and Testing

Run the complete test suite (Phase 0 unit + PostgreSQL integration + isolated Phase 1 auth/profile/frontend tests):
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

Run only isolated unit and API/UI tests:
```powershell
.venv\Scripts\python.exe -m pytest tests/test_phase0.py tests/test_phase1.py tests/test_phase1_frontend.py -v
```

Run live PostgreSQL integration tests (requires configured `.env` and PostgreSQL):
```powershell
.venv\Scripts\python.exe -m pytest tests/test_db_integration.py -v
```

Run the full environment diagnostic script:
```powershell
.\scripts\check_environment.ps1
```

## Current Implementation Status

- **Phase 0 (Completed):** Project structure, virtual environment, dependency setup, FastAPI health endpoints (`/`, `/health`, `/health/database`), Streamlit connectivity checks, startup/diagnostic scripts, and documentation.
- **Phase 1 (Completed):** Student SQLAlchemy models (`students`, `student_profiles`, `revoked_tokens`), Argon2id password hashing, JWT authentication & persistent logout revocation, protected `/api/auth/*` and `/api/students/*` endpoints, Streamlit registration/login/dashboard/profile pages, and automated tests.
- **Phase 2 (Current — Completed):** Alembic schema migrations, extended Learning Profile with completion tracking, 5 demonstration subjects / 15 topics / 225 validated questions (`scripts/seed_question_bank.py`), server-graded diagnostic Assessment Engine with immutable response snapshots and concurrent submission protection, configurable Knowledge Level Analysis, rule-based Adaptive Learning & Recommendation Engine (with optional Ollama `qwen2.5:3b` feedback phrasing and deterministic fallback), Plotly performance dashboards, and 32 passing tests.
- **Phases 3–5 (Planned):** PDF RAG AI Tutor, AI Study Planner, and Adaptive AI Mentor.

## Known Limitations

- Phase 2 does not yet include PDF ingestion, FAISS document RAG retrieval, or conversational AI Tutor chat (scheduled for Phase 3+).
- Runs locally on CPU (16 GB RAM, Intel UHD Graphics), so optional Ollama feedback phrasing respects a short timeout and falls back gracefully to deterministic feedback if busy.
- External benchmark datasets (EdNet KT1, ASSISTments 2017) are not downloaded yet.
