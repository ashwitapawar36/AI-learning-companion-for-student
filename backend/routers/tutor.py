"""FastAPI routes for the Personalized RAG AI Tutor, status, modes, and feedback."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.conversation import (
    TutorFeedbackCreateRequest,
    TutorFeedbackResponse,
)
from backend.schemas.tutor import (
    LearningInteractionSummaryResponse,
    TutorAskRequest,
    TutorAskResponse,
    TutorModesResponse,
    TutorStatusResponse,
)
from backend.services.tutor_feedback_service import (
    get_learning_interaction_summary,
    submit_message_feedback,
)
from backend.services.tutor_service import ask_tutor, get_tutor_modes, get_tutor_status
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/tutor", tags=["AI Tutor"])


@router.get("/status", response_model=TutorStatusResponse)
def read_tutor_status(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> TutorStatusResponse:
    """Inspect local Ollama status, embedding model readiness, and student's indexed materials."""
    return get_tutor_status(db=db, student=current_student)


@router.get("/modes", response_model=TutorModesResponse)
def read_tutor_modes(
    _: Student = Depends(get_current_student),
) -> TutorModesResponse:
    """Return supported answer modes, pedagogical response modes, and difficulties."""
    return get_tutor_modes()


@router.post("/ask", response_model=TutorAskResponse)
def ask_personalized_tutor(
    payload: TutorAskRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> TutorAskResponse:
    """Ask the AI Tutor a question grounded in uploaded study materials and student context."""
    return ask_tutor(db=db, student=current_student, payload=payload)


@router.post(
    "/messages/{message_id}/feedback",
    response_model=TutorFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_tutor_feedback(
    message_id: int,
    payload: TutorFeedbackCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> TutorFeedbackResponse:
    """Submit explicit student feedback on a tutor assistant message."""
    return submit_message_feedback(
        db=db,
        student=current_student,
        message_id=message_id,
        payload=payload,
    )


@router.get("/interactions/summary", response_model=LearningInteractionSummaryResponse)
def read_interactions_summary(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningInteractionSummaryResponse:
    """Return aggregated AI Tutor interaction metrics for the student's dashboard."""
    return get_learning_interaction_summary(db=db, student=current_student)
