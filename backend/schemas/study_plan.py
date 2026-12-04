"""Pydantic schemas for Study Availability, Topic Priority, Study Plans, and Rescheduling."""

from datetime import date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ALLOWED_DAY_CODES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ALLOWED_SESSION_WINDOWS = ("morning", "afternoon", "evening", "night")
ALLOWED_PLAN_TYPES = ("daily", "weekly", "custom", "exam_prep", "revision")
ALLOWED_ACTIVITY_STATUSES = ("pending", "in_progress", "completed", "missed", "skipped")


class ExamDateItem(BaseModel):
    """Student exam schedule entry used for urgency calculation."""

    subject_id: int
    exam_name: str = Field(..., min_length=2, max_length=120)
    exam_date: date

    @field_validator("exam_date")
    @classmethod
    def _reject_past_exam(cls, value: date) -> date:
        if value < date.today():
            raise ValueError(f"Examination date {value.isoformat()} cannot be in the past.")
        return value


class StudyAvailabilityUpdateRequest(BaseModel):
    """Update student availability synced cleanly with student_profiles.daily_study_goal."""

    weekday_minutes: int = Field(ge=0, le=720)
    weekend_minutes: int = Field(ge=0, le=720)
    available_days: list[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]] = Field(
        default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    )
    preferred_sessions: list[Literal["morning", "afternoon", "evening", "night"]] = Field(
        default_factory=lambda: ["evening"]
    )
    max_session_minutes: int = Field(default=45, ge=10, le=240)
    break_minutes: int = Field(default=5, ge=0, le=60)
    breaks_count_toward_budget: bool = False
    weekly_target_minutes: int | None = Field(default=None, ge=0, le=5040)
    exam_dates: list[ExamDateItem] = Field(default_factory=list)
    unavailable_dates: list[date] = Field(default_factory=list)
    timezone_name: str = Field(default="UTC", max_length=64)
    sync_profile_daily_goal: bool = True

    @field_validator("timezone_name")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        cleaned = value.strip() or "UTC"
        try:
            ZoneInfo(cleaned)
        except Exception as exc:
            raise ValueError(f"Invalid IANA timezone identifier '{cleaned}'.") from exc
        return cleaned

    @model_validator(mode="after")
    def _validate_weekly_capacity(self) -> "StudyAvailabilityUpdateRequest":
        dedup_days = list(dict.fromkeys(self.available_days))
        self.available_days = dedup_days
        self.preferred_sessions = list(dict.fromkeys(self.preferred_sessions)) or ["evening"]

        weekday_days = sum(1 for d in dedup_days if d in ("mon", "tue", "wed", "thu", "fri"))
        weekend_days = sum(1 for d in dedup_days if d in ("sat", "sun"))
        max_weekly = weekday_days * self.weekday_minutes + weekend_days * self.weekend_minutes

        if self.weekly_target_minutes is None:
            self.weekly_target_minutes = max_weekly
        elif self.weekly_target_minutes > max_weekly:
            raise ValueError(
                f"Weekly study target ({self.weekly_target_minutes} min) exceeds your configured "
                f"weekly capacity ({max_weekly} min across selected available days)."
            )
        return self


class StudyAvailabilityResponse(BaseModel):
    """Persisted study availability paired with computed weekly capacity metrics."""

    model_config = ConfigDict(from_attributes=True)

    student_id: int
    weekday_minutes: int
    weekend_minutes: int
    profile_daily_study_goal: int
    available_days: list[str]
    preferred_sessions: list[str]
    max_session_minutes: int
    break_minutes: int
    breaks_count_toward_budget: bool
    weekly_target_minutes: int
    max_weekly_capacity_minutes: int
    exam_dates: list[dict[str, Any]]
    unavailable_dates: list[str]
    timezone_name: str
    updated_at: datetime


class TopicPriorityItem(BaseModel):
    """Explainable topic priority breakdown with explicit engineering-assumption weights."""

    topic_id: int
    topic_name: str
    subject_id: int
    subject_name: str
    priority_score: float
    priority_label: str
    evidence_status: str
    is_unassessed: bool
    recommended_difficulty: str
    reason: str
    components: dict[str, float]


class StudyPlanGenerateRequest(BaseModel):
    """Parameters to generate a deterministic daily, weekly, custom, exam-prep, or revision plan."""

    plan_type: Literal["daily", "weekly", "custom", "exam_prep", "revision"] = "weekly"
    title: str | None = Field(default=None, max_length=200)
    goal_id: int | None = None
    subject_ids: list[int] | None = None
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=1, le=30)
    include_ai_summary: bool = True

    @model_validator(mode="after")
    def _validate_dates(self) -> "StudyPlanGenerateRequest":
        if self.start_date is not None and self.end_date is not None:
            if self.end_date < self.start_date:
                raise ValueError("end_date must be greater than or equal to start_date.")
            if (self.end_date - self.start_date).days + 1 > 30:
                raise ValueError("Custom study plan span cannot exceed 30 days.")
        return self


class StudyPlanActivityResponse(BaseModel):
    """Single ordered study activity inside a StudyPlan."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    goal_id: int | None = None
    resource_id: int | None = None
    document_id: int | None = None
    title: str
    description: str
    activity_type: str
    scheduled_date: date
    slot_order: int
    estimated_minutes: int
    priority_score: float
    priority_label: str
    reason: str
    resource_unavailable: bool
    status: str
    is_manually_edited: bool
    rescheduled_from_date: date | None = None
    completed_at: datetime | None = None


class StudyPlanActivityUpdateRequest(BaseModel):
    """Manual edit or status transition for an individual scheduled activity."""

    status: Literal["pending", "in_progress", "completed", "missed", "skipped"] | None = None
    scheduled_date: date | None = None
    estimated_minutes: int | None = Field(default=None, ge=10, le=240)
    title: str | None = Field(default=None, min_length=2, max_length=220)
    expected_plan_version: int | None = None


class RescheduleChangeItem(BaseModel):
    """Preview item showing a single proposed schedule change and why it was suggested."""

    activity_id: int
    title: str
    action: Literal["move_date", "adjust_minutes", "add_prerequisite_review", "rebalance_priority"]
    from_date: date | None = None
    to_date: date | None = None
    old_minutes: int | None = None
    new_minutes: int | None = None
    reason: str


class StudyPlanReschedulePreviewResponse(BaseModel):
    """Non-destructive reschedule preview bound to expected_plan_version."""

    plan_id: int
    base_version: int
    has_changes: bool
    capacity_note: str | None = None
    proposed_changes: list[RescheduleChangeItem]


class StudyPlanRescheduleApplyRequest(BaseModel):
    """Explicit student decision to apply or discard a previewed reschedule."""

    action: Literal["accept", "reject"]
    expected_version: int
    excluded_activity_ids: list[int] = Field(default_factory=list)


class StudyPlanResponse(BaseModel):
    """Complete generated study plan with daily slots, capacity warnings, and version."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    goal_id: int | None = None
    plan_type: str
    title: str
    start_date: date
    end_date: date
    planned_total_minutes: int
    status: str
    version: int
    capacity_warning: str | None = None
    summary_text: str | None = None
    explanation_source: str
    pending_reschedule_json: dict[str, Any] | None = None
    activities: list[StudyPlanActivityResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StudyPlanSummaryResponse(BaseModel):
    """Compact summary item for listing plans."""

    id: int
    plan_type: str
    title: str
    start_date: date
    end_date: date
    planned_total_minutes: int
    status: str
    version: int
    total_activities: int
    completed_activities: int
    missed_activities: int
    created_at: datetime


class StudyPlanListResponse(BaseModel):
    """List of study plans owned by the authenticated student."""

    plans: list[StudyPlanSummaryResponse]
    total_count: int


class TodayStudyPlanResponse(BaseModel):
    """Focused view of today's scheduled activities across active plans."""

    today_date: date
    available_minutes_today: int
    planned_minutes_today: int
    completed_minutes_today: int
    remaining_minutes_today: int
    activities: list[StudyPlanActivityResponse]
    overdue_activities: list[StudyPlanActivityResponse]
