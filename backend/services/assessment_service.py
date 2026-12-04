"""Assessment session creation, secure delivery, atomic grading, and history services."""

import random
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.question import Question
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.adaptive_learning_service import (
    assess_evidence_strength,
    build_deterministic_assessment_feedback,
    classify_knowledge_level,
    polish_feedback_with_ollama,
)
from backend.services.recommendation_service import refresh_student_recommendations
from backend.schemas.assessment import AssessmentStartRequest, AssessmentSubmitRequest

_rng = random.SystemRandom()


def _serialize_public_questions(
    db: Session,
    question_ids: list[int],
) -> list[dict[str, Any]]:
    if not question_ids:
        return []
    questions = list(db.scalars(select(Question).where(Question.id.in_(question_ids))))
    q_by_id = {q.id: q for q in questions}
    topic_ids = {q.topic_id for q in questions}
    topic_names = {
        t.id: t.name for t in db.scalars(select(Topic).where(Topic.id.in_(topic_ids)))
    } if topic_ids else {}

    ordered: list[dict[str, Any]] = []
    for qid in question_ids:
        q = q_by_id.get(qid)
        if q is None:
            continue
        ordered.append(
            {
                "id": q.id,
                "subject_id": q.subject_id,
                "topic_id": q.topic_id,
                "topic_name": topic_names.get(q.topic_id, ""),
                "difficulty_level": q.difficulty_level,
                "marks": q.marks,
                "question_text": q.question_text,
                "options": {
                    "A": q.option_a,
                    "B": q.option_b,
                    "C": q.option_c,
                    "D": q.option_d,
                },
            }
        )
    return ordered


def _build_session_detail_payload(
    db: Session,
    session_obj: AssessmentSession,
    notice: str | None = None,
) -> dict[str, Any]:
    subject = db.scalar(select(Subject).where(Subject.id == session_obj.subject_id))
    topic = (
        db.scalar(select(Topic).where(Topic.id == session_obj.topic_id))
        if session_obj.topic_id is not None
        else None
    )
    return {
        "assessment_id": session_obj.id,
        "student_id": session_obj.student_id,
        "subject_id": session_obj.subject_id,
        "subject_name": subject.name if subject else "Subject",
        "topic_id": session_obj.topic_id,
        "topic_name": topic.name if topic else None,
        "difficulty_level": session_obj.difficulty_level,
        "requested_question_count": session_obj.requested_question_count,
        "actual_question_count": session_obj.actual_question_count,
        "status": session_obj.status,
        "notice": notice,
        "started_at": session_obj.started_at,
        "submitted_at": session_obj.submitted_at,
        "questions": _serialize_public_questions(db, session_obj.question_ids or []),
    }


def start_assessment(
    db: Session,
    student: Student,
    payload: AssessmentStartRequest,
) -> dict[str, Any]:
    """Create a randomized, non-duplicate assessment session for the authenticated student."""
    subject = db.scalar(
        select(Subject).where(Subject.id == payload.subject_id, Subject.is_active.is_(True))
    )
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected subject was not found.",
        )

    topic: Topic | None = None
    if payload.topic_id is not None:
        topic = db.scalar(
            select(Topic).where(Topic.id == payload.topic_id, Topic.is_active.is_(True))
        )
        if topic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected topic was not found.",
            )
        if topic.subject_id != subject.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to the selected subject.",
            )

    query = select(Question).where(
        Question.subject_id == subject.id,
        Question.is_active.is_(True),
    )
    if topic is not None:
        query = query.where(Question.topic_id == topic.id)
    if payload.difficulty_level != "Mixed":
        query = query.where(Question.difficulty_level == payload.difficulty_level)

    available_questions = list(db.scalars(query))
    if not available_questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No questions are currently available for the selected subject, topic, and difficulty.",
        )

    selected_count = min(payload.question_count, len(available_questions))
    selected_questions = _rng.sample(available_questions, selected_count)
    question_ids = [q.id for q in selected_questions]

    notice: str | None = None
    if selected_count < payload.question_count:
        notice = (
            f"Only {selected_count} question(s) matched your filter "
            f"(requested {payload.question_count}); delivering all {selected_count} available."
        )

    session_obj = AssessmentSession(
        student_id=student.id,
        subject_id=subject.id,
        topic_id=topic.id if topic else None,
        difficulty_level=payload.difficulty_level,
        requested_question_count=payload.question_count,
        actual_question_count=selected_count,
        question_ids=question_ids,
        status="in_progress",
    )
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)

    return _build_session_detail_payload(db, session_obj, notice=notice)


def _get_owned_session(
    db: Session,
    student: Student,
    assessment_id: int,
    for_update: bool = False,
) -> AssessmentSession:
    stmt = select(AssessmentSession).where(AssessmentSession.id == assessment_id)
    if for_update and db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()

    session_obj = db.scalar(stmt)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment session not found.",
        )
    if session_obj.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access another student's assessment.",
        )
    return session_obj


def get_assessment_session(
    db: Session,
    student: Student,
    assessment_id: int,
) -> dict[str, Any]:
    """Retrieve an owned assessment session without exposing answer keys."""
    session_obj = _get_owned_session(db, student, assessment_id)
    return _build_session_detail_payload(db, session_obj)


def _format_result_response(
    result_obj: AssessmentResult,
    responses: list[AssessmentResponse],
    feedback_source: str = "deterministic",
) -> dict[str, Any]:
    settings = get_settings()
    evidence = assess_evidence_strength(1, result_obj.total_questions, settings)
    reviews = [
        {
            "question_id": r.question_id,
            "topic_name": r.topic_name_snapshot,
            "difficulty_level": r.difficulty_snapshot,
            "question_text": r.question_text_snapshot,
            "options": {
                "A": r.option_a_snapshot,
                "B": r.option_b_snapshot,
                "C": r.option_c_snapshot,
                "D": r.option_d_snapshot,
            },
            "selected_option": r.selected_option,
            "correct_option": r.correct_option_snapshot,
            "is_correct": r.is_correct,
            "marks_awarded": r.marks_awarded,
            "marks_possible": r.marks_snapshot,
            "explanation": r.explanation_snapshot,
        }
        for r in responses
    ]

    return {
        "assessment_id": result_obj.session_id,
        "student_id": result_obj.student_id,
        "subject_id": result_obj.subject_id,
        "subject_name": result_obj.subject_name_snapshot,
        "topic_id": result_obj.topic_id,
        "topic_name": result_obj.topic_name_snapshot,
        "difficulty_level": result_obj.difficulty_level,
        "status": "completed",
        "total_questions": result_obj.total_questions,
        "answered_questions": result_obj.answered_questions,
        "unanswered_questions": result_obj.unanswered_questions,
        "correct_count": result_obj.correct_count,
        "incorrect_count": result_obj.incorrect_count,
        "earned_marks": result_obj.earned_marks,
        "total_marks": result_obj.total_marks,
        "percentage": result_obj.percentage,
        "derived_knowledge_level": result_obj.derived_knowledge_level,
        "evidence_strength": evidence,
        "feedback_summary": result_obj.feedback_summary,
        "feedback_source": feedback_source,
        "submitted_at": result_obj.created_at,
        "question_reviews": reviews,
    }


def submit_assessment(
    db: Session,
    student: Student,
    assessment_id: int,
    payload: AssessmentSubmitRequest,
) -> dict[str, Any]:
    """Validate answers, grade strictly server-side, snapshot questions, and prevent duplicates."""
    session_obj = _get_owned_session(db, student, assessment_id, for_update=True)
    if session_obj.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assessment has already been submitted.",
        )

    assigned_ids: list[int] = list(session_obj.question_ids or [])
    assigned_set = set(assigned_ids)

    answer_map: dict[int, str | None] = {}
    for item in payload.answers:
        if item.question_id not in assigned_set:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question {item.question_id} does not belong to this assessment session.",
            )
        if item.question_id in answer_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate answer submitted for question {item.question_id}.",
            )
        answer_map[item.question_id] = item.selected_option

    questions = list(db.scalars(select(Question).where(Question.id.in_(assigned_ids))))
    q_by_id = {q.id: q for q in questions}
    subject = db.scalar(select(Subject).where(Subject.id == session_obj.subject_id))
    subject_name = subject.name if subject else "Subject"
    session_topic = (
        db.scalar(select(Topic).where(Topic.id == session_obj.topic_id))
        if session_obj.topic_id is not None
        else None
    )
    topic_name_map = {
        t.id: t.name
        for t in db.scalars(select(Topic).where(Topic.subject_id == session_obj.subject_id))
    }

    now = datetime.now(timezone.utc)
    answered_count = 0
    unanswered_count = 0
    correct_count = 0
    incorrect_count = 0
    earned_marks = 0
    total_marks = 0
    response_rows: list[AssessmentResponse] = []

    for qid in assigned_ids:
        q = q_by_id.get(qid)
        if q is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Assigned question is missing from storage.",
            )
        selected = answer_map.get(qid)
        if selected is None:
            unanswered_count += 1
        else:
            answered_count += 1

        is_correct = selected is not None and selected == q.correct_option
        marks_awarded = q.marks if is_correct else 0
        if is_correct:
            correct_count += 1
        else:
            incorrect_count += 1

        earned_marks += marks_awarded
        total_marks += q.marks

        resp_row = AssessmentResponse(
            session_id=session_obj.id,
            question_id=q.id,
            selected_option=selected,
            is_correct=is_correct,
            marks_awarded=marks_awarded,
            subject_name_snapshot=subject_name,
            topic_id_snapshot=q.topic_id,
            topic_name_snapshot=topic_name_map.get(q.topic_id, "Topic"),
            difficulty_snapshot=q.difficulty_level,
            question_text_snapshot=q.question_text,
            option_a_snapshot=q.option_a,
            option_b_snapshot=q.option_b,
            option_c_snapshot=q.option_c,
            option_d_snapshot=q.option_d,
            correct_option_snapshot=q.correct_option,
            explanation_snapshot=q.explanation,
            marks_snapshot=q.marks,
            answered_at=now,
        )
        response_rows.append(resp_row)

    percentage = round((earned_marks / total_marks) * 100.0, 2) if total_marks > 0 else 0.0
    settings = get_settings()
    derived_level = classify_knowledge_level(percentage, settings)
    evidence_strength = assess_evidence_strength(1, len(assigned_ids), settings)

    deterministic_feedback = build_deterministic_assessment_feedback(
        subject_name=subject_name,
        topic_name=session_topic.name if session_topic else None,
        percentage=percentage,
        knowledge_level=derived_level,
        evidence_strength=evidence_strength,
        correct_count=correct_count,
        total_questions=len(assigned_ids),
        unanswered_count=unanswered_count,
    )
    style = student.profile.preferred_learning_style if student.profile else "Step-by-Step"
    pace = student.profile.preferred_learning_pace if student.profile else "moderate"
    final_feedback, feedback_source = polish_feedback_with_ollama(
        deterministic_feedback=deterministic_feedback,
        student_style=style,
        learning_pace=pace,
        settings=settings,
    )

    # Atomically claim the session transition from in_progress -> completed
    claim_result = db.execute(
        update(AssessmentSession)
        .where(
            AssessmentSession.id == session_obj.id,
            AssessmentSession.status == "in_progress",
        )
        .values(status="completed", submitted_at=now)
    )
    if claim_result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assessment has already been submitted.",
        )

    for resp_row in response_rows:
        db.add(resp_row)

    result_obj = AssessmentResult(
        session_id=session_obj.id,
        student_id=student.id,
        subject_id=session_obj.subject_id,
        topic_id=session_obj.topic_id,
        subject_name_snapshot=subject_name,
        topic_name_snapshot=session_topic.name if session_topic else None,
        difficulty_level=session_obj.difficulty_level,
        total_questions=len(assigned_ids),
        answered_questions=answered_count,
        unanswered_questions=unanswered_count,
        correct_count=correct_count,
        incorrect_count=incorrect_count,
        earned_marks=earned_marks,
        total_marks=total_marks,
        percentage=percentage,
        derived_knowledge_level=derived_level,
        feedback_summary=final_feedback,
        created_at=now,
    )
    db.add(result_obj)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assessment has already been submitted.",
        ) from exc
    db.refresh(result_obj)

    # Refresh personalized recommendations from updated assessment performance
    refresh_student_recommendations(db, student, settings)

    return _format_result_response(result_obj, response_rows, feedback_source=feedback_source)


def get_assessment_results(
    db: Session,
    student: Student,
    assessment_id: int,
) -> dict[str, Any]:
    """Return preserved assessment result & question-by-question review for a completed session."""
    session_obj = _get_owned_session(db, student, assessment_id)
    if session_obj.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has not been submitted yet.",
        )

    result_obj = db.scalar(
        select(AssessmentResult).where(AssessmentResult.session_id == session_obj.id)
    )
    if result_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment results not found.",
        )

    responses = list(
        db.scalars(
            select(AssessmentResponse)
            .where(AssessmentResponse.session_id == session_obj.id)
            .order_by(AssessmentResponse.id)
        )
    )
    return _format_result_response(result_obj, responses)


def get_assessment_history(db: Session, student: Student) -> list[dict[str, Any]]:
    """Return chronological assessment history for the authenticated student."""
    sessions = list(
        db.scalars(
            select(AssessmentSession)
            .where(AssessmentSession.student_id == student.id)
            .order_by(AssessmentSession.started_at.desc(), AssessmentSession.id.desc())
        )
    )
    if not sessions:
        return []

    subject_names = {s.id: s.name for s in db.scalars(select(Subject))}
    topic_names = {t.id: t.name for t in db.scalars(select(Topic))}
    results_by_session = {
        r.session_id: r
        for r in db.scalars(
            select(AssessmentResult).where(AssessmentResult.student_id == student.id)
        )
    }

    history: list[dict[str, Any]] = []
    for s in sessions:
        res = results_by_session.get(s.id)
        history.append(
            {
                "assessment_id": s.id,
                "subject_id": s.subject_id,
                "subject_name": res.subject_name_snapshot if res else subject_names.get(s.subject_id, "Subject"),
                "topic_id": s.topic_id,
                "topic_name": (
                    res.topic_name_snapshot
                    if res
                    else (topic_names.get(s.topic_id) if s.topic_id else None)
                ),
                "difficulty_level": s.difficulty_level,
                "status": s.status,
                "total_questions": s.actual_question_count,
                "correct_count": res.correct_count if res else None,
                "earned_marks": res.earned_marks if res else None,
                "total_marks": res.total_marks if res else None,
                "percentage": res.percentage if res else None,
                "derived_knowledge_level": res.derived_knowledge_level if res else None,
                "started_at": s.started_at,
                "submitted_at": s.submitted_at,
            }
        )
    return history
