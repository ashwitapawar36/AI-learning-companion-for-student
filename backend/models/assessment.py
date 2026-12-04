"""SQLAlchemy ORM models for Assessment sessions, immutable response snapshots, and results."""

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


class AssessmentSession(Base):
    """Represents a single student diagnostic assessment attempt."""

    __tablename__ = "assessment_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name="ck_assessment_sessions_status",
        ),
        CheckConstraint(
            "difficulty_level IN ('Beginner', 'Intermediate', 'Advanced', 'Mixed')",
            name="ck_assessment_sessions_difficulty",
        ),
        CheckConstraint(
            "actual_question_count > 0",
            name="ck_assessment_sessions_question_count",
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
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False)
    requested_question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    question_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="in_progress",
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )

    responses: Mapped[list["AssessmentResponse"]] = relationship(
        "AssessmentResponse",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AssessmentResponse.id",
    )
    result: Mapped["AssessmentResult | None"] = relationship(
        "AssessmentResult",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )


class AssessmentResponse(Base):
    """Per-question answer and immutable grading snapshot for historical accuracy."""

    __tablename__ = "assessment_responses"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_assessment_response_session_q"),
        CheckConstraint(
            "selected_option IS NULL OR selected_option IN ('A', 'B', 'C', 'D')",
            name="ck_assessment_responses_selected_option",
        ),
        CheckConstraint(
            "correct_option_snapshot IN ('A', 'B', 'C', 'D')",
            name="ck_assessment_responses_correct_snapshot",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("assessment_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("questions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    selected_option: Mapped[str | None] = mapped_column(String(1), nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    marks_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Immutable snapshots so future question edits never mutate past assessment results
    subject_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    topic_id_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    topic_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    difficulty_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    question_text_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    option_a_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    option_b_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    option_c_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    option_d_snapshot: Mapped[str] = mapped_column(String(500), nullable=False)
    correct_option_snapshot: Mapped[str] = mapped_column(String(1), nullable=False)
    explanation_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    marks_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    session: Mapped["AssessmentSession"] = relationship(
        "AssessmentSession",
        back_populates="responses",
    )


class AssessmentResult(Base):
    """Persisted evaluated summary for a completed AssessmentSession."""

    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("assessment_sessions.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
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
        ForeignKey("topics.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    subject_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    topic_name_snapshot: Mapped[str | None] = mapped_column(String(150), nullable=True)
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    answered_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    unanswered_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, nullable=False)
    earned_marks: Mapped[int] = mapped_column(Integer, nullable=False)
    total_marks: Mapped[int] = mapped_column(Integer, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, nullable=False)
    derived_knowledge_level: Mapped[str] = mapped_column(String(40), nullable=False)
    feedback_summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )

    session: Mapped["AssessmentSession"] = relationship(
        "AssessmentSession",
        back_populates="result",
    )
