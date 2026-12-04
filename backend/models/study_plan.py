"""SQLAlchemy ORM models for Study Availability, Study Plans, and Scheduled Activities."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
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


class StudyAvailability(Base):
    """Per-student study schedule preferences synced with student_profiles.daily_study_goal."""

    __tablename__ = "study_availability"
    __table_args__ = (
        CheckConstraint(
            "weekday_minutes >= 0 AND weekday_minutes <= 720",
            name="ck_study_availability_weekday_minutes",
        ),
        CheckConstraint(
            "weekend_minutes >= 0 AND weekend_minutes <= 720",
            name="ck_study_availability_weekend_minutes",
        ),
        CheckConstraint(
            "max_session_minutes >= 10 AND max_session_minutes <= 240",
            name="ck_study_availability_max_session",
        ),
        CheckConstraint(
            "break_minutes >= 0 AND break_minutes <= 60",
            name="ck_study_availability_break_minutes",
        ),
        CheckConstraint(
            "weekly_target_minutes >= 0 AND weekly_target_minutes <= 5040",
            name="ck_study_availability_weekly_target",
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
    weekday_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    weekend_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    available_days: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
    )
    preferred_sessions: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: ["evening"],
    )
    max_session_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    break_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    breaks_count_toward_budget: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    weekly_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=420)
    exam_dates: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    unavailable_dates: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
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


class StudyPlan(Base):
    """Generated daily, weekly, custom, exam-prep, or revision study plan."""

    __tablename__ = "study_plans"
    __table_args__ = (
        CheckConstraint(
            "plan_type IN ('daily', 'weekly', 'custom', 'exam_prep', 'revision')",
            name="ck_study_plans_type",
        ),
        CheckConstraint(
            "status IN ('active', 'completed', 'archived')",
            name="ck_study_plans_status",
        ),
        CheckConstraint("planned_total_minutes >= 0", name="ck_study_plans_minutes"),
        CheckConstraint("end_date >= start_date", name="ck_study_plans_date_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    goal_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("academic_goals.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    plan_type: Mapped[str] = mapped_column(String(32), nullable=False, default="weekly")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    planned_total_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    capacity_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_source: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic")
    pending_reschedule_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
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

    activities: Mapped[list["StudyPlanActivity"]] = relationship(
        "StudyPlanActivity",
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="StudyPlanActivity.scheduled_date, StudyPlanActivity.slot_order, StudyPlanActivity.id",
    )


class StudyPlanActivity(Base):
    """Ordered daily learning slot belonging to a StudyPlan."""

    __tablename__ = "study_plan_activities"
    __table_args__ = (
        UniqueConstraint("plan_id", "scheduled_date", "slot_order", name="uq_study_plan_activity_slot"),
        CheckConstraint(
            "activity_type IN ('concept_study', 'read_material', 'ai_tutor_doubt', "
            "'practice_questions', 'diagnostic_assessment', 'review_incorrect', "
            "'spaced_revision', 'knowledge_check')",
            name="ck_study_plan_activities_type",
        ),
        CheckConstraint(
            "priority_label IN ('high', 'medium', 'low')",
            name="ck_study_plan_activities_priority",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'missed', 'skipped')",
            name="ck_study_plan_activities_status",
        ),
        CheckConstraint("estimated_minutes > 0", name="ck_study_plan_activities_minutes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("study_plans.id", ondelete="CASCADE"),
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
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    goal_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("academic_goals.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    resource_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    slot_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    priority_label: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    resource_unavailable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    is_manually_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rescheduled_from_date: Mapped[date | None] = mapped_column(Date, nullable=True)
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

    plan: Mapped["StudyPlan"] = relationship("StudyPlan", back_populates="activities")
