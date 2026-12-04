"""FastAPI routes for diagnostic assessments, submission, results, and history."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.assessment import (
    AssessmentHistoryItem,
    AssessmentResultResponse,
    AssessmentSessionDetailResponse,
    AssessmentStartRequest,
    AssessmentSubmitRequest,
)
from backend.services.assessment_service import (
    get_assessment_history,
    get_assessment_results,
    get_assessment_session,
    start_assessment,
    submit_assessment,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/assessments", tags=["Assessments"])


@router.post(
    "/start",
    response_model=AssessmentSessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_assessment_endpoint(
    payload: AssessmentStartRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AssessmentSessionDetailResponse:
    """Start a randomized diagnostic assessment without exposing answer keys."""
    data = start_assessment(db, current_student, payload)
    return AssessmentSessionDetailResponse(**data)


@router.get("/history", response_model=list[AssessmentHistoryItem])
def get_assessment_history_endpoint(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[AssessmentHistoryItem]:
    """Retrieve chronological assessment history for the logged-in student."""
    items = get_assessment_history(db, current_student)
    return [AssessmentHistoryItem(**item) for item in items]


@router.get("/{assessment_id}", response_model=AssessmentSessionDetailResponse)
def get_assessment_endpoint(
    assessment_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AssessmentSessionDetailResponse:
    """Retrieve an owned assessment session without exposing answer keys."""
    data = get_assessment_session(db, current_student, assessment_id)
    return AssessmentSessionDetailResponse(**data)


@router.post("/{assessment_id}/submit", response_model=AssessmentResultResponse)
def submit_assessment_endpoint(
    assessment_id: int,
    payload: AssessmentSubmitRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AssessmentResultResponse:
    """Evaluate and finalize an owned assessment session atomically."""
    result = submit_assessment(db, current_student, assessment_id, payload)
    return AssessmentResultResponse(**result)


@router.get("/{assessment_id}/results", response_model=AssessmentResultResponse)
def get_assessment_results_endpoint(
    assessment_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AssessmentResultResponse:
    """Retrieve evaluated results and explanations for a completed assessment."""
    result = get_assessment_results(db, current_student, assessment_id)
    return AssessmentResultResponse(**result)
