"""FastAPI routes for Personalized Learning Resources Library and Recommendations."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.resource import (
    LearningResourceCreateRequest,
    LearningResourceListResponse,
    LearningResourceResponse,
    ResourceRecommendationsListResponse,
    SavedResourceActionResponse,
)
from backend.services.resource_recommendation_service import (
    get_personalized_resource_recommendations,
)
from backend.services.resource_service import (
    complete_resource,
    create_student_resource,
    get_resource_detail,
    list_resources,
    list_saved_resources,
    save_or_unsave_resource,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/resources", tags=["Learning Resources"])


@router.get("", response_model=LearningResourceListResponse)
def browse_resources(
    subject_id: int | None = Query(default=None),
    topic_id: int | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    search: str | None = Query(default=None),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningResourceListResponse:
    """Browse curated official resources and student-owned study materials."""
    return list_resources(
        db=db,
        student=current_student,
        subject_id=subject_id,
        topic_id=topic_id,
        difficulty=difficulty,
        search=search,
    )


@router.post("", response_model=LearningResourceResponse, status_code=status.HTTP_201_CREATED)
def add_custom_resource(
    payload: LearningResourceCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningResourceResponse:
    """Add a student-supplied learning resource (labeled custom & unverified)."""
    return create_student_resource(db=db, student=current_student, payload=payload)


@router.get("/recommendations", response_model=ResourceRecommendationsListResponse)
def read_resource_recommendations(
    refresh: bool = Query(default=True),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ResourceRecommendationsListResponse:
    """Get personalized resource recommendations combining priorities and Phase 3 RAG."""
    return get_personalized_resource_recommendations(
        db=db,
        student=current_student,
        refresh=refresh,
    )


@router.get("/saved", response_model=LearningResourceListResponse)
def read_saved_resources(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningResourceListResponse:
    """List resources bookmarked by the authenticated student."""
    return list_saved_resources(db=db, student=current_student)


@router.get("/{resource_id}", response_model=LearningResourceResponse)
def read_single_resource(
    resource_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> LearningResourceResponse:
    """Fetch a curated or owned learning resource."""
    return get_resource_detail(db=db, student=current_student, resource_id=resource_id)


@router.post("/{resource_id}/save", response_model=SavedResourceActionResponse)
def bookmark_resource(
    resource_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> SavedResourceActionResponse:
    """Save/bookmark a learning resource."""
    return save_or_unsave_resource(db=db, student=current_student, resource_id=resource_id, save=True)


@router.delete("/{resource_id}/save", response_model=SavedResourceActionResponse)
def unbookmark_resource(
    resource_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> SavedResourceActionResponse:
    """Remove a resource from saved bookmarks."""
    return save_or_unsave_resource(db=db, student=current_student, resource_id=resource_id, save=False)


@router.post("/{resource_id}/complete", response_model=SavedResourceActionResponse)
def mark_resource_completed(
    resource_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> SavedResourceActionResponse:
    """Mark a learning resource as studied/completed."""
    return complete_resource(db=db, student=current_student, resource_id=resource_id)
