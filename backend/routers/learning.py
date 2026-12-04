"""FastAPI routes for extended learning profiles, performance analytics, and recommendations."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.learning import (
    LearningProfileResponse,
    LearningProfileUpdate,
    PerformanceOverviewResponse,
    SubjectPerformanceItem,
    TopicPerformanceItem,
)
from backend.schemas.recommendation import RecommendationsResponse
from backend.services.performance_service import compute_student_performance
from backend.services.recommendation_service import refresh_student_recommendations
from backend.services.student_service import (
    build_learning_profile_payload,
    ensure_student_profile,
    get_student_by_id,
    update_student_and_profile,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/learning", tags=["Learning & Personalization"])


@router.get("/profile", response_model=LearningProfileResponse)
def get_learning_profile(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningProfileResponse:
    """Retrieve the student's extended learning profile and completion percentage."""
    ensure_student_profile(db, current_student)
    refreshed = get_student_by_id(db, current_student.id)
    assert refreshed is not None
    return LearningProfileResponse(**build_learning_profile_payload(refreshed))


@router.put("/profile", response_model=LearningProfileResponse)
def update_learning_profile(
    payload: LearningProfileUpdate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningProfileResponse:
    """Update extended learning profile fields and refresh personalized recommendations."""
    updated = update_student_and_profile(db, current_student, payload)
    refresh_student_recommendations(db, updated)
    return LearningProfileResponse(**build_learning_profile_payload(updated))


@router.get("/performance", response_model=PerformanceOverviewResponse)
def get_learning_performance(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> PerformanceOverviewResponse:
    """Retrieve overall, subject-wise, topic-wise, and difficulty-wise student analytics."""
    ensure_student_profile(db, current_student)
    return PerformanceOverviewResponse(**compute_student_performance(db, current_student))


@router.get("/performance/subjects", response_model=list[SubjectPerformanceItem])
def get_subject_performance(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[SubjectPerformanceItem]:
    """Retrieve subject-wise performance metrics for the logged-in student."""
    perf = compute_student_performance(db, current_student)
    return [SubjectPerformanceItem(**item) for item in perf["subject_performance"]]


@router.get("/performance/topics", response_model=list[TopicPerformanceItem])
def get_topic_performance(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[TopicPerformanceItem]:
    """Retrieve topic-wise performance metrics for assessed topics only."""
    perf = compute_student_performance(db, current_student)
    return [TopicPerformanceItem(**item) for item in perf["topic_performance"]]


@router.get("/recommendations", response_model=RecommendationsResponse)
def get_learning_recommendations(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> RecommendationsResponse:
    """Generate and retrieve up-to-date personalized learning recommendations."""
    ensure_student_profile(db, current_student)
    refreshed = get_student_by_id(db, current_student.id)
    assert refreshed is not None
    rec_payload = refresh_student_recommendations(db, refreshed)
    return RecommendationsResponse(**rec_payload)
