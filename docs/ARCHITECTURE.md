# System Architecture — AI Learning Companion for Students

## 1. Overview

The **AI Learning Companion for Students** is a local-first modular application designed to support personalized learning, grounded academic doubt resolution, adaptive practice, progress tracking, and proactive mentoring.

## 2. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| **Frontend UI** | Streamlit (`frontend/app.py`, `frontend/pages/`, `frontend/components/`) | Modular registration, login, student dashboard, My Profile, Learning Profile, Take Assessment, Assessment Results, Assessment History, My Performance (Plotly), and Personalized Recommendations. Communicates with FastAPI solely via HTTP REST APIs (`frontend/utils/api_client.py`). |
| **Backend API** | FastAPI + Uvicorn (`backend/main.py`, `backend/routers/`, `backend/services/`) | Request validation, Argon2id/JWT auth, subject/topic catalog, server-side assessment engine, knowledge analytics, rule-based adaptive learning, and recommendations. |
| **Configuration** | Pydantic Settings (`backend/config.py`) | Loads `.env` configuration safely (DB URL via `URL.create`, JWT settings, and configurable knowledge-level & adaptive thresholds) without exposing secrets. |
| **Relational Database** | PostgreSQL + SQLAlchemy + Alembic (`backend/database.py`, `backend/models/`, `alembic/`) | Persistent storage for `students`, `student_profiles`, `revoked_tokens`, `subjects`, `topics`, `questions`, `assessment_sessions`, `assessment_responses` (immutable snapshots), `assessment_results`, and `learning_recommendations`. |
| **Local LLM Inference** | Ollama (`qwen2.5:3b`) | Optional student-friendly assessment feedback phrasing (with short timeout & deterministic fallback) and future Phase 3+ RAG tutoring locally without paid APIs. |
| **Embeddings & Vector Search** | `BAAI/bge-small-en-v1.5` + FAISS CPU | Converts textbook/lecture chunks into 384-dimensional normalized vectors and performs fast local similarity retrieval. |
| **RAG Orchestration** | LangChain + PyPDF | Extracts text from uploaded PDFs, splits documents into chunks, retrieves relevant context from FAISS, and grounds LLM answers. |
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
- **Phase 2 (Current — Completed):** Alembic migrations, extended Learning Profile with completion tracking, 5-subject / 15-topic / 225-question bank (`scripts/seed_question_bank.py`), server-graded diagnostic Assessment Engine with immutable response snapshots, Knowledge Level Analysis, rule-based Adaptive Learning & Recommendation Engine, and Plotly dashboard analytics.
- **Phase 3 (Next):** PDF ingestion, chunking, FAISS indexing, and grounded RAG AI Tutor.
- **Phase 3:** Practice quiz generation, submission grading, and personalized study planner.
- **Phase 4:** Learning analytics dashboard (Plotly + Scikit-learn) and mastery tracking.
- **Phase 5:** Adaptive AI Mentor combining performance signals with self-reported student needs.
