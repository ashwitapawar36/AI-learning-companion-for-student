"""SQLAlchemy ORM models for Phase 5 AI Mentor Check-Ins and Recommendation Logs."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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


class StudentCheckIn(Base):
    """Optional, student-controlled cognitive and emotional learning check-in."""

    __tablename__ = "student_checkins"
    __table_args__ = (
        CheckConstraint(
            "mood_state IN ('confident', 'confused', 'overwhelmed', 'frustrated', 'tired', 'motivated')",
            name="ck_student_checkins_mood_state",
        ),
        CheckConstraint(
            "energy_level IS NULL OR (energy_level >= 1 AND energy_level <= 5)",
            name="ck_student_checkins_energy_bounds",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    mood_state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    needs_simpler_explanation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_more_practice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    energy_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )


class MentorRecommendationLog(Base):
    """Deduplicated proactive AI Mentor recommendation persisted per student."""

    __tablename__ = "mentor_recommendations"
    __table_args__ = (
        UniqueConstraint("student_id", "dedup_key", name="uq_mentor_recommendations_student_dedup"),
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')",
            name="ck_mentor_recommendations_priority",
        ),
        CheckConstraint(
            "status IN ('active', 'dismissed', 'completed')",
            name="ck_mentor_recommendations_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    dedup_key: Mapped[str] = mapped_column(String(160), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    subject_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_next_step: Mapped[str] = mapped_column(Text, nullable=False)
    target_page: Mapped[str] = mapped_column(String(80), nullable=False, default="AI Tutor")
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
