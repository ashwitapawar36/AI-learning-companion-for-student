"""SQLAlchemy ORM models for Student accounts and StudentProfile records."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.models.token import RevokedToken


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Student(Base):
    """Core student account table storing identity, credentials, and academic context."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    academic_level: Mapped[str] = mapped_column(String(80), nullable=False)
    course_or_stream: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    learning_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    account_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        index=True,
    )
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

    profile: Mapped["StudentProfile | None"] = relationship(
        "StudentProfile",
        back_populates="student",
        uselist=False,
        cascade="all, delete-orphan",
    )
    revoked_tokens: Mapped[list["RevokedToken"]] = relationship(
        "RevokedToken",
        back_populates="student",
        cascade="all, delete-orphan",
    )


class StudentProfile(Base):
    """Extended learning profile linked 1-to-1 with a Student."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint(
            "daily_study_goal >= 10 AND daily_study_goal <= 720",
            name="ck_student_profiles_daily_study_goal",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_learning_style: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="Step-by-Step",
    )
    preferred_explanation_difficulty: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="intermediate",
    )
    daily_study_goal: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    areas_of_interest: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    subjects_studied: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    learning_objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_learning_language: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        default="English",
    )
    self_assessed_knowledge_level: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="Beginner",
    )
    difficult_subjects: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    difficult_topics: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    preferred_learning_pace: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="moderate",
    )
    academic_goals: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_teaching_strategy: Mapped[str | None] = mapped_column(String(48), nullable=True)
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

    student: Mapped["Student"] = relationship("Student", back_populates="profile")
