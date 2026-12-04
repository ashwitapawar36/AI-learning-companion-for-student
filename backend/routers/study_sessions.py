"""FastAPI routes for Study Timer Sessions, Manual Study Logs, and Progress Overview."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.study_session import (
    StudyProgressOverviewResponse,
    StudySessionCompleteRequest,
    StudySessionManualRequest,
    StudySessionResponse,
    StudySessionStartRequest,
    StudySessionSummaryResponse,
)
from backend.services.study_session_service import (
    get_study_progress_overview,
    get_study_session_summary,
    heartbeat_study_session,
    list_study_sessions,
    log_manual_study_session,
    pause_study_session,
    resume_study_session,
    start_study_session,
    complete_study_session,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(tags=["Study Sessions & Progress"])


@router.post(
    "/api/study-sessions/start",
    response_model=StudySessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_start_study_session(
    payload: StudySessionStartRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Start a server-timed study session preventing multiple concurrent timers."""
    return start_study_session(db=db, student=current_student, payload=payload)


@router.post("/api/study-sessions/manual", response_model=StudySessionResponse, status_code=status.HTTP_201_CREATED)
def post_manual_study_session(
    payload: StudySessionManualRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Record a manual offline study session cleanly distinct from timer sessions."""
    return log_manual_study_session(db=db, student=current_student, payload=payload)


@router.get("/api/study-sessions/history", response_model=list[StudySessionResponse])
def read_study_session_history(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[StudySessionResponse]:
    """List recent study sessions owned by the student."""
    return list_study_sessions(db=db, student=current_student)


@router.get("/api/study-sessions/summary", response_model=StudySessionSummaryResponse)
def read_study_session_summary(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionSummaryResponse:
    """Return confirmed daily/weekly study minutes and active timer state."""
    return get_study_session_summary(db=db, student=current_student)


@router.get("/api/study/progress", response_model=StudyProgressOverviewResponse)
def read_study_progress_overview(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyProgressOverviewResponse:
    """Return unified Phase 4 progress metrics across plans, goals, practice, revisions, resources."""
    return get_study_progress_overview(db=db, student=current_student)


@router.post("/api/study-sessions/{session_id}/pause", response_model=StudySessionResponse)
def post_pause_study_session(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Pause an active study timer session."""
    return pause_study_session(db=db, student=current_student, session_id=session_id)


@router.post("/api/study-sessions/{session_id}/resume", response_model=StudySessionResponse)
def post_resume_study_session(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Resume a paused study timer session."""
    return resume_study_session(db=db, student=current_student, session_id=session_id)


@router.post("/api/study-sessions/{session_id}/heartbeat", response_model=StudySessionResponse)
def post_heartbeat_study_session(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Record client keep-alive heartbeat on an active study session."""
    return heartbeat_study_session(db=db, student=current_student, session_id=session_id)


@router.post("/api/study-sessions/{session_id}/complete", response_model=StudySessionResponse)
def post_complete_study_session(
    session_id: int,
    payload: StudySessionCompleteRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudySessionResponse:
    """Complete and confirm a study timer session."""
    return complete_study_session(
        db=db,
        student=current_student,
        session_id=session_id,
        payload=payload,
    )
