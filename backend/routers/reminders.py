"""FastAPI routes for deduplicated In-App Study Reminders."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.reminder import (
    StudyReminderListResponse,
    StudyReminderResponse,
    StudyReminderUpdateRequest,
)
from backend.services.reminder_service import sync_and_list_reminders, update_reminder_status
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/reminders", tags=["In-App Reminders"])


@router.get("", response_model=StudyReminderListResponse)
def read_study_reminders(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyReminderListResponse:
    """Synchronize and list active deduplicated in-app study reminders."""
    return sync_and_list_reminders(db=db, student=current_student)


@router.patch("/{reminder_id}", response_model=StudyReminderResponse)
def patch_study_reminder(
    reminder_id: int,
    payload: StudyReminderUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyReminderResponse:
    """Dismiss or complete an active in-app reminder."""
    return update_reminder_status(
        db=db,
        student=current_student,
        reminder_id=reminder_id,
        payload=payload,
    )
