"""Adaptive Practice Sessions with immutable snapshots, anti-leak guards, and difficulty adaptation."""

import random
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session, selectinload

from backend.models.practice import PracticeQuestion, PracticeResponse, PracticeSession
from backend.models.question import Question
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.schemas.practice import (
    PracticeHistoryItem,
    PracticeHistoryResponse,
    PracticeQuestionPublic,
    PracticeQuestionReview,
    PracticeResultResponse,
    PracticeSessionResponse,
    PracticeStartRequest,
    PracticeSubmitRequest,
)
from backend.services.performance_service import compute_student_performance

_DIFF_ORDER = ["Beginner", "Intermediate", "Advanced"]


def _step_difficulty(current: str, direction: int) -> str:
    idx = _DIFF_ORDER.index(current) if current in _DIFF_ORDER else 1
    new_idx = max(0, min(len(_DIFF_ORDER) - 1, idx + direction))
    return _DIFF_ORDER[new_idx]


def recommend_initial_practice_difficulty(
    db: Session,
    student: Student,
    subject_id: int,
    topic_id: int | None,
) -> tuple[str, str]:
    """Recommend practice difficulty using recent qualifying practice attempts or Phase 2 baseline."""
    q = db.query(PracticeSession).filter(
        PracticeSession.student_id == student.id,
        PracticeSession.subject_id == subject_id,
        PracticeSession.status == "completed",
        PracticeSession.actual_count >= 2,
    )
    if topic_id is not None:
        q = q.filter(PracticeSession.topic_id == topic_id)
    recent = q.order_by(PracticeSession.submitted_at.desc(), PracticeSession.id.desc()).limit(3).all()

    if len(recent) >= 2:
        latest_score = float(recent[0].score_percentage or 0.0)
        prev_score = float(recent[1].score_percentage or 0.0)
        latest_diff = recent[0].difficulty_level
        # Prevent gaming via retries on identical single-session memorization
        same_q_ids = (
            [s.get("question_text") for s in (recent[0].question_snapshots or [])]
            == [s.get("question_text") for s in (recent[1].question_snapshots or [])]
        )
        if latest_score >= 80.0 and prev_score >= 80.0 and not same_q_ids:
            next_d = _step_difficulty(latest_diff, +1)
            return next_d, f"Promoted to {next_d} after >=80% on 2 consecutive distinct practice sessions."
        if latest_score <= 40.0:
            next_d = _step_difficulty(latest_diff, -1)
            return next_d, f"Adjusted to {next_d} with prerequisite review suggested after scoring {latest_score:.0f}%."
        return latest_diff, f"Maintaining {latest_diff} based on steady practice performance."

    if len(recent) == 1:
        s0 = float(recent[0].score_percentage or 0.0)
        if s0 <= 40.0:
            next_d = _step_difficulty(recent[0].difficulty_level, -1)
            return next_d, f"Stepped down to {next_d} after {s0:.0f}% practice score."
        return recent[0].difficulty_level, "Continuing at current practice difficulty (need >=2 qualifying attempts to step up)."

    # Fall back to Phase 2 assessment baseline if available
    perf = compute_student_performance(db, student)
    if topic_id is not None:
        for tp in perf.get("topic_performance", []):
            if tp.get("topic_id") == topic_id and tp.get("questions_attempted", 0) > 0:
                acc = float(tp.get("accuracy_percentage", 0.0))
                if acc < 60.0:
                    return "Beginner", f"Adapted to Beginner from diagnostic topic accuracy ({acc:.0f}%)."
                if acc >= 85.0 and tp.get("evidence_strength") == "Established":
                    return "Advanced", f"Adapted to Advanced from established diagnostic mastery ({acc:.0f}%)."
                return "Intermediate", f"Adapted to Intermediate from diagnostic topic accuracy ({acc:.0f}%)."

    raw_pref = (
        student.profile.preferred_explanation_difficulty
        if student.profile and student.profile.preferred_explanation_difficulty
        else "intermediate"
    ).strip().title()
    diff = raw_pref if raw_pref in _DIFF_ORDER else "Intermediate"
    return diff, "Initialized from student learning profile preference."


def _get_owned_practice_session(
    db: Session,
    student: Student,
    session_id: int,
) -> PracticeSession:
    sess = (
        db.query(PracticeSession)
        .options(selectinload(PracticeSession.responses))
        .filter(PracticeSession.id == session_id)
        .first()
    )
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Practice session not found.")
    if sess.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this practice session.",
        )
    return sess


def _to_public_questions(snapshots: list[dict[str, Any]]) -> list[PracticeQuestionPublic]:
    return [
        PracticeQuestionPublic(
            slot_index=snap["slot_index"],
            source_kind=snap["source_kind"],
            question_type=snap["question_type"],
            topic_name=snap["topic_name"],
            difficulty_level=snap["difficulty_level"],
            question_text=snap["question_text"],
            options=snap.get("options"),
            hint=snap.get("hint"),
            validation_status=snap["validation_status"],
            source_citation=snap.get("source_citation"),
        )
        for snap in snapshots
    ]


def start_practice_session(
    db: Session,
    student: Student,
    payload: PracticeStartRequest,
) -> PracticeSessionResponse:
    """Create a PracticeSession with immutable snapshots and zero answer leakage."""
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if subj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")
    top: Topic | None = None
    if payload.topic_id is not None:
        top = db.query(Topic).filter(Topic.id == payload.topic_id).first()
        if top is None or top.subject_id != subj.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to selected subject.",
            )

    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    rec_diff, rec_note = recommend_initial_practice_difficulty(db, student, subj.id, payload.topic_id)
    chosen_diff = payload.difficulty_level or rec_diff

    snapshots: list[dict[str, Any]] = []
    if payload.retry_session_id is not None:
        prev_sess = _get_owned_practice_session(db, student, payload.retry_session_id)
        incorrect_slots = {r.slot_index for r in (prev_sess.responses or []) if r.is_correct is False}
        retry_items = [
            s for s in (prev_sess.question_snapshots or []) if s["slot_index"] in incorrect_slots
        ]
        if not retry_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No incorrect questions exist in the selected session to retry.",
            )
        for idx, snap in enumerate(retry_items[: payload.question_count]):
            cloned = dict(snap)
            cloned["slot_index"] = idx
            snapshots.append(cloned)
        chosen_diff = prev_sess.difficulty_level
        rec_note = f"Retry session targeting {len(snapshots)} previously missed item(s)."
    else:
        pool: list[dict[str, Any]] = []
        if payload.include_generated:
            gen_q = db.query(PracticeQuestion).filter(
                PracticeQuestion.student_id == student.id,
                PracticeQuestion.subject_id == subj.id,
                PracticeQuestion.is_active.is_(True),
                PracticeQuestion.source_deleted.is_(False),
                PracticeQuestion.validation_status.in_(["source_supported", "human_reviewed"]),
            )
            if payload.topic_id is not None:
                gen_q = gen_q.filter(PracticeQuestion.topic_id == payload.topic_id)
            for g in gen_q.all():
                pool.append(
                    {
                        "source_kind": "rag_generated",
                        "bank_question_id": None,
                        "practice_question_id": g.id,
                        "question_type": g.question_type,
                        "topic_name": topic_map.get(g.topic_id, "Topic"),
                        "difficulty_level": g.difficulty_level,
                        "question_text": g.question_text,
                        "options": g.options_json,
                        "correct_answer": g.correct_answer,
                        "accepted_answers": g.accepted_answers_json,
                        "hint": g.hint,
                        "explanation": g.explanation,
                        "validation_status": g.validation_status,
                        "source_citation": g.source_citation,
                        "source_deleted": g.source_deleted,
                    }
                )

        bank_q = db.query(Question).filter(
            Question.subject_id == subj.id,
            Question.is_active.is_(True),
            Question.difficulty_level == chosen_diff,
        )
        if payload.topic_id is not None:
            bank_q = bank_q.filter(Question.topic_id == payload.topic_id)
        bank_rows = bank_q.all()
        if len(bank_rows) < payload.question_count:
            # Expand cleanly across other difficulties in the same scope before giving up
            extra_q = db.query(Question).filter(
                Question.subject_id == subj.id,
                Question.is_active.is_(True),
                Question.id.notin_([b.id for b in bank_rows]) if bank_rows else True,
            )
            if payload.topic_id is not None:
                extra_q = extra_q.filter(Question.topic_id == payload.topic_id)
            bank_rows.extend(extra_q.all())

        prev_texts: set[str] = set()
        last_sess = (
            db.query(PracticeSession)
            .filter(
                PracticeSession.student_id == student.id,
                PracticeSession.subject_id == subj.id,
                PracticeSession.status == "completed",
            )
            .order_by(PracticeSession.submitted_at.desc(), PracticeSession.id.desc())
            .first()
        )
        if last_sess is not None:
            prev_texts = {s.get("question_text", "") for s in (last_sess.question_snapshots or [])}

        rng = random.Random()
        rng.shuffle(bank_rows)
        bank_rows.sort(key=lambda b: (1 if b.question_text in prev_texts else 0))
        for b in bank_rows:
            pool.append(
                {
                    "source_kind": "question_bank",
                    "bank_question_id": b.id,
                    "practice_question_id": None,
                    "question_type": "mcq",
                    "topic_name": topic_map.get(b.topic_id, "Topic"),
                    "difficulty_level": b.difficulty_level,
                    "question_text": b.question_text,
                    "options": {
                        "A": b.option_a,
                        "B": b.option_b,
                        "C": b.option_c,
                        "D": b.option_d,
                    },
                    "correct_answer": b.correct_option,
                    "accepted_answers": None,
                    "hint": f"Consider core principles of {topic_map.get(b.topic_id, 'this topic')}.",
                    "explanation": b.explanation,
                    "validation_status": "validated_bank",
                    "source_citation": "Validated Demonstration Question Bank",
                    "source_deleted": False,
                }
            )

        selected = pool[: payload.question_count]
        if not selected:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No practice questions are available for the selected subject/topic.",
            )
        for idx, item in enumerate(selected):
            item["slot_index"] = idx
            snapshots.append(item)

    sess = PracticeSession(
        student_id=student.id,
        subject_id=subj.id,
        topic_id=top.id if top else None,
        difficulty_level=chosen_diff,
        requested_count=payload.question_count,
        actual_count=len(snapshots),
        question_snapshots=snapshots,
        status="in_progress",
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return PracticeSessionResponse(
        session_id=sess.id,
        student_id=sess.student_id,
        subject_id=sess.subject_id,
        subject_name=subj.name,
        topic_id=sess.topic_id,
        topic_name=top.name if top else None,
        difficulty_level=sess.difficulty_level,
        recommended_difficulty_note=rec_note,
        requested_count=sess.requested_count,
        actual_count=sess.actual_count,
        status=sess.status,
        questions=_to_public_questions(snapshots),
        started_at=sess.started_at,
        submitted_at=sess.submitted_at,
    )


def get_practice_session(db: Session, student: Student, session_id: int) -> PracticeSessionResponse:
    sess = _get_owned_practice_session(db, student, session_id)
    subj = db.query(Subject.name).filter(Subject.id == sess.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == sess.topic_id).first() if sess.topic_id else None
    return PracticeSessionResponse(
        session_id=sess.id,
        student_id=sess.student_id,
        subject_id=sess.subject_id,
        subject_name=subj[0] if subj else None,
        topic_id=sess.topic_id,
        topic_name=top[0] if top else None,
        difficulty_level=sess.difficulty_level,
        recommended_difficulty_note=None,
        requested_count=sess.requested_count,
        actual_count=sess.actual_count,
        status=sess.status,
        questions=_to_public_questions(sess.question_snapshots or []),
        started_at=sess.started_at,
        submitted_at=sess.submitted_at,
    )


def _normalize_fill_blank(val: str | None) -> str:
    return " ".join((val or "").strip().lower().split())


def submit_practice_session(
    db: Session,
    student: Student,
    session_id: int,
    payload: PracticeSubmitRequest,
) -> PracticeResultResponse:
    """Atomically transition in_progress -> completed, grade answers, and compute next difficulty."""
    sess = _get_owned_practice_session(db, student, session_id)
    # Atomic conditional state transition prevents concurrent double submission
    claimed = db.execute(
        update(PracticeSession)
        .where(
            PracticeSession.id == sess.id,
            PracticeSession.student_id == student.id,
            PracticeSession.status == "in_progress",
        )
        .values(status="completed", submitted_at=datetime.now(timezone.utc))
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Practice session has already been submitted.",
        )

    ans_by_slot = {a.slot_index: a.student_answer for a in payload.answers}
    snapshots = list(sess.question_snapshots or [])

    correct_cnt = 0
    objective_cnt = 0
    reviews: list[PracticeQuestionReview] = []

    for snap in snapshots:
        slot = snap["slot_index"]
        raw_ans = ans_by_slot.get(slot)
        q_type = snap["question_type"]
        correct_key = snap["correct_answer"]

        if q_type in ("mcq", "true_false"):
            objective_cnt += 1
            stu_norm = (raw_ans or "").strip().upper()
            is_corr = bool(stu_norm and stu_norm == str(correct_key).strip().upper())
            if is_corr:
                correct_cnt += 1
            grading_mode = "deterministic"
        elif q_type == "fill_blank":
            objective_cnt += 1
            accepted = {_normalize_fill_blank(correct_key)}
            for alt in (snap.get("accepted_answers") or []):
                accepted.add(_normalize_fill_blank(alt))
            is_corr = _normalize_fill_blank(raw_ans) in accepted
            if is_corr:
                correct_cnt += 1
            grading_mode = "deterministic"
        else:
            is_corr = None
            grading_mode = "self_check"

        db.add(
            PracticeResponse(
                session_id=sess.id,
                slot_index=slot,
                source_kind=snap["source_kind"],
                bank_question_id=snap.get("bank_question_id"),
                practice_question_id=snap.get("practice_question_id"),
                student_answer=raw_ans,
                is_correct=is_corr,
                grading_mode=grading_mode,
                feedback_text=snap["explanation"],
                attempt_number=payload.attempt_number,
            )
        )
        reviews.append(
            PracticeQuestionReview(
                slot_index=slot,
                source_kind=snap["source_kind"],
                question_type=q_type,
                topic_name=snap["topic_name"],
                difficulty_level=snap["difficulty_level"],
                validation_status=snap["validation_status"],
                question_text=snap["question_text"],
                options=snap.get("options"),
                student_answer=raw_ans,
                correct_answer=correct_key,
                is_correct=is_corr,
                grading_mode=grading_mode,
                explanation=snap["explanation"],
                source_citation=snap.get("source_citation"),
                source_deleted=bool(snap.get("source_deleted", False)),
            )
        )

    score_pct = round((correct_cnt / objective_cnt) * 100.0, 2) if objective_cnt > 0 else 0.0
    sess_refreshed = db.query(PracticeSession).filter(PracticeSession.id == sess.id).first()
    assert sess_refreshed is not None
    sess_refreshed.score_percentage = score_pct
    sess_refreshed.correct_count = correct_cnt
    db.flush()

    next_diff, adapt_reason = recommend_initial_practice_difficulty(
        db, student, sess.subject_id, sess.topic_id
    )
    sess_refreshed.recommended_next_difficulty = next_diff
    sess_refreshed.adaptation_reason = adapt_reason
    db.commit()
    db.refresh(sess_refreshed)

    subj = db.query(Subject.name).filter(Subject.id == sess.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == sess.topic_id).first() if sess.topic_id else None
    return PracticeResultResponse(
        session_id=sess_refreshed.id,
        student_id=sess_refreshed.student_id,
        subject_id=sess_refreshed.subject_id,
        subject_name=subj[0] if subj else None,
        topic_id=sess_refreshed.topic_id,
        topic_name=top[0] if top else None,
        difficulty_level=sess_refreshed.difficulty_level,
        status=sess_refreshed.status,
        total_questions=len(snapshots),
        correct_count=correct_cnt,
        score_percentage=score_pct,
        recommended_next_difficulty=next_diff,
        adaptation_reason=adapt_reason,
        submitted_at=sess_refreshed.submitted_at,
        question_reviews=reviews,
    )


def get_practice_results(db: Session, student: Student, session_id: int) -> PracticeResultResponse:
    sess = _get_owned_practice_session(db, student, session_id)
    if sess.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Practice session has not been submitted yet.",
        )
    resp_by_slot = {r.slot_index: r for r in (sess.responses or [])}
    reviews: list[PracticeQuestionReview] = []
    for snap in (sess.question_snapshots or []):
        r = resp_by_slot.get(snap["slot_index"])
        reviews.append(
            PracticeQuestionReview(
                slot_index=snap["slot_index"],
                source_kind=snap["source_kind"],
                question_type=snap["question_type"],
                topic_name=snap["topic_name"],
                difficulty_level=snap["difficulty_level"],
                validation_status=snap["validation_status"],
                question_text=snap["question_text"],
                options=snap.get("options"),
                student_answer=r.student_answer if r else None,
                correct_answer=snap["correct_answer"],
                is_correct=r.is_correct if r else None,
                grading_mode=r.grading_mode if r else "deterministic",
                explanation=snap["explanation"],
                source_citation=snap.get("source_citation"),
                source_deleted=bool(snap.get("source_deleted", False)),
            )
        )
    subj = db.query(Subject.name).filter(Subject.id == sess.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == sess.topic_id).first() if sess.topic_id else None
    return PracticeResultResponse(
        session_id=sess.id,
        student_id=sess.student_id,
        subject_id=sess.subject_id,
        subject_name=subj[0] if subj else None,
        topic_id=sess.topic_id,
        topic_name=top[0] if top else None,
        difficulty_level=sess.difficulty_level,
        status=sess.status,
        total_questions=len(sess.question_snapshots or []),
        correct_count=sess.correct_count,
        score_percentage=float(sess.score_percentage or 0.0),
        recommended_next_difficulty=sess.recommended_next_difficulty,
        adaptation_reason=sess.adaptation_reason,
        submitted_at=sess.submitted_at,
        question_reviews=reviews,
    )


def get_practice_history(db: Session, student: Student) -> PracticeHistoryResponse:
    rows = (
        db.query(PracticeSession)
        .filter(PracticeSession.student_id == student.id)
        .order_by(PracticeSession.started_at.desc(), PracticeSession.id.desc())
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    items = [
        PracticeHistoryItem(
            session_id=r.id,
            subject_id=r.subject_id,
            subject_name=subject_map.get(r.subject_id),
            topic_id=r.topic_id,
            topic_name=topic_map.get(r.topic_id) if r.topic_id else None,
            difficulty_level=r.difficulty_level,
            actual_count=r.actual_count,
            status=r.status,
            score_percentage=r.score_percentage,
            recommended_next_difficulty=r.recommended_next_difficulty,
            started_at=r.started_at,
            submitted_at=r.submitted_at,
        )
        for r in rows
    ]
    return PracticeHistoryResponse(sessions=items, total_count=len(items))
