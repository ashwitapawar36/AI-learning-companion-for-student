# System Architecture — AI Learning Companion for Students

## 1. Overview

The **AI Learning Companion for Students** is a local-first modular application designed to support personalized learning, grounded academic doubt resolution, adaptive practice, progress tracking, and proactive mentoring.

## 2. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| **Frontend UI** | Streamlit (`frontend/app.py`, `frontend/pages/`, `frontend/components/`) | Modular registration, login, authenticated student dashboard, profile management, and Phase 0 connectivity checks. Communicates with the backend solely via HTTP REST APIs (`frontend/utils/api_client.py`). |
| **Backend API** | FastAPI + Uvicorn (`backend/main.py`, `backend/routers/`, `backend/services/`) | Request validation, Argon2id password hashing, JWT authentication & token revocation, per-student authorization, health monitoring, and database persistence. |
| **Configuration** | Pydantic Settings (`backend/config.py`) | Loads `.env` configuration safely (database URL via `URL.create` and JWT settings) without exposing secrets. |
| **Relational Database** | PostgreSQL + SQLAlchemy + Psycopg 3 (`backend/database.py`, `backend/models/`) | Persistent storage for `students`, `student_profiles`, and `revoked_tokens`, with future tables for sessions, quizzes, and mastery metrics. |
| **Local LLM Inference** | Ollama (`qwen2.5:3b`) | Generates tailored explanations, hints, quiz feedback, and mentor guidance locally without external paid APIs. |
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
- **Phase 1 (Current — Completed):** `Student`, `StudentProfile`, and `RevokedToken` SQLAlchemy models, Argon2id + JWT authentication, `/api/auth/*` and `/api/students/*` endpoints with authorization, and Streamlit registration/login/dashboard/profile UI.
- **Phase 2 (Next):** PDF ingestion, chunking, FAISS indexing, and grounded RAG AI Tutor.
- **Phase 3:** Practice quiz generation, submission grading, and personalized study planner.
- **Phase 4:** Learning analytics dashboard (Plotly + Scikit-learn) and mastery tracking.
- **Phase 5:** Adaptive AI Mentor combining performance signals with self-reported student needs.
