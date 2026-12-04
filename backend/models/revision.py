"""SQLAlchemy ORM models for Spaced Repetition Revision Schedules and Review History."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class RevisionSchedule(Base):
    """Per-student topic revision schedule using configurable spaced intervals."""

    __tablename__ = "revision_schedules"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_revision_schedules_student_topic"),
        CheckConstraint("interval_step >= 0", name="ck_revision_schedules_step"),
        CheckConstraint("current_interval_days >= 1", name="ck_revision_schedules_interval"),
        CheckConstraint(
            "last_rating IS NULL OR last_rating IN ('Again', 'Hard', 'Good', 'Easy')",
            name="ck_revision_schedules_rating",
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
        ForeignKey("topics.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interval_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_review_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    last_rating: Mapped[str | None] = mapped_column(String(16), nullable=True)
    repetition_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    successful_recalls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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


class RevisionHistory(Base):
    """Immutable log of each completed spaced-repetition review preventing duplicate same-cycle writes."""

    __tablename__ = "revision_history"
    __table_args__ = (
        UniqueConstraint("schedule_id", "completed_for_date", name="uq_revision_history_cycle"),
        CheckConstraint(
            "rating IN ('Again', 'Hard', 'Good', 'Easy')",
            name="ck_revision_history_rating",
        ),
        CheckConstraint("previous_interval_days >= 1", name="ck_revision_history_prev_interval"),
        CheckConstraint("next_interval_days >= 1", name="ck_revision_history_next_interval"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("revision_schedules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    topic_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    completed_for_date: Mapped[date] = mapped_column(Date, nullable=False)
    review_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    rating: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    next_interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
