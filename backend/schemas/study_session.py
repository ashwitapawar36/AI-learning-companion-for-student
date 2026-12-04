"""Pydantic schemas for Study Timer Sessions, Manual Study Logs, and Progress Analytics."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StudySessionStartRequest(BaseModel):
    """Start a server-accounted study timer session."""

    subject_id: int | None = None
    topic_id: int | None = None
    activity_id: int | None = None
    planned_minutes: int | None = Field(default=None, ge=5, le=240)
    notes: str | None = Field(default=None, max_length=1000)


class StudySessionCompleteRequest(BaseModel):
    """Complete a timer session with optional student-confirmed adjustment on interruption."""

    confirmed_minutes: int | None = Field(default=None, ge=0, le=720)
    mark_activity_completed: bool = True
    notes: str | None = Field(default=None, max_length=1000)


class StudySessionManualRequest(BaseModel):
    """Record a completed offline/manual study session (explicitly separated from timer mode)."""

    subject_id: int | None = None
    topic_id: int | None = None
    activity_id: int | None = None
    duration_minutes: int = Field(..., ge=1, le=720)
    mark_activity_completed: bool = True
    notes: str | None = Field(default=None, max_length=1000)


class StudySessionResponse(BaseModel):
    """Serialized study session distinguishing timer-recorded vs manual duration."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int | None = None
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    activity_id: int | None = None
    entry_mode: str
    status: str
    started_at: datetime
    last_resumed_at: datetime | None = None
    last_heartbeat_at: datetime | None = None
    ended_at: datetime | None = None
    accumulated_seconds: int
    duration_minutes: int
    live_elapsed_seconds: int = 0
    planned_minutes: int | None = None
    was_confirmed: bool
    notes: str | None = None


class StudySessionSummaryResponse(BaseModel):
    """Real persisted time tracking breakdown without conflating hours studied with mastery."""

    today_confirmed_minutes: int
    today_timer_minutes: int
    today_manual_minutes: int
    week_confirmed_minutes: int
    weekly_target_minutes: int
    daily_goal_minutes: int
    active_session: StudySessionResponse | None = None
    abandoned_sessions_count: int
    total_sessions_completed: int
    feedback_messages: list[str]


class StudyProgressOverviewResponse(BaseModel):
    """Unified persisted Phase 4 progress overview across plans, goals, practice, revisions, resources."""

    planned_study_minutes_week: int
    completed_study_minutes_week: int
    weekly_target_minutes: int
    daily_goal_minutes: int
    completed_study_minutes_today: int
    completed_activities_count: int
    pending_activities_count: int
    missed_activities_count: int
    active_goals_count: int
    completed_goals_count: int
    average_goal_progress: float
    practice_sessions_completed: int
    revisions_completed_count: int
    revisions_due_count: int
    resources_completed_count: int
    next_recommended_activity: str
    feedback_highlights: list[str]
