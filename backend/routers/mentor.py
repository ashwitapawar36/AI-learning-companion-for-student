"""FastAPI routes for the Phase 5 Intelligent AI Mentor, Check-Ins, Strategy & Learning Path."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.mentor import (
    AdaptiveTeachingStrategyResponse,
    MentorOverviewResponse,
    MentorRecommendationResponse,
    MentorRecommendationUpdateRequest,
    MentorSummaryResponse,
    PersonalizedLearningPathResponse,
    StudentCheckInCreateRequest,
    StudentCheckInResponse,
    TeachingStrategyOverrideRequest,
)
from backend.services.mentor_service import (
    build_mentor_overview,
    create_student_checkin,
    delete_student_checkin,
    generate_mentor_coaching_summary,
    list_student_checkins,
    set_teaching_strategy_override,
    update_mentor_recommendation_status,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/mentor", tags=["AI Mentor"])


@router.get("/overview", response_model=MentorOverviewResponse)
def read_mentor_overview(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> MentorOverviewResponse:
    """Return consolidated learning state, difficulty indicators, strategy, recommendations, and learning path."""
    return build_mentor_overview(db=db, student=current_student)


@router.post("/summary", response_model=MentorSummaryResponse)
def post_mentor_summary(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> MentorSummaryResponse:
    """Generate an optional natural-language coaching summary via Ollama with deterministic fallback."""
    return generate_mentor_coaching_summary(db=db, student=current_student)


@router.get("/learning-path", response_model=PersonalizedLearningPathResponse)
def read_mentor_learning_path(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PersonalizedLearningPathResponse:
    """Return prerequisite-ordered personalized learning path across curriculum topics."""
    return build_mentor_overview(db=db, student=current_student).learning_path


@router.get("/strategy", response_model=AdaptiveTeachingStrategyResponse)
def read_mentor_strategy(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AdaptiveTeachingStrategyResponse:
    """Return current adaptive teaching strategy (including active student override if any)."""
    return build_mentor_overview(db=db, student=current_student).teaching_strategy


@router.put("/strategy", response_model=AdaptiveTeachingStrategyResponse)
def put_mentor_strategy(
    payload: TeachingStrategyOverrideRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AdaptiveTeachingStrategyResponse:
    """Override automatic teaching strategy selection or restore `auto`."""
    return set_teaching_strategy_override(db=db, student=current_student, payload=payload)


@router.get("/check-ins", response_model=list[StudentCheckInResponse])
def read_mentor_checkins(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[StudentCheckInResponse]:
    """List saved optional check-in records owned by the authenticated student."""
    return list_student_checkins(db=db, student=current_student)


@router.post("/check-ins", response_model=StudentCheckInResponse, status_code=status.HTTP_201_CREATED)
def post_mentor_checkin(
    payload: StudentCheckInCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudentCheckInResponse:
    """Submit an optional private cognitive/mood check-in to adapt mentoring guidance."""
    return create_student_checkin(db=db, student=current_student, payload=payload)


@router.delete("/check-ins/{checkin_id}")
def delete_single_mentor_checkin(
    checkin_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete a specific owned check-in entry."""
    return delete_student_checkin(db=db, student=current_student, checkin_id=checkin_id)


@router.delete("/check-ins")
def delete_all_mentor_checkins(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Clear all stored optional check-in records for the authenticated student."""
    return delete_student_checkin(db=db, student=current_student, checkin_id=None)


@router.patch("/recommendations/{recommendation_id}", response_model=MentorRecommendationResponse)
def patch_mentor_recommendation(
    recommendation_id: int,
    payload: MentorRecommendationUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> MentorRecommendationResponse:
    """Dismiss or mark completed an owned mentor recommendation."""
    return update_mentor_recommendation_status(
        db=db,
        student=current_student,
        recommendation_id=recommendation_id,
        payload=payload,
    )
