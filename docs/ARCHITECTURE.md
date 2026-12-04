# System Architecture — AI Learning Companion for Students

## 1. Overview

The **AI Learning Companion for Students** is a local-first modular application designed to support personalized learning, grounded academic doubt resolution, adaptive practice, progress tracking, and proactive mentoring.

## 2. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| **Frontend UI** | Streamlit (`frontend/app.py`) | Interactive student dashboard, navigation, study material uploads, Q&A chat, quizzes, and Plotly progress charts. Communicates with the backend solely via HTTP REST APIs. |
| **Backend API** | FastAPI + Uvicorn (`backend/main.py`) | Request validation, orchestration of RAG/LLM/analytics services, health monitoring, and database persistence. |
| **Configuration** | Pydantic Settings (`backend/config.py`) | Loads `.env` configuration safely and constructs the SQLAlchemy PostgreSQL URL via `URL.create`. |
| **Relational Database** | PostgreSQL + SQLAlchemy + Psycopg 3 (`backend/database.py`) | Persistent storage for student profiles, study sessions, quiz attempts, interaction logs, and mastery metrics. |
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

- **Phase 0 (Current):** Environment setup, PostgreSQL/Ollama/BGE/FAISS verification, FastAPI health endpoints, and Streamlit connectivity dashboard.
- **Phase 1:** Core database schema, student profile & session APIs, and foundational UI wiring.
- **Phase 2:** PDF ingestion, chunking, FAISS indexing, and grounded RAG AI Tutor.
- **Phase 3:** Practice quiz generation, submission grading, and personalized study planner.
- **Phase 4:** Learning analytics dashboard (Plotly + Scikit-learn) and mastery tracking.
- **Phase 5:** Adaptive AI Mentor combining performance signals with self-reported student needs.
