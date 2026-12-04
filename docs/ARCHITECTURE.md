# System Architecture — AI Learning Companion for Students

## 1. Overview

The **AI Learning Companion for Students** is a local-first modular application designed to support personalized learning, grounded academic doubt resolution, adaptive practice, progress tracking, and proactive mentoring.

## 2. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| **Frontend UI** | Streamlit (`frontend/app.py`, `frontend/pages/`, `frontend/components/`) | Modular registration, login, student dashboard, My Profile, Learning Profile, Take Assessment, Assessment Results, Assessment History, My Performance (Plotly), Personalized Recommendations, My Study Materials, AI Tutor, and Chat History. Communicates with FastAPI solely via HTTP REST APIs (`frontend/utils/api_client.py`). |
| **Backend API** | FastAPI + Uvicorn (`backend/main.py`, `backend/routers/`, `backend/services/`) | Single-worker (`--workers 1`) request validation, Argon2id/JWT auth, subject/topic catalog, server-side assessment engine, knowledge analytics, recommendations, private study material ingestion, FAISS retrieval, and RAG AI tutor endpoints. |
| **Configuration** | Pydantic Settings (`backend/config.py`) | Loads `.env` configuration safely (DB URL via `URL.create`, JWT settings, knowledge-level thresholds, RAG chunk/retrieval thresholds, Ollama tutor timeout & token budgets) without exposing secrets. |
| **Relational Database** | PostgreSQL + SQLAlchemy + Alembic (`backend/database.py`, `backend/models/`, `alembic/`) | Persistent storage across 19 tables (`alembic` head `0002_phase3`): Phase 1/2 student & assessment tables plus `documents`, `document_chunks`, `vector_index_metadata`, `chat_conversations`, `chat_messages`, `message_citations`, `tutor_feedback`, and `learning_interactions`. |
| **Local LLM Inference** | Ollama (`qwen2.5:3b`) | Bounded single-concurrency CPU generation for personalized AI tutor responses (`120 s` timeout) and optional short-timeout Phase 2 assessment feedback phrasing with deterministic fallback. |
| **Embeddings & Vector Search** | `BAAI/bge-small-en-v1.5` + FAISS CPU | Converts cleaned document chunks (`<= 480` BGE tokens) into 384-dimensional normalized vectors inside per-student isolated `IndexIDMap2(IndexFlatIP(384))` indexes with JSON metadata (`storage/vector_indexes/`). |
| **RAG & Ingestion Pipeline** | `pypdf`, `python-docx`, `lxml`, Custom Chunking & Citation Validator | Validates signatures/ZIP bounds, extracts & cleans PDF/DOCX/TXT text, retrieves scoped chunks, wraps untrusted content in prompt delimiters, and validates `[S#]` citations against retrieved chunks. |
| **Learning Analytics & Mentor** | Scikit-learn, Pandas, NumPy | Computes mastery trends, identifies weak topics, and feeds signals into the adaptive AI Mentor workflow. |

## 3. Data & Mentor Workflow (Planned Across Phases 1–5)

```text
Student (Streamlit UI)
   │
   ▼ HTTP / JSON
FastAPI Backend
   ├──► PostgreSQL (Profiles, Interactions, Quiz Scores, Mastery State)
   ├──► RAG Pipeline (PyPDF -> Chunks -> BGE-Small -> FAISS CPU)
   └──► Local LLM (Ollama qwen2.5:3b)
          ▲
          └── Adaptive Mentor Context (Analytics + Self-Reported Needs)
```

- **Phase 0 (Completed):** Environment setup, PostgreSQL/Ollama/BGE/FAISS verification, FastAPI health endpoints, and Streamlit connectivity dashboard.
- **Phase 1 (Completed):** `Student`, `StudentProfile`, and `RevokedToken` SQLAlchemy models, Argon2id + JWT authentication, `/api/auth/*` and `/api/students/*` endpoints with authorization, and Streamlit registration/login/dashboard/profile UI.
- **Phase 2 (Completed):** Alembic migrations (`0001_phase2`), extended Learning Profile with completion tracking, 5-subject / 15-topic / 225-question bank (`scripts/seed_question_bank.py`), server-graded diagnostic Assessment Engine with immutable response snapshots, Knowledge Level Analysis, rule-based Adaptive Learning & Recommendation Engine, and Plotly dashboard analytics.
- **Phase 3 (Current — Completed):** Alembic migration (`0002_phase3`), private PDF/DOCX/TXT ingestion (`document_parser_service.py`, `chunking_service.py`), per-student FAISS `IndexIDMap2` (`vector_store_service.py`), scope-aware semantic retrieval (`retrieval_service.py`), injection-hardened grounded AI Tutor (`rag_service.py`, `tutor_service.py`, `ollama_service.py`), citation validator & deletion redaction, persistent chat history & feedback, and Streamlit Study Materials / AI Tutor / Chat History pages. See [docs/RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) and [docs/RAG_EVALUATION.md](RAG_EVALUATION.md).
- **Phase 4 (Planned):** Intelligent study planner, personalized learning resource recommendations, adaptive practice, and spaced repetition scheduler.
- **Phase 5 (Planned):** Proactive AI Mentor combining performance signals with self-reported student needs.
