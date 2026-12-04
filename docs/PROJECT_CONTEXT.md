# Project Context — AI Learning Companion for Students

## 1. Project Objectives

1. Provide personalized academic explanations tailored to students' understanding and learning pace.
2. Resolve academic doubts using LLMs and Retrieval-Augmented Generation (RAG) grounded in textbooks, lecture notes, and study materials.
3. Recommend suitable learning resources, practice questions, and personalized study plans.
4. Track student performance, identify strengths and weaknesses, and provide constructive feedback.
5. Develop a prototype intelligent AI mentor that anticipates learning difficulties and adapts its teaching approach using student performance and self-reported learning needs.

## 2. Fixed Technology Stack

- **Language:** Python 3.11
- **Backend:** FastAPI + Uvicorn
- **Frontend:** Streamlit
- **Database:** PostgreSQL + SQLAlchemy + Psycopg 3
- **Configuration & Validation:** Pydantic + Pydantic Settings + python-dotenv
- **Local LLM Inference:** Ollama (`qwen2.5:3b`)
- **Embeddings & Vector Search:** `BAAI/bge-small-en-v1.5` (Sentence Transformers) + FAISS CPU
- **RAG Orchestration & Document Parsing:** LangChain + PyPDF
- **Analytics & Visualization:** Scikit-learn, Pandas, NumPy, Plotly
- **Testing & Version Control:** Pytest, Git, GitHub

## 3. Intended System Architecture

A local-first client-server architecture:
- **Streamlit (`frontend/app.py`)** provides the student workspace and communicates strictly over HTTP with FastAPI.
- **FastAPI (`backend/main.py`)** coordinates PostgreSQL persistence, document ingestion, FAISS retrieval, Ollama LLM calls, and analytics/mentor logic.
- **PostgreSQL (`study_companion`)** persists student profiles, session history, quiz outcomes, and mastery metrics.
- **FAISS CPU (`data/vector_store/`)** stores normalized 384-d embeddings from `BAAI/bge-small-en-v1.5` for fast semantic search.
- **Ollama (`http://127.0.0.1:11434`)** serves `qwen2.5:3b` locally without paid APIs.

## 4. Five-Hour Phase-Wise Roadmap

- **Phase 0 (35 min):** Environment setup, system software verification, `.venv`, dependency installation, PostgreSQL/Ollama/BGE/FAISS checks, FastAPI + Streamlit health foundation, documentation, and initial GitHub push.
- **Phase 1:** Core PostgreSQL schema (students, subjects/topics, study sessions, quiz attempts, interactions), Pydantic schemas, and CRUD APIs + Streamlit onboarding/profile flow.
- **Phase 2:** Document upload, PyPDF extraction, LangChain text splitting, BGE embeddings, FAISS persistence, and grounded RAG AI Tutor chat.
- **Phase 3:** Practice quiz generation, automated grading/feedback, resource recommendations, and personalized study planner.
- **Phase 4:** Learning analytics pipeline (Pandas, Scikit-learn, Plotly) and EdNet KT1 / ASSISTments 2017 benchmark/demo insights + My Progress dashboard.
- **Phase 5:** Prototype adaptive AI Mentor combining performance trends with self-reported student needs, plus end-to-end polish and demo readiness.

## 5. Key Architectural Decisions

- **Local-only execution:** Cloud deployment, Docker, Redis, Kubernetes, and paid APIs are intentionally excluded to maximize simplicity, privacy, and 5-hour delivery reliability.
- **CPU-only PyTorch & FAISS:** Target laptop uses Intel integrated graphics (no discrete NVIDIA GPU), so CPU wheels avoid multi-GB CUDA downloads and driver issues.
- **Dedicated DB application role:** Application connects as `study_app` rather than `postgres` superuser; URL built safely via `sqlalchemy.engine.URL.create`.
- **Direct `.venv\Scripts\python.exe` invocation:** Avoids Windows PowerShell execution-policy friction for beginners.

## 6. Dataset References (For Later Phases)

- **EdNet KT1**
- **ASSISTments 2017**
- **Self-created academic knowledge base** (textbooks/notes in `data/knowledge_base/` and `data/uploads/`)

## 7. MVP Limitations

- Local single-user/small-cohort demonstration scope (no cloud multi-tenant scaling or production auth).
- CPU inference latency with `qwen2.5:3b` (~16 GB system RAM).
- External benchmark datasets are deferred until analytics/evaluation phases.
