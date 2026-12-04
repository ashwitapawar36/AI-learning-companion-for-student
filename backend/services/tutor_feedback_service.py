"""Tutor feedback persistence and structured interaction tracking (separate from quiz grades)."""

from collections import Counter

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.conversation import ChatMessage
from backend.models.student import Student
from backend.models.tutor_feedback import LearningInteraction, TutorFeedback
from backend.schemas.conversation import TutorFeedbackCreateRequest, TutorFeedbackResponse
from backend.schemas.tutor import LearningInteractionSummaryResponse


def submit_message_feedback(
    db: Session,
    student: Student,
    message_id: int,
    payload: TutorFeedbackCreateRequest,
) -> TutorFeedbackResponse:
    """Record explicit feedback on an assistant message owned by the student."""
    msg = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if msg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tutor message not found.",
        )
    if msg.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to submit feedback on this message.",
        )
    if msg.role != "assistant":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Feedback can only be attached to assistant responses.",
        )

    fb = TutorFeedback(
        student_id=student.id,
        conversation_id=msg.conversation_id,
        message_id=msg.id,
        feedback_type=payload.feedback_type,
        comment=payload.comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return TutorFeedbackResponse.model_validate(fb)


def record_learning_interaction(
    db: Session,
    student_id: int,
    subject_id: int | None,
    topic_id: int | None,
    conversation_id: int | None,
    interaction_type: str,
    answer_mode: str,
    response_mode: str,
    difficulty_used: str,
    topic_label: str | None = None,
) -> LearningInteraction:
    """Persist a non-graded tutor interaction signal for learning support analytics."""
    interaction = LearningInteraction(
        student_id=student_id,
        subject_id=subject_id,
        topic_id=topic_id,
        conversation_id=conversation_id,
        interaction_type=interaction_type,
        answer_mode=answer_mode,
        response_mode=response_mode,
        difficulty_used=difficulty_used,
        topic_label=topic_label[:150] if topic_label else None,
    )
    db.add(interaction)
    db.flush()
    return interaction


def get_learning_interaction_summary(
    db: Session,
    student: Student,
) -> LearningInteractionSummaryResponse:
    """Return aggregated AI Tutor engagement summary without modifying Phase 2 grades."""
    rows = (
        db.query(LearningInteraction)
        .filter(LearningInteraction.student_id == student.id)
        .order_by(LearningInteraction.created_at.desc(), LearningInteraction.id.desc())
        .all()
    )
    helpful_count = (
        db.query(TutorFeedback)
        .filter(
            TutorFeedback.student_id == student.id,
            TutorFeedback.feedback_type == "helpful",
        )
        .count()
    )
    study_count = sum(1 for r in rows if r.answer_mode == "study_material")
    general_count = sum(1 for r in rows if r.answer_mode == "general_ai")
    mode_counts = Counter(r.response_mode for r in rows)

    recent_topics: list[str] = []
    seen: set[str] = set()
    for r in rows:
        if r.topic_label and r.topic_label not in seen:
            seen.add(r.topic_label)
            recent_topics.append(r.topic_label)
        if len(recent_topics) >= 5:
            break

    return LearningInteractionSummaryResponse(
        total_interactions=len(rows),
        study_material_questions=study_count,
        general_ai_questions=general_count,
        helpful_feedback_count=helpful_count,
        recent_topics=recent_topics,
        mode_breakdown=dict(mode_counts),
    )
