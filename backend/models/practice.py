"""SQLAlchemy ORM models for RAG-Generated Practice Questions, Sessions, and Responses."""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class PracticeQuestion(Base):
    """AI/RAG-generated candidate practice item kept strictly separate from validated bank."""

    __tablename__ = "practice_questions"
    __table_args__ = (
        UniqueConstraint("student_id", "question_hash", name="uq_practice_questions_student_hash"),
        CheckConstraint(
            "question_type IN ('mcq', 'true_false', 'fill_blank', 'short_answer')",
            name="ck_practice_questions_type",
        ),
        CheckConstraint(
            "difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')",
            name="ck_practice_questions_difficulty",
        ),
        CheckConstraint(
            "validation_status IN ('schema_validated', 'source_supported', 'human_reviewed', 'rejected')",
            name="ck_practice_questions_validation",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    topic_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    question_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False, default="mcq")
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    correct_answer: Mapped[str] = mapped_column(String(500), nullable=False)
    accepted_answers_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Intermediate")
    source_citation: Mapped[str] = mapped_column(String(300), nullable=False)
    source_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="source_supported",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )


class PracticeSession(Base):
    """Adaptive practice session storing immutable question snapshots."""

    __tablename__ = "practice_sessions"
    __table_args__ = (
        CheckConstraint(
            "difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')",
            name="ck_practice_sessions_difficulty",
        ),
        CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name="ck_practice_sessions_status",
        ),
        CheckConstraint("actual_count > 0", name="ck_practice_sessions_actual_count"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Intermediate")
    requested_count: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_count: Mapped[int] = mapped_column(Integer, nullable=False)
    question_snapshots: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="in_progress", index=True)
    score_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recommended_next_difficulty: Mapped[str | None] = mapped_column(String(32), nullable=True)
    adaptation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )

    responses: Mapped[list["PracticeResponse"]] = relationship(
        "PracticeResponse",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="PracticeResponse.slot_index",
    )


class PracticeResponse(Base):
    """Submitted answer for a single question slot inside a PracticeSession."""

    __tablename__ = "practice_responses"
    __table_args__ = (
        UniqueConstraint("session_id", "slot_index", "attempt_number", name="uq_practice_resp_slot_attempt"),
        CheckConstraint(
            "source_kind IN ('question_bank', 'rag_generated')",
            name="ck_practice_responses_source_kind",
        ),
        CheckConstraint(
            "grading_mode IN ('deterministic', 'ai_assisted', 'self_check')",
            name="ck_practice_responses_grading_mode",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("practice_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    bank_question_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    practice_question_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("practice_questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    student_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    grading_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic")
    feedback_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    session: Mapped["PracticeSession"] = relationship("PracticeSession", back_populates="responses")
