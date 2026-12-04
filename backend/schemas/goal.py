"""Pydantic schemas for Academic Goals and category-specific progress tracking."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_GOAL_CATEGORIES = (
    "improve_subject",
    "complete_topic",
    "exam_prep",
    "improve_score",
    "revise_subject",
    "learn_concept",
    "complete_materials",
)
ALLOWED_GOAL_PRIORITIES = ("high", "medium", "low")
ALLOWED_GOAL_STATUSES = ("active", "paused", "completed")


class AcademicGoalCreateRequest(BaseModel):
    """Validated payload to create a student academic goal."""

    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    category: Literal[
        "improve_subject",
        "complete_topic",
        "exam_prep",
        "improve_score",
        "revise_subject",
        "learn_concept",
        "complete_materials",
    ] = "improve_subject"
    subject_id: int
    topic_id: int | None = None
    target_date: date | None = None
    target_score: float | None = Field(default=None, ge=0.0, le=100.0)
    target_minutes: int | None = Field(default=None, ge=10, le=10000)
    priority: Literal["high", "medium", "low"] = "medium"

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Goal title must contain at least 2 characters.")
        return cleaned

    @field_validator("target_date")
    @classmethod
    def _check_target_date(cls, value: date | None) -> date | None:
        if value is not None and value < date.today():
            raise ValueError("Target date cannot be in the past.")
        return value


class AcademicGoalUpdateRequest(BaseModel):
    """Partial update payload for an existing academic goal."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1500)
    category: (
        Literal[
            "improve_subject",
            "complete_topic",
            "exam_prep",
            "improve_score",
            "revise_subject",
            "learn_concept",
            "complete_materials",
        ]
        | None
    ) = None
    topic_id: int | None = None
    target_date: date | None = None
    target_score: float | None = Field(default=None, ge=0.0, le=100.0)
    target_minutes: int | None = Field(default=None, ge=10, le=10000)
    priority: Literal["high", "medium", "low"] | None = None
    status: Literal["active", "paused", "completed"] | None = None
    manual_completed: bool | None = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Goal title must contain at least 2 characters.")
        return cleaned


class AcademicGoalResponse(BaseModel):
    """Serialized academic goal with deterministic category-aware progress."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    title: str
    description: str | None = None
    category: str
    target_date: date | None = None
    target_score: float | None = None
    target_minutes: int | None = None
    priority: str
    progress_percentage: float
    progress_source: str
    progress_explanation: str | None = None
    manual_completed: bool
    status: str
    created_at: datetime
    updated_at: datetime


class AcademicGoalListResponse(BaseModel):
    """List of academic goals belonging to the student."""

    goals: list[AcademicGoalResponse]
    total_count: int
