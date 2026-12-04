"""Pydantic schemas for deduplicated In-App Study Reminders."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class StudyReminderResponse(BaseModel):
    """In-app study reminder entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    reminder_type: str
    dedup_key: str
    reference_type: str
    reference_id: int | None = None
    title: str
    message: str
    due_at: datetime
    is_overdue: bool
    status: str
    dismissed_at: datetime | None = None
    completed_at: datetime | None = None


class StudyReminderUpdateRequest(BaseModel):
    """Dismiss or complete an active in-app reminder."""

    status: Literal["dismissed", "completed"]


class StudyReminderListResponse(BaseModel):
    """Deduplicated active, upcoming, and overdue reminders with delivery scope notice."""

    reminders: list[StudyReminderResponse]
    active_count: int
    overdue_count: int
    in_app_only_notice: str = (
        "Reminders are generated in-app when active; push, SMS, and email alerts are not sent when closed."
    )
