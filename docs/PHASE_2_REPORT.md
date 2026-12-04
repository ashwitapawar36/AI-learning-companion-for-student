# Phase 2 Report — Student Learning Assessment and Personalization

## 1. Phase 2 Objectives

Develop a complete, persistent, secure Student Learning Assessment and Personalization Module on top of the verified Phase 0 and Phase 1 foundation—measuring actual subject/topic knowledge through diagnostic assessments, distinguishing self-assessed vs. assessment-derived knowledge, and generating deterministic adaptive learning recommendations without breaking existing authentication or database records.

## 2. Completed Functionality

- **Module 2.1 — Enhanced Student Learning Profile:** Extended `StudentProfile` (`student_profiles`) with `subjects_studied`, `learning_objectives`, `preferred_learning_language`, `self_assessed_knowledge_level`, `difficult_subjects`, `difficult_topics`, `preferred_learning_pace`, and `academic_goals`. Added `GET`/`PUT /api/learning/profile` with transparent 10-checkpoint profile completion percentage calculation while preserving `/api/students/profile`.
- **Module 2.2 — Subject and Topic Management:** Implemented `Subject` and `Topic` models with prerequisite topic references, difficulty levels, active flags, and `GET /api/subjects` + `GET /api/subjects/{subject_id}/topics`.
- **Module 2.3 — Question Bank:** Implemented `Question` model with 4 distinct options, `A`–`D` check constraint, explanation, difficulty level, positive marks, `source_type` (`seeded` / future `ai_generated`), and SHA-256 `question_hash` deduplication. Built idempotent `scripts/seed_question_bank.py` with 5 demonstration subjects, 15 topics, and **225 validated questions** (5 per topic at Beginner, Intermediate, and Advanced).
- **Module 2.4 — Student Assessment Engine:** Implemented `POST /api/assessments/start`, `GET /api/assessments/{assessment_id}`, `POST /api/assessments/{assessment_id}/submit`, `GET /api/assessments/history`, and `GET /api/assessments/{assessment_id}/results` with randomized non-duplicate sampling, graceful short-pool notices, pre-submit answer concealment, unanswered question handling, atomic conditional `UPDATE` + `IntegrityError` duplicate/concurrent submit prevention (`409 Conflict`), and immutable question/option/explanation snapshots in `assessment_responses`.
- **Module 2.5 — Knowledge Level Analysis:** Implemented overall, subject-wise, topic-wise, difficulty-wise, and chronological trend analytics (`GET /api/learning/performance`, `/subjects`, `/topics`) without penalizing unassessed topics.
- **Module 2.6 — Adaptive Learning Logic:** Implemented configurable threshold classification (`0-39%` Beginner, `40-69%` Intermediate, `70-89%` Proficient, `90-100%` Advanced), `Insufficient` / `Provisional` / `Established` evidence tracking, and pace/goal-aware adaptive rules.
- **Module 2.7 — Personalized Recommendation Engine:** Implemented deterministic, deduplicated persisted `LearningRecommendation` generation (`GET /api/learning/recommendations`) across all required categories (`topic_to_revise`, `next_topic`, `practice_questions`, `difficulty_adjustment`, `learning_sequence`, `study_duration`, `priority_area`, `next_assessment`), plus optional non-blocking Ollama (`qwen2.5:3b`) feedback phrasing with automatic deterministic fallback.
- **Module 2.8 — Enhanced Streamlit Dashboard & Pages:** Implemented `Learning Profile`, `Take Assessment` (progress bar + pre-submit confirmation), `Assessment Results`, `Assessment History`, `My Performance` (Plotly charts), `Personalized Recommendations`, and enhanced `Dashboard` with meaningful empty states.

## 3. System Architecture & Database Changes

- **Local Pre-Migration Backup:** Created via `pg_dump.exe` (`PG_DUMP_RC: 0`, `7740` bytes) outside the repository before running migrations.
- **Alembic Integration:** Added `alembic==1.20.1` (`Mako==1.4.3`), `alembic.ini`, `alembic/env.py`, and `0001_phase2` (`alembic/versions/0001_phase2_learning_and_assessment.py`). Updated `backend/database.py` `init_db()` to skip `Base.metadata.create_all` when `alembic_version` exists, avoiding conflicts.
- **PostgreSQL Schema (`study_companion`):** Verified 11 tables (`alembic_version`, `students`, `student_profiles`, `revoked_tokens`, `subjects`, `topics`, `questions`, `assessment_sessions`, `assessment_responses`, `assessment_results`, `learning_recommendations`) with all 8 new `student_profiles` columns added non-destructively.

## 4. Question Bank Statistics

| Subject (Demo) | Topics | Beginner Qs | Intermediate Qs | Advanced Qs | Total Qs |
| --- | --- | --- | --- | --- | --- |
| Python Programming | 3 | 15 | 15 | 15 | 45 |
| Database Management Systems | 3 | 15 | 15 | 15 | 45 |
| Mathematics | 3 | 15 | 15 | 15 | 45 |
| Computer Networks | 3 | 15 | 15 | 15 | 45 |
| Artificial Intelligence | 3 | 15 | 15 | 15 | 45 |
| **Total** | **15** | **75** | **75** | **75** | **225** |

## 5. Assessment, Knowledge Classification, Adaptive & Recommendation Algorithms

- **Question Selection:** Filters active questions by `subject_id`, optional `topic_id`, and `difficulty_level` (or all difficulties when `Mixed`), samples `min(requested, available)` via `random.SystemRandom().sample`, and returns an explanatory notice if fewer questions exist than requested.
- **Scoring & Snapshot Preservation:** Server checks each assigned question against `Question.correct_option`, awards `Question.marks` (`Beginner=1`, `Intermediate=2`, `Advanced=3`), marks unanswered items as `selected_option=None, is_correct=False, marks_awarded=0`, and persists full question/option/explanation snapshots in `assessment_responses` and `assessment_results`.
- **Configurable Knowledge Thresholds (`backend/config.py`):**
  - `0–39.99%` → `Beginner`
  - `40–69.99%` → `Intermediate`
  - `70–89.99%` → `Proficient`
  - `90–100%` → `Advanced`
- **Adaptive & Recommendation Rules:**
  - Zero assessments → `Beginner` (or `Intermediate` only for high self-assessed + fast pace) + diagnostic `next_assessment` recommendation.
  - Weak topics (`< 60%`) → `topic_to_revise` (referencing prerequisite topics if defined) + `practice_questions` at `Beginner`.
  - Revision topics (`60–74.99%`) → `topic_to_revise` consolidation at `Intermediate`.
  - Unassessed next topic with satisfied prerequisites → `next_topic` + `learning_sequence` + `difficulty_adjustment` + `study_duration` calibrated to `daily_study_goal` and `preferred_learning_pace`.
  - Active recommendations are replaced atomically per student (`DELETE` + `INSERT`) to prevent duplicates or stale entries.

## 6. Setup & Verification Summary

- **Pytest Suite (`.venv\Scripts\python.exe -m pytest tests/ -v`):** **`32 passed in 19.44s`** (4 PostgreSQL integration tests, 6 Phase 0 tests, 10 Phase 1 backend/frontend tests, 12 Phase 2 backend/migration/concurrency/security/frontend tests).
- **Dependency Check (`.venv\Scripts\python.exe -m pip check`):** `No broken requirements found.`
- **Diagnostics (`.\scripts\check_environment.ps1`):** All checks passed (Git, Python `3.11.9`, 25 imports, PostgreSQL `SELECT 1`, Ollama `qwen2.5:3b`, `BAAI/bge-small-en-v1.5` + FAISS, ports `5432`/`11434`/`8000`/`8501`).
- **Live End-to-End Workflow (`127.0.0.1:8000` & `127.0.0.1:8501`):** Verified Registration (`201`) → Login (`200`) → Learning Profile (`200`, `60%`) → Subjects/Topics (`200`, 5/3) → Start Assessment (`201`, 5 Qs) → Submit (`200`, `60.0%`, `Intermediate`, deterministic fallback) → Results (`200`, 5 reviews) → Performance (`200`, avg `60.0%`) → Recommendations (`200`, 5 recs) → Dashboard/History (`200`) → Logout (`200`, post-logout access `401`).

## 7. Security Verification

- All `/api/subjects*`, `/api/assessments*`, and `/api/learning*` endpoints require a valid non-revoked Bearer JWT.
- Cross-student access to `/api/assessments/{id}`, `/submit`, and `/results` returns `403 Forbidden`.
- Answer keys and explanations are excluded from `start` and `GET /api/assessments/{id}` payloads.
- Concurrent duplicate submissions return `409 Conflict` via atomic conditional `UPDATE` and DB unique constraint enforcement.
- `.env` and PostgreSQL backups remain excluded from Git.

## 8. Known Limitations & Future Improvements

- Optional Ollama feedback phrasing on CPU took longer than the `4.0s` timeout during cold model load and fell back gracefully to deterministic feedback (`feedback_source="deterministic"`).
- Desktop browser screenshot inspection was not executed directly; Streamlit pages and state transitions were verified via HTTP `200` and Streamlit `AppTest`.
- **Phase 3 Readiness:** Ready for PDF ingestion, FAISS vector indexing, and grounded RAG AI Tutor integration using the student's stored learning profile and measured knowledge levels.
