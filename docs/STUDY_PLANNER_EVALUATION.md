# Phase 4 Evaluation — Intelligent Study Planner, Resources, Practice & Revision

## 1. Automated Benchmark (`scripts/evaluate_study_planner.py`)

We built a reproducible automated benchmark (`scripts/evaluate_study_planner.py`) covering **22 isolated end-to-end deterministic scenarios** executed against an isolated temporary SQLite database covering real student state permutations, constraints, and error paths.

### Observed Summary Metrics (`eval_p4_results.json`)

| Metric | Observed Result |
| --- | --- |
| **Total Scenarios Evaluated** | `22` |
| **Scenarios Passed** | `22 / 22` (`100.0%`) |
| **Daily/Weekly Time Budget Compliance** | `100.0%` |
| **Cross-Plan Day Budget Overflows / Conflicts** | `0` |
| **Completed & Manual Task Preservation Rate** | `100.0%` |
| **Spaced Repetition Interval & Duplicate-Guard Correctness** | `100.0%` |
| **Topic Priority Scoring Latency (Scenario #1)** | `23.22 ms` |
| **Deterministic Plan Generation Latency (13 calls, DB commit included)** | Mean `38.15 ms`, Max / p95 `143.12 ms` (first cold DB write) |

### Scenario Matrix

| # | Scenario | Status | Key Observation |
| --- | --- | --- | --- |
| 1 | New / unassessed student | PASS | `3` unassessed topics tagged `"Unassessed"`, `6` exploratory activities, never marked weak (`23.22 ms`) |
| 2 | Beginner low diagnostic score | PASS | Prioritizes low-accuracy topics with `Beginner` practice & study blocks (`60 min`) |
| 3 | Intermediate mixed mastery | PASS | Weakest intermediate topic (`Decorators`, `0.140`) ranked highest |
| 4 | Advanced proficient student | PASS | Elevates `recommended_difficulty` cleanly (`Intermediate`, `Advanced`) |
| 5 | Multiple weak topics across subjects | PASS | Allocates time across both Python & DBMS (`10` activities) within daily budget |
| 6 | Tight study budget (`25m/day`, 3 days) | PASS | Strictly caps schedule at `75 min` total |
| 7 | Zero available time (`0m/day`) | PASS | Zero scheduled activities with explicit `capacity_warning` |
| 8 | Upcoming exam within 3 days | PASS | `exam_urgency` weight reaches `1.00`, prioritizes DBMS exam-prep plan |
| 9 | Conflicting high-priority goals | PASS | Balances multi-subject coverage without dropping either goal |
| 10 | Multiple concurrent active plans | PASS | `day_overflows=0` across combined active plans on the same day |
| 11 | Missed activity + Reschedule preview/accept | PASS | Completed task kept intact on original date; plan version increments `3 -> 4` |
| 12 | Availability change + Reschedule reject | PASS | Reject clears pending reschedule without altering persisted slots |
| 13 | Improved assessment score after retake | PASS | Topic priority drops automatically (`0.280 -> 0.140`) |
| 14 | Overdue spaced repetition + daily cap (`5`) | PASS | Surfaces top `5/5` overdue items cleanly, capping workload overload |
| 15 | Spaced repetition transitions + duplicate guard | PASS | `Good -> 3d`, same-day repeat `409`, `Again -> 1d` |
| 16 | Student with zero uploaded documents | PASS | Graceful fallback to `2` curated resources & validated question bank (`fallback=True`) |
| 17 | Uploaded document deletion | PASS | Deactivates & unlinks document-derived resources safely |
| 18 | Adaptive practice progression | PASS | Two distinct `>=80%` sessions promote `Beginner -> Intermediate`; `<=40%` steps back to `Beginner` |
| 19 | Manually edited activity preservation | PASS | Custom title (`"My Custom Slot"`) and duration remain untouched during reschedule |
| 20 | Cross-student `403` isolation | PASS | Second student blocked `403` on owned goals and study plans |
| 21 | Prerequisite DAG & cycle safety | PASS | Cyclic topics resolved safely without infinite loop; valid DAG preserves prerequisite precedence (`0 < 4`) |
| 22 | Study timer lock, manual log & reminders | PASS | Concurrent timer rejected `409`, `20m` timer separated from `15m` manual log, `0` duplicate reminder keys |

---

## 2. Live Local Ollama RAG Practice Generation Check

A live CPU test (`scratch/live_ollama_practice_test.py`) indexed a study note on Python Decorators via `BAAI/bge-small-en-v1.5` (`384`-dim) and invoked `generate_rag_practice_questions(..., count=2)` against local Ollama **`qwen2.5:3b`**:

- **Ollama Health:** `ollama_reachable=True`, `model_available=True` (`qwen2.5:3b`)
- **Total End-to-End Inference Latency (CPU):** `28,150.81 ms` (`~28.15 s`)
- **Bank Fallback Used:** `False`
- **Requested / Validated Count:** Requested `2` MCQs -> Generated & structurally validated **`1` MCQ** (honest observation: small 3B local model returned 1 strictly parseable valid JSON item rather than 2, illustrating why bank fallback & count handling are essential):
  - Question: `"What does the @decorator syntax in Python do?"`
  - Correct Option: `"B"` (`"It wraps a function with another function to modify its behavior."` — factually accurate and grounded in the source note)
  - Source Citation: `"[S1] Python Decorators Lecture Note (Page 1-1)"`
  - Validation Status: `"source_supported"` (stored separately from the validated demonstration question bank)

---

## 3. Known Limitations & Honest Design Boundaries

1. **Prioritization & Spaced Repetition Heuristics:** Topic priority weights (`0.35/0.25/0.15/0.15/0.10`) and spaced repetition intervals (`1, 3, 7, 14, 30` days) are transparent, configurable engineering baselines—not claimed to be empirically validated learning-science constants.
2. **RAG Practice Verification:** Structural validation checks JSON format, distinct options, answer key membership, non-spoiling hints, and citation linkage to retrieved chunks (`validation_status='source_supported'`); it does not guarantee deep factual/semantic perfection of every 3B-generated distractor.
3. **Time Studied vs Mastery:** Timer/manual minutes reflect effort and adherence, whereas topic mastery still comes strictly from evaluated assessments and practice accuracy.
4. **In-App Reminders Only:** Active reminders require an open session/page refresh; background OS notifications, emails, or SMS are not sent when closed.
5. **CPU Inference Latency:** Generating optional RAG practice items with `qwen2.5:3b` on CPU takes ~28 seconds per batch; deterministic planning/revision endpoints run in milliseconds without calling Ollama.
