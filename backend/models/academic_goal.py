"""SQLAlchemy ORM model for student Academic Goals with category-specific progress tracking."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class AcademicGoal(Base):
    """Structured academic goal owned by a student."""

    __tablename__ = "academic_goals"
    __table_args__ = (
        CheckConstraint(
            "category IN ('improve_subject', 'complete_topic', 'exam_prep', "
            "'improve_score', 'revise_subject', 'learn_concept', 'complete_materials')",
            name="ck_academic_goals_category",
        ),
        CheckConstraint("priority IN ('high', 'medium', 'low')", name="ck_academic_goals_priority"),
        CheckConstraint("status IN ('active', 'paused', 'completed')", name="ck_academic_goals_status"),
        CheckConstraint(
            "progress_percentage >= 0.0 AND progress_percentage <= 100.0",
            name="ck_academic_goals_progress_bounds",
        ),
        CheckConstraint(
            "target_score IS NULL OR (target_score >= 0.0 AND target_score <= 100.0)",
            name="ck_academic_goals_target_score_bounds",
        ),
        CheckConstraint(
            "progress_source IN ('auto_calculated', 'manual_completed', 'hybrid')",
            name="ck_academic_goals_progress_source",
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
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, default="improve_subject")
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    target_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    progress_percentage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    progress_source: Mapped[str] = mapped_column(String(32), nullable=False, default="auto_calculated")
    manual_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )
