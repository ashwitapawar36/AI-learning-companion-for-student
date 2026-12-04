"""SQLAlchemy ORM model for deduplicated, timezone-aware In-App Study Reminders."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class StudyReminder(Base):
    """Deduplicated in-app study reminder with persistent dismiss/complete state."""

    __tablename__ = "study_reminders"
    __table_args__ = (
        UniqueConstraint("student_id", "dedup_key", name="uq_study_reminders_student_dedup"),
        CheckConstraint(
            "reminder_type IN ('upcoming_activity', 'overdue_activity', 'revision_due', "
            "'exam_upcoming', 'goal_deadline', 'weekly_target')",
            name="ck_study_reminders_type",
        ),
        CheckConstraint(
            "status IN ('active', 'dismissed', 'completed')",
            name="ck_study_reminders_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reminder_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    dedup_key: Mapped[str] = mapped_column(String(160), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(48), nullable=False)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    is_overdue: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", index=True)
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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
