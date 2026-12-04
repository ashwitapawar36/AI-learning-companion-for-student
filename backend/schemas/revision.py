"""Pydantic schemas for Spaced Repetition Revision Scheduling and Recall Ratings."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RevisionScheduleCreateRequest(BaseModel):
    """Enroll or initialize a topic into the spaced repetition scheduler."""

    topic_id: int
    start_date: date | None = None


class RevisionCompleteRequest(BaseModel):
    """Complete a scheduled revision cycle with an explicit recall difficulty rating."""

    rating: Literal["Again", "Hard", "Good", "Easy"]
    notes: str | None = Field(default=None, max_length=1000)


class RevisionScheduleResponse(BaseModel):
    """Topic revision schedule entry with dynamically computed overdue flag."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int
    topic_name: str | None = None
    interval_step: int
    current_interval_days: int
    last_reviewed_at: datetime | None = None
    next_review_date: date
    is_overdue: bool
    days_overdue: int = 0
    last_rating: str | None = None
    repetition_count: int
    successful_recalls: int
    is_active: bool


class RevisionHistoryResponse(BaseModel):
    """Historical revision review record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    schedule_id: int
    topic_id: int
    topic_name: str | None = None
    completed_for_date: date
    review_date: date
    rating: str
    previous_interval_days: int
    next_interval_days: int
    notes: str | None = None
    created_at: datetime


class RevisionDashboardResponse(BaseModel):
    """Aggregated due, overdue, and upcoming spaced-repetition topics."""

    due_today: list[RevisionScheduleResponse]
    overdue: list[RevisionScheduleResponse]
    upcoming: list[RevisionScheduleResponse]
    daily_limit: int
    advisory_note: str
