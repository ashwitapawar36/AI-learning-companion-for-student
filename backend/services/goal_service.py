"""Academic Goal CRUD and deterministic category-aware progress computation."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.academic_goal import AcademicGoal
from backend.models.learning_resource import LearningResource, SavedResource
from backend.models.practice import PracticeSession
from backend.models.student import Student
from backend.models.study_plan import StudyPlanActivity
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic
from backend.schemas.goal import (
    AcademicGoalCreateRequest,
    AcademicGoalListResponse,
    AcademicGoalResponse,
    AcademicGoalUpdateRequest,
)
from backend.services.performance_service import compute_student_performance


def _validate_subject_and_topic(
    db: Session,
    subject_id: int,
    topic_id: int | None,
) -> tuple[Subject, Topic | None]:
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Subject {subject_id} not found.",
        )
    topic: Topic | None = None
    if topic_id is not None:
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if topic is None or topic.subject_id != subject.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to the selected subject.",
            )
    return subject, topic


def get_owned_goal(db: Session, student: Student, goal_id: int) -> AcademicGoal:
    """Fetch an AcademicGoal strictly verifying ownership."""
    goal = db.query(AcademicGoal).filter(AcademicGoal.id == goal_id).first()
    if goal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic goal not found.",
        )
    if goal.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this academic goal.",
        )
    return goal


def compute_goal_progress(
    db: Session,
    student: Student,
    goal: AcademicGoal,
    perf_cache: dict | None = None,
) -> tuple[float, str, str]:
    """Compute goal progress strictly from real relevant evidence without equating time to mastery."""
    if goal.manual_completed or goal.status == "completed":
        source = "manual_completed" if goal.manual_completed else goal.progress_source
        return 100.0, source, "Marked completed."

    # 1. Explicit target_minutes goal tracks confirmed study sessions only
    if goal.target_minutes is not None and goal.target_minutes > 0:
        session_q = db.query(StudySession).filter(
            StudySession.student_id == student.id,
            StudySession.status == "completed",
            StudySession.was_confirmed.is_(True),
            StudySession.subject_id == goal.subject_id,
        )
        if goal.topic_id is not None:
            session_q = session_q.filter(StudySession.topic_id == goal.topic_id)
        total_min = sum(s.duration_minutes for s in session_q.all())
        pct = round(min(100.0, (total_min / goal.target_minutes) * 100.0), 1)
        return (
            pct,
            "auto_calculated",
            f"Confirmed study sessions: {total_min}/{goal.target_minutes} min (tracks duration, not mastery).",
        )

    # 2. Assessment score / mastery / exam prep goals rely strictly on diagnostic assessment results
    if goal.category in ("improve_score", "improve_subject", "exam_prep"):
        perf = perf_cache if perf_cache is not None else compute_student_performance(db, student)
        target = goal.target_score if goal.target_score is not None else 75.0
        measured: float | None = None
        label = "subject"
        if goal.topic_id is not None:
            label = "topic"
            for tp in perf.get("topic_performance", []):
                if tp.get("topic_id") == goal.topic_id and tp.get("questions_attempted", 0) > 0:
                    measured = float(tp["accuracy_percentage"])
                    break
        else:
            for sp in perf.get("subject_performance", []):
                if sp.get("subject_id") == goal.subject_id and sp.get("assessments_completed", 0) > 0:
                    measured = float(sp["average_score_percentage"])
                    break

        if measured is None:
            return (
                0.0,
                "auto_calculated",
                f"No completed diagnostic assessments for this {label} yet (target {target:.0f}%).",
            )
        pct = round(min(100.0, (measured / max(1.0, target)) * 100.0), 1)
        return (
            pct,
            "auto_calculated",
            f"Measured {label} score {measured:.1f}% toward {target:.0f}% target.",
        )

    # 3. Complete materials goal relies on completed saved resources in scope
    if goal.category == "complete_materials":
        res_q = (
            db.query(SavedResource)
            .join(LearningResource, LearningResource.id == SavedResource.resource_id)
            .filter(
                SavedResource.student_id == student.id,
                LearningResource.subject_id == goal.subject_id,
                LearningResource.is_active.is_(True),
            )
        )
        if goal.topic_id is not None:
            res_q = res_q.filter(LearningResource.topic_id == goal.topic_id)
        rows = res_q.all()
        if not rows:
            avail_cnt = (
                db.query(LearningResource)
                .filter(
                    LearningResource.subject_id == goal.subject_id,
                    LearningResource.is_active.is_(True),
                )
                .count()
            )
            return (
                0.0,
                "auto_calculated",
                f"0 resources completed yet ({avail_cnt} matching resources in library).",
            )
        done = sum(1 for r in rows if r.is_completed)
        pct = round((done / len(rows)) * 100.0, 1)
        return pct, "auto_calculated", f"Completed {done} of {len(rows)} saved learning resource(s)."

    # 4. Complete topic / revise subject / learn concept -> scheduled activities + completed practice sessions
    act_q = db.query(StudyPlanActivity).filter(
        StudyPlanActivity.student_id == student.id,
        StudyPlanActivity.subject_id == goal.subject_id,
    )
    if goal.topic_id is not None:
        act_q = act_q.filter(StudyPlanActivity.topic_id == goal.topic_id)
    activities = act_q.all()
    if activities:
        completed_act = sum(1 for a in activities if a.status == "completed")
        pct = round((completed_act / len(activities)) * 100.0, 1)
        return (
            pct,
            "auto_calculated",
            f"Completed {completed_act} of {len(activities)} planned study activities.",
        )

    prac_q = db.query(PracticeSession).filter(
        PracticeSession.student_id == student.id,
        PracticeSession.subject_id == goal.subject_id,
        PracticeSession.status == "completed",
    )
    if goal.topic_id is not None:
        prac_q = prac_q.filter(PracticeSession.topic_id == goal.topic_id)
    prac_cnt = prac_q.count()
    if prac_cnt > 0:
        pct = round(min(100.0, prac_cnt * 33.3), 1)
        return pct, "auto_calculated", f"Completed {prac_cnt} practice session(s) on target scope."

    return 0.0, "auto_calculated", "No planned activities or practice sessions completed for this goal yet."


def _serialize_goal(
    db: Session,
    student: Student,
    goal: AcademicGoal,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
    perf_cache: dict | None = None,
) -> AcademicGoalResponse:
    pct, source, explanation = compute_goal_progress(db, student, goal, perf_cache=perf_cache)
    goal.progress_percentage = pct
    goal.progress_source = source
    return AcademicGoalResponse(
        id=goal.id,
        student_id=goal.student_id,
        subject_id=goal.subject_id,
        subject_name=subject_map.get(goal.subject_id),
        topic_id=goal.topic_id,
        topic_name=topic_map.get(goal.topic_id) if goal.topic_id else None,
        title=goal.title,
        description=goal.description,
        category=goal.category,
        target_date=goal.target_date,
        target_score=goal.target_score,
        target_minutes=goal.target_minutes,
        priority=goal.priority,
        progress_percentage=pct,
        progress_source=source,
        progress_explanation=explanation,
        manual_completed=goal.manual_completed,
        status=goal.status,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
    )


def create_goal(
    db: Session,
    student: Student,
    payload: AcademicGoalCreateRequest,
) -> AcademicGoalResponse:
    """Create a validated academic goal owned by the authenticated student."""
    subj, top = _validate_subject_and_topic(db, payload.subject_id, payload.topic_id)
    goal = AcademicGoal(
        student_id=student.id,
        subject_id=subj.id,
        topic_id=top.id if top else None,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        target_date=payload.target_date,
        target_score=payload.target_score,
        target_minutes=payload.target_minutes,
        priority=payload.priority,
        status="active",
    )
    db.add(goal)
    db.flush()
    resp = _serialize_goal(
        db,
        student,
        goal,
        {subj.id: subj.name},
        {top.id: top.name} if top else {},
    )
    db.commit()
    db.refresh(goal)
    return resp


def list_goals(
    db: Session,
    student: Student,
    status_filter: str | None = None,
) -> AcademicGoalListResponse:
    """List academic goals owned by the student with recalculated progress."""
    query = db.query(AcademicGoal).filter(AcademicGoal.student_id == student.id)
    if status_filter:
        query = query.filter(AcademicGoal.status == status_filter)
    rows = query.order_by(AcademicGoal.created_at.desc(), AcademicGoal.id.desc()).all()
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    perf_cache = compute_student_performance(db, student)
    items = [
        _serialize_goal(db, student, g, subject_map, topic_map, perf_cache=perf_cache)
        for g in rows
    ]
    db.commit()
    return AcademicGoalListResponse(goals=items, total_count=len(items))


def get_goal_detail(db: Session, student: Student, goal_id: int) -> AcademicGoalResponse:
    """Return a single owned academic goal with up-to-date progress."""
    goal = get_owned_goal(db, student, goal_id)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    resp = _serialize_goal(db, student, goal, subject_map, topic_map)
    db.commit()
    return resp


def update_goal(
    db: Session,
    student: Student,
    goal_id: int,
    payload: AcademicGoalUpdateRequest,
) -> AcademicGoalResponse:
    """Edit, pause, resume, or complete an owned academic goal."""
    goal = get_owned_goal(db, student, goal_id)
    if "topic_id" in payload.model_fields_set:
        _validate_subject_and_topic(db, goal.subject_id, payload.topic_id)
        goal.topic_id = payload.topic_id
    if payload.title is not None:
        goal.title = payload.title
    if "description" in payload.model_fields_set:
        goal.description = payload.description
    if payload.category is not None:
        goal.category = payload.category
    if "target_date" in payload.model_fields_set:
        goal.target_date = payload.target_date
    if "target_score" in payload.model_fields_set:
        goal.target_score = payload.target_score
    if "target_minutes" in payload.model_fields_set:
        goal.target_minutes = payload.target_minutes
    if payload.priority is not None:
        goal.priority = payload.priority
    if payload.manual_completed is not None:
        goal.manual_completed = payload.manual_completed
        if payload.manual_completed:
            goal.status = "completed"
    if payload.status is not None:
        goal.status = payload.status
        if payload.status == "completed":
            goal.manual_completed = True
        elif payload.status in ("active", "paused") and payload.manual_completed is None:
            goal.manual_completed = False

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    resp = _serialize_goal(db, student, goal, subject_map, topic_map)
    db.commit()
    db.refresh(goal)
    return resp


def delete_goal(db: Session, student: Student, goal_id: int) -> dict[str, str | int]:
    """Delete an owned academic goal cleanly."""
    goal = get_owned_goal(db, student, goal_id)
    title = goal.title
    db.delete(goal)
    db.commit()
    return {"message": f"Deleted academic goal '{title}'.", "goal_id": goal_id}
