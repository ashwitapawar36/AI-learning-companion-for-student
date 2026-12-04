"""FastAPI routes for RAG Practice Question Generation and Adaptive Practice Sessions."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.practice import (
    PracticeGenerateRequest,
    PracticeGenerateResponse,
    PracticeHistoryResponse,
    PracticeResultResponse,
    PracticeSessionResponse,
    PracticeStartRequest,
    PracticeSubmitRequest,
)
from backend.services.adaptive_practice_service import (
    get_practice_history,
    get_practice_results,
    get_practice_session,
    start_practice_session,
    submit_practice_session,
)
from backend.services.practice_generation_service import generate_rag_practice_questions
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/practice", tags=["Adaptive Practice"])


@router.post("/generate", response_model=PracticeGenerateResponse)
def post_generate_practice_questions(
    payload: PracticeGenerateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeGenerateResponse:
    """Generate validated RAG candidate practice questions with bank fallback."""
    return generate_rag_practice_questions(db=db, student=current_student, payload=payload)


@router.post("/start", response_model=PracticeSessionResponse, status_code=status.HTTP_201_CREATED)
def post_start_practice_session(
    payload: PracticeStartRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeSessionResponse:
    """Start an adaptive practice session with immutable snapshots and concealed answers."""
    return start_practice_session(db=db, student=current_student, payload=payload)


@router.get("/history", response_model=PracticeHistoryResponse)
def read_practice_history(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeHistoryResponse:
    """List past adaptive practice sessions owned by the authenticated student."""
    return get_practice_history(db=db, student=current_student)


@router.get("/{session_id}", response_model=PracticeSessionResponse)
def read_practice_session(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeSessionResponse:
    """Fetch an owned practice session without revealing correct answers pre-submission."""
    return get_practice_session(db=db, student=current_student, session_id=session_id)


@router.post("/{session_id}/submit", response_model=PracticeResultResponse)
def post_submit_practice_session(
    session_id: int,
    payload: PracticeSubmitRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeResultResponse:
    """Submit practice answers, grade deterministically, and compute adaptive next difficulty."""
    return submit_practice_session(
        db=db,
        student=current_student,
        session_id=session_id,
        payload=payload,
    )


@router.get("/{session_id}/results", response_model=PracticeResultResponse)
def read_practice_results(
    session_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PracticeResultResponse:
    """Read evaluated results for a completed practice session."""
    return get_practice_results(db=db, student=current_student, session_id=session_id)
