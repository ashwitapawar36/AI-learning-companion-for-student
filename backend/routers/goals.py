"""FastAPI routes for student-owned Academic Goals."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.goal import (
    AcademicGoalCreateRequest,
    AcademicGoalListResponse,
    AcademicGoalResponse,
    AcademicGoalUpdateRequest,
)
from backend.services.goal_service import (
    create_goal,
    delete_goal,
    get_goal_detail,
    list_goals,
    update_goal,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/goals", tags=["Academic Goals"])


@router.post("", response_model=AcademicGoalResponse, status_code=status.HTTP_201_CREATED)
def create_academic_goal(
    payload: AcademicGoalCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AcademicGoalResponse:
    """Create a new academic goal scoped strictly to the authenticated student."""
    return create_goal(db=db, student=current_student, payload=payload)


@router.get("", response_model=AcademicGoalListResponse)
def list_academic_goals(
    status_filter: str | None = Query(default=None),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AcademicGoalListResponse:
    """List owned academic goals with deterministic category-aware progress."""
    return list_goals(db=db, student=current_student, status_filter=status_filter)


@router.get("/{goal_id}", response_model=AcademicGoalResponse)
def get_academic_goal(
    goal_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AcademicGoalResponse:
    """Fetch one owned academic goal."""
    return get_goal_detail(db=db, student=current_student, goal_id=goal_id)


@router.patch("/{goal_id}", response_model=AcademicGoalResponse)
def patch_academic_goal(
    goal_id: int,
    payload: AcademicGoalUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> AcademicGoalResponse:
    """Edit, pause, resume, or complete an owned academic goal."""
    return update_goal(db=db, student=current_student, goal_id=goal_id, payload=payload)


@router.delete("/{goal_id}")
def remove_academic_goal(
    goal_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete an owned academic goal."""
    return delete_goal(db=db, student=current_student, goal_id=goal_id)
