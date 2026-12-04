# Phase 4 Architecture — Intelligent Study Planner, Learning Resources & Adaptive Practice

## 1. Overview

Phase 4 extends the local-first AI Learning Companion with goal tracking, availability-aware deterministic study scheduling, non-destructive rescheduling, curated and RAG-grounded learning resources, RAG candidate practice question generation, adaptive practice sessions, spaced repetition revision scheduling, server-accounted study timing, unified progress analytics, and deduplicated in-app study reminders.

Core planning, rescheduling, spaced repetition, progress analytics, and grading remain **100% deterministic and independent of Ollama availability**. Local LLM (`qwen2.5:3b`) inference is reserved strictly for optional plan explanation summaries and optional RAG-grounded candidate practice question generation with deterministic fallbacks.

---

## 2. Database Schema Extensions (`alembic` revision `0003_phase4`)

Phase 4 adds **14 PostgreSQL tables** (bringing the schema to **33 total tables** including `alembic_version`) via non-destructive migration `alembic/versions/0003_phase4_study_planner_resources_practice.py` (`down_revision="0002_phase3"`):

| Table | Purpose | Key Integrity Controls |
| --- | --- | --- |
| `academic_goals` | Student goals across 7 categories (`improve_subject`, `complete_topic`, `exam_prep`, `improve_score`, `revise_subject`, `learn_concept`, `complete_materials`) | Category, priority, status, `0..100` progress & target-score `CHECK` constraints; `ON DELETE CASCADE` from `students` |
| `study_availability` | Daily/weekend minutes, available weekdays, preferred sessions, session/break caps, exam dates, unavailable dates, IANA timezone | 1-to-1 `UNIQUE(student_id)`, synced bidirectionally with `student_profiles.daily_study_goal` |
| `study_plans` | Generated daily, weekly, custom, exam-prep, or revision plans | `version` integer for optimistic concurrency, `pending_reschedule_json`, `capacity_warning`, date/minute `CHECK` constraints |
| `study_plan_activities` | Ordered daily study activities linked to topics, goals, resources, or documents | `UNIQUE(plan_id, scheduled_date, slot_order)`, `is_manually_edited`, `resource_unavailable`, `rescheduled_from_date` |
| `learning_resources` | Seeded curated official resources, student document links, tutor excerpts, and custom resources | Clear provenance (`source_type`), `verification_status` (`verified`, `unverified`, `source_deleted`) |
| `saved_resources` | Student bookmarks and completion state per resource | `UNIQUE(student_id, resource_id)` |
| `resource_recommendations` | Persisted personalized resource recommendations with transparent reasons | Scoped per `student_id`, scrubbed when source documents are deleted |
| `practice_questions` | RAG-generated candidate MCQ / True-False questions (**kept separate from validated `questions` bank**) | `UNIQUE(student_id, question_hash)`, `source_citation`, `source_deleted`, `validation_status` |
| `practice_sessions` | Adaptive practice attempts storing immutable `question_snapshots` JSON | Status `in_progress | completed`, stores `recommended_next_difficulty` & `adaptation_reason` |
| `practice_responses` | Per-slot answers and deterministic grading results (created only on submit) | `UNIQUE(session_id, slot_index)` |
| `revision_schedules` | Spaced-repetition state per student-topic pair | `UNIQUE(student_id, topic_id)`, step/interval/next review date tracking |
| `revision_history` | Historical recall reviews (`Again`, `Hard`, `Good`, `Easy`) | `UNIQUE(schedule_id, completed_for_date)` blocks duplicate submissions |
| `study_sessions` | Timer-recorded (`entry_mode='timer'`) & offline (`entry_mode='manual'`) study logs | Partial-compatible single active/paused timer enforcement in service + PostgreSQL index; `was_confirmed`, `last_heartbeat_at` |
| `study_reminders` | Deduplicated in-app study, revision, goal, and daily target reminders | `UNIQUE(student_id, dedup_key)` preserves dismissed/completed status across refreshes |

---

## 3. Core Algorithms & Engineering Assumptions

### 3.1 Topic Prioritization (`backend/services/topic_priority_service.py`)

Topics are scored deterministically in `[0.0, 1.0]` using configurable weights defined in `backend/config.py` (validated to sum to `1.0`):

$$\text{Score} = 0.35 \cdot \text{KnowledgeGap} + 0.25 \cdot \text{ExamUrgency} + 0.15 \cdot \text{GoalRelevance} + 0.15 \cdot \text{RevisionUrgency} + 0.10 \cdot \text{ReportedDifficulty} + \text{ExplorationBonus}$$

1. **Unassessed Protection:** If `questions_attempted == 0`, `is_unassessed = True`, `gap_norm = 0.0`, `evidence_status = "Unassessed"`, and `exploration_bonus = 0.22`. Unassessed topics are explicitly **never marked weak**.
2. **Prerequisite Ordering & Cycle Safety:** `safe_topological_topic_order` performs Kahn's topological sort over `prerequisite_topic_ids`, skips invalid/null IDs, and deterministically breaks cyclic dependencies by `(subject_id, sequence_order, id)`.

### 3.2 Deterministic Study Planner (`backend/services/study_planner_service.py`)

- **Capacity Calculation:** `daily_budget_for_date` checks `available_days`, `unavailable_dates`, `weekday_minutes` / `weekend_minutes`, and optional `breaks_count_toward_budget`.
- **Cross-Plan Conflict Prevention:** Before allocating slots, the planner aggregates committed minutes and `(topic_id, activity_type)` keys across **all active plans** in the target date window so a second active plan never double-books or overflows a day's budget.
- **Graceful Edge Handling:** When remaining available capacity is `0`, `planned_total_minutes = 0` and an actionable `capacity_warning` is returned without crashing.

### 3.3 Non-Destructive Adaptive Rescheduling (`backend/services/rescheduling_service.py`)

- `POST /api/study-plans/{plan_id}/reschedule` computes a non-destructive diff (`pending_reschedule_json`) bound to `plan.version`.
- Completed (`status='completed'`) and manually edited (`is_manually_edited=True`) activities are **never overwritten or moved**.
- Missed or overloaded pending slots are shifted into upcoming days with free capacity after consulting cross-plan committed load.
- `PATCH /api/study-plans/{plan_id}` requires matching `expected_version` (`409 Conflict` on stale writes) and supports explicit `accept` (with optional `excluded_activity_ids`) or `reject`.

### 3.4 Personalized Learning Resources & Document Scrubbing

- Curated resources (`scripts/seed_learning_resources.py`) store 12 official documentation references across all 5 demonstration subjects.
- Student-supplied external URLs require strict `http://` or `https://` scheme + non-empty host validation (`422` for `javascript:`, `file://`, `ftp://`) and are clearly labeled `student_custom` + `unverified`.
- Semantic recommendations (`resource_recommendation_service.py`) combine topic priorities with Phase 3 scoped `retrieve_relevant_chunks(...)` results.
- Deleting any Phase 3 document or conversation automatically invokes `scrub_deleted_document_from_phase4` / `scrub_deleted_conversation_from_phase4` inside `document_service.py` / `conversation_service.py`, redacting citations/excerpts and marking dependent plan activities `resource_unavailable=True`.

### 3.5 RAG Practice Generation & Adaptive Practice Engine

- **Bank Separation:** RAG-generated items (`practice_generation_service.py`) are saved strictly in `practice_questions` (`validation_status='source_supported'`) and never inserted into the validated 225-question `questions` bank.
- **Strict Validation:** Generated JSON must include valid schema, 4 distinct non-empty MCQ options (or `True`/`False`), valid `correct_answer`, non-empty `explanation`, non-spoiling `hint`, and a citation label (`[S#]`) belonging to the actually retrieved chunks. Ollama unavailability or malformed output falls back cleanly to the validated question bank.
- **Anti-Leak & Concurrency:** `practice_sessions` snapshot questions at creation; pre-submission responses strip `correct_answer` and `explanation`; submission uses an atomic `UPDATE ... WHERE status='in_progress'` preventing duplicate/concurrent submissions (`409 Conflict`).
- **Adaptive Progression:** Scoring `>= 80%` across **two consecutive distinct** qualifying sessions promotes recommended difficulty (`Beginner -> Intermediate -> Advanced`), preventing single-session retry gaming; scoring `<= 40%` steps difficulty down with prerequisite review guidance. **Adaptive practice remains strictly separate from formal diagnostic assessment mastery.**

### 3.6 Spaced Repetition, Study Timer & Reminders

- **Spaced Repetition (`revision_service.py`):** Configured intervals `1, 3, 7, 14, 30` days (`Again` -> step 0, `Hard` -> step `-1`, `Good` -> step `+1`, `Easy` -> step `+2`), timezone-aware overdue computation, daily queue cap (`daily_revision_limit=5`), and `409 Conflict` same-cycle duplicate prevention.
- **Study Timer (`study_session_service.py`):** Distinguishes `entry_mode='timer'` (start/pause/resume/heartbeat/complete) from `entry_mode='manual'`, blocks multiple active/paused timers (`409 Conflict`), and marks stale inactive timers (`>= 4h` without heartbeat) `abandoned` without crediting idle wall-clock hours. Time studied is reported clearly as effort, never fabricated as topic mastery.
- **Reminders (`reminder_service.py`):** Synchronizes active reminders across study activities, due revisions, approaching goals, and daily study shortfalls via `UNIQUE(student_id, dedup_key)` so dismissed/completed items do not reappear on refresh, accompanied by an explicit notice that alerts are in-app only when active.
