"""FastAPI routes for browsing academic subjects and topics."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.subject import SubjectSummaryResponse, SubjectTopicsResponse
from backend.services.subject_service import list_active_subjects, list_subject_topics
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/subjects", tags=["Subjects & Topics"])


@router.get("", response_model=list[SubjectSummaryResponse])
def get_subjects(
    _: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[SubjectSummaryResponse]:
    """List all active academic subjects (including demonstration subjects)."""
    return [SubjectSummaryResponse(**item) for item in list_active_subjects(db)]


@router.get("/{subject_id}/topics", response_model=SubjectTopicsResponse)
def get_subject_topics(
    subject_id: int,
    _: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> SubjectTopicsResponse:
    """List ordered topics, prerequisites, and question counts for a subject."""
    subject, topics = list_subject_topics(db, subject_id)
    summary = next(
        (item for item in list_active_subjects(db) if item["id"] == subject.id),
        {
            "id": subject.id,
            "name": subject.name,
            "description": subject.description,
            "academic_level": subject.academic_level,
            "is_demo": subject.is_demo,
            "is_active": subject.is_active,
            "topic_count": len(topics),
            "question_count": sum(t["question_counts"]["total"] for t in topics),
        },
    )
    return SubjectTopicsResponse(
        subject=SubjectSummaryResponse(**summary),
        topics=topics,
    )
