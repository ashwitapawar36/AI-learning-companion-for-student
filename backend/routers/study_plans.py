"""FastAPI routes for Study Availability, Topic Priorities, Study Plans, and Adaptive Rescheduling."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.study_plan import (
    StudyAvailabilityResponse,
    StudyAvailabilityUpdateRequest,
    StudyPlanActivityResponse,
    StudyPlanActivityUpdateRequest,
    StudyPlanGenerateRequest,
    StudyPlanListResponse,
    StudyPlanRescheduleApplyRequest,
    StudyPlanReschedulePreviewResponse,
    StudyPlanResponse,
    TodayStudyPlanResponse,
    TopicPriorityItem,
)
from backend.services.rescheduling_service import (
    apply_reschedule_decision,
    preview_reschedule,
)
from backend.services.study_planner_service import (
    delete_study_plan,
    generate_study_plan,
    get_or_create_availability,
    get_owned_plan,
    get_today_study_plan,
    list_study_plans,
    serialize_availability,
    serialize_plan,
    update_availability,
    update_study_plan_activity,
)
from backend.services.topic_priority_service import compute_topic_priorities
from backend.utils.dependencies import get_current_student

router = APIRouter(tags=["Study Planner"])


@router.get("/api/study/availability", response_model=StudyAvailabilityResponse)
def read_study_availability(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyAvailabilityResponse:
    """Read current study availability synchronized with student_profiles.daily_study_goal."""
    avail = get_or_create_availability(db, current_student)
    return serialize_availability(current_student, avail)


@router.put("/api/study/availability", response_model=StudyAvailabilityResponse)
def put_study_availability(
    payload: StudyAvailabilityUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyAvailabilityResponse:
    """Configure weekly/weekend study availability, session caps, breaks, and exam dates."""
    return update_availability(db=db, student=current_student, payload=payload)


@router.get("/api/study-plans/priorities", response_model=list[TopicPriorityItem])
def read_topic_priorities(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[TopicPriorityItem]:
    """Return explainable weighted topic priorities for the authenticated student."""
    avail = get_or_create_availability(db, current_student)
    return compute_topic_priorities(db=db, student=current_student, availability=avail)


@router.post(
    "/api/study-plans/generate",
    response_model=StudyPlanResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_generate_study_plan(
    payload: StudyPlanGenerateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanResponse:
    """Generate a deterministic daily, weekly, custom, exam-prep, or revision study plan."""
    return generate_study_plan(db=db, student=current_student, payload=payload)


@router.get("/api/study-plans", response_model=StudyPlanListResponse)
def get_study_plans_list(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanListResponse:
    """List study plans owned by the authenticated student."""
    return list_study_plans(db=db, student=current_student)


@router.get("/api/study-plans/today", response_model=TodayStudyPlanResponse)
def read_today_study_plan(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> TodayStudyPlanResponse:
    """Fetch today's scheduled activities and overdue items across all active student plans."""
    return get_today_study_plan(db=db, student=current_student)


@router.patch("/api/study-plans/activities/{activity_id}", response_model=StudyPlanActivityResponse)
def patch_study_plan_activity(
    activity_id: int,
    payload: StudyPlanActivityUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanActivityResponse:
    """Mark completion/missed or manually edit a scheduled activity."""
    return update_study_plan_activity(
        db=db,
        student=current_student,
        activity_id=activity_id,
        payload=payload,
    )


@router.get("/api/study-plans/{plan_id}", response_model=StudyPlanResponse)
def read_study_plan_detail(
    plan_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanResponse:
    """Fetch full details and activities for one owned study plan."""
    plan = get_owned_plan(db, current_student, plan_id, with_activities=True)
    return serialize_plan(db, plan)


@router.post("/api/study-plans/{plan_id}/reschedule", response_model=StudyPlanReschedulePreviewResponse)
def post_preview_reschedule(
    plan_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanReschedulePreviewResponse:
    """Compute a non-destructive reschedule preview preserving completed & manual tasks."""
    return preview_reschedule(db=db, student=current_student, plan_id=plan_id)


@router.patch("/api/study-plans/{plan_id}", response_model=StudyPlanResponse)
def patch_apply_reschedule_decision(
    plan_id: int,
    payload: StudyPlanRescheduleApplyRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudyPlanResponse:
    """Accept or reject a previewed reschedule using optimistic version concurrency check."""
    return apply_reschedule_decision(
        db=db,
        student=current_student,
        plan_id=plan_id,
        payload=payload,
    )


@router.delete("/api/study-plans/{plan_id}")
def remove_study_plan(
    plan_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete an owned study plan."""
    return delete_study_plan(db=db, student=current_student, plan_id=plan_id)
