"""Protected student profile and student detail endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.student import StudentProfileUpdate, StudentResponse
from backend.services.student_service import (
    ensure_student_profile,
    get_student_by_id,
    update_student_and_profile,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/students", tags=["Students"])


@router.get("/profile", response_model=StudentResponse)
def get_my_profile(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Retrieve the authenticated student's full details and learning profile."""
    ensure_student_profile(db, current_student)
    refreshed = get_student_by_id(db, current_student.id)
    assert refreshed is not None
    return StudentResponse.model_validate(refreshed)


@router.put("/profile", response_model=StudentResponse)
def update_my_profile(
    payload: StudentProfileUpdate,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Update the authenticated student's personal details and learning profile."""
    updated = update_student_and_profile(db, current_student, payload)
    return StudentResponse.model_validate(updated)


@router.get("/{student_id}", response_model=StudentResponse)
def get_student_details(
    student_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Retrieve student details with strict per-student authorization."""
    if current_student.id != student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access another student's record.",
        )

    student = get_student_by_id(db, student_id)
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student record not found.",
        )
    return StudentResponse.model_validate(student)
