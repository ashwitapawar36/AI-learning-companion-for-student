"""FastAPI routes for Spaced Repetition Revision Scheduling."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.revision import (
    RevisionCompleteRequest,
    RevisionDashboardResponse,
    RevisionHistoryResponse,
    RevisionScheduleCreateRequest,
    RevisionScheduleResponse,
)
from backend.services.revision_service import (
    complete_revision_review,
    enroll_or_schedule_topic_revision,
    get_revision_dashboard,
    list_revision_history,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/revision", tags=["Spaced Repetition"])


@router.post("/schedule", response_model=RevisionScheduleResponse, status_code=status.HTTP_201_CREATED)
def post_schedule_revision(
    payload: RevisionScheduleCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> RevisionScheduleResponse:
    """Schedule a topic into the spaced repetition revision queue."""
    return enroll_or_schedule_topic_revision(db=db, student=current_student, payload=payload)


@router.get("/due", response_model=RevisionDashboardResponse)
def read_due_revisions(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> RevisionDashboardResponse:
    """Fetch due today and capped overdue topic revisions."""
    return get_revision_dashboard(db=db, student=current_student)


@router.get("/upcoming", response_model=RevisionDashboardResponse)
def read_upcoming_revisions(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> RevisionDashboardResponse:
    """Fetch upcoming and queued revision topics."""
    return get_revision_dashboard(db=db, student=current_student)


@router.get("/history", response_model=list[RevisionHistoryResponse])
def read_revision_history(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[RevisionHistoryResponse]:
    """List past revision completion records for the student."""
    return list_revision_history(db=db, student=current_student)


@router.post("/{revision_id}/complete", response_model=RevisionScheduleResponse)
def post_complete_revision(
    revision_id: int,
    payload: RevisionCompleteRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> RevisionScheduleResponse:
    """Record a recall rating (Again/Hard/Good/Easy) and advance next review date."""
    return complete_revision_review(
        db=db,
        student=current_student,
        revision_id=revision_id,
        payload=payload,
    )
