"""Deduplicated, timezone-aware In-App Study Reminders service."""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.academic_goal import AcademicGoal
from backend.models.reminder import StudyReminder
from backend.models.revision import RevisionSchedule
from backend.models.student import Student
from backend.models.study_plan import StudyPlan, StudyPlanActivity
from backend.models.subject import Topic
from backend.schemas.reminder import (
    StudyReminderListResponse,
    StudyReminderResponse,
    StudyReminderUpdateRequest,
)
from backend.services.study_planner_service import get_or_create_availability, student_today
from backend.services.study_session_service import get_study_session_summary


def _date_to_utc_dt(d: date) -> datetime:
    return datetime.combine(d, time(hour=18, minute=0), tzinfo=timezone.utc)


def _upsert_dedup_reminder(
    db: Session,
    student_id: int,
    dedup_key: str,
    reminder_type: str,
    reference_type: str,
    reference_id: int | None,
    title: str,
    message: str,
    due_at: datetime,
    is_overdue: bool,
) -> None:
    existing = (
        db.query(StudyReminder)
        .filter(StudyReminder.student_id == student_id, StudyReminder.dedup_key == dedup_key)
        .first()
    )
    if existing is not None:
        # Never recreate or reactivate reminders dismissed/completed by the student
        if existing.status in ("dismissed", "completed"):
            return
        existing.title = title[:220]
        existing.message = message
        existing.due_at = due_at
        existing.is_overdue = is_overdue
        return

    db.add(
        StudyReminder(
            student_id=student_id,
            reminder_type=reminder_type,
            dedup_key=dedup_key,
            reference_type=reference_type,
            reference_id=reference_id,
            title=title[:220],
            message=message,
            due_at=due_at,
            is_overdue=is_overdue,
            status="active",
        )
    )


def sync_and_list_reminders(db: Session, student: Student) -> StudyReminderListResponse:
    """Generate/update active in-app reminders without duplicating or overriding dismissed ones."""
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    topic_map = {t.id: t.name for t in db.query(Topic).all()}

    # 1. Upcoming & overdue study plan activities
    acts = (
        db.query(StudyPlanActivity)
        .join(StudyPlan, StudyPlan.id == StudyPlanActivity.plan_id)
        .filter(
            StudyPlanActivity.student_id == student.id,
            StudyPlan.status == "active",
            StudyPlanActivity.status.in_(["pending", "missed"]),
            StudyPlanActivity.scheduled_date <= today + timedelta(days=1),
        )
        .all()
    )
    for act in acts:
        overdue = act.scheduled_date < today or act.status == "missed"
        r_type = "overdue_activity" if overdue else "upcoming_activity"
        _upsert_dedup_reminder(
            db=db,
            student_id=student.id,
            dedup_key=f"activity:{act.id}:{r_type}",
            reminder_type=r_type,
            reference_type="study_plan_activity",
            reference_id=act.id,
            title=("Overdue Study Activity: " if overdue else "Scheduled Study Activity: ") + act.title[:160],
            message=f"Scheduled for {act.scheduled_date.isoformat()} ({act.estimated_minutes} min).",
            due_at=_date_to_utc_dt(act.scheduled_date),
            is_overdue=overdue,
        )

    # 2. Due / overdue spaced repetition revisions
    revs = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.student_id == student.id,
            RevisionSchedule.is_active.is_(True),
            RevisionSchedule.next_review_date <= today + timedelta(days=1),
        )
        .all()
    )
    for rev in revs:
        t_name = topic_map.get(rev.topic_id, f"Topic #{rev.topic_id}")
        overdue = rev.next_review_date < today
        _upsert_dedup_reminder(
            db=db,
            student_id=student.id,
            dedup_key=f"revision:{rev.id}:{rev.next_review_date.isoformat()}",
            reminder_type="revision_due",
            reference_type="revision_schedule",
            reference_id=rev.id,
            title=f"{'Overdue ' if overdue else ''}Revision Due: {t_name}",
            message=f"Spaced repetition review date: {rev.next_review_date.isoformat()}.",
            due_at=_date_to_utc_dt(rev.next_review_date),
            is_overdue=overdue,
        )

    # 3. Upcoming examination dates (<= 7 days)
    for ex in (avail.exam_dates or []):
        try:
            ex_d = date.fromisoformat(str(ex.get("exam_date")))
        except ValueError:
            continue
        days_left = (ex_d - today).days
        if 0 <= days_left <= 7:
            ex_name = str(ex.get("exam_name") or "Examination")
            _upsert_dedup_reminder(
                db=db,
                student_id=student.id,
                dedup_key=f"exam:{ex.get('subject_id')}:{ex_d.isoformat()}",
                reminder_type="exam_upcoming",
                reference_type="exam_date",
                reference_id=ex.get("subject_id"),
                title=f"Upcoming Exam in {days_left} day(s): {ex_name}",
                message=f"Scheduled exam on {ex_d.isoformat()}. Prioritize high-yield revision and practice.",
                due_at=_date_to_utc_dt(ex_d),
                is_overdue=False,
            )

    # 4. Active goal deadlines (<= 7 days)
    goals = (
        db.query(AcademicGoal)
        .filter(
            AcademicGoal.student_id == student.id,
            AcademicGoal.status == "active",
            AcademicGoal.target_date.is_not(None),
            AcademicGoal.target_date <= today + timedelta(days=7),
        )
        .all()
    )
    for g in goals:
        assert g.target_date is not None
        overdue = g.target_date < today
        _upsert_dedup_reminder(
            db=db,
            student_id=student.id,
            dedup_key=f"goal:{g.id}:{g.target_date.isoformat()}",
            reminder_type="goal_deadline",
            reference_type="academic_goal",
            reference_id=g.id,
            title=f"Goal Deadline: {g.title}",
            message=f"Target date {g.target_date.isoformat()} — current progress {g.progress_percentage:.0f}%.",
            due_at=_date_to_utc_dt(g.target_date),
            is_overdue=overdue,
        )

    # 5. Weekly target check
    if avail.weekly_target_minutes > 0:
        summary = get_study_session_summary(db, student)
        if summary.week_confirmed_minutes < avail.weekly_target_minutes:
            rem_min = avail.weekly_target_minutes - summary.week_confirmed_minutes
            iso_year, iso_week, _ = today.isocalendar()
            _upsert_dedup_reminder(
                db=db,
                student_id=student.id,
                dedup_key=f"weekly:{iso_year}-W{iso_week}",
                reminder_type="weekly_target",
                reference_type="weekly_target",
                reference_id=None,
                title=f"Weekly Study Target: {rem_min} min remaining",
                message=f"Completed {summary.week_confirmed_minutes}/{avail.weekly_target_minutes} min over the past 7 days.",
                due_at=_date_to_utc_dt(today),
                is_overdue=False,
            )

    db.commit()
    rows = (
        db.query(StudyReminder)
        .filter(StudyReminder.student_id == student.id)
        .order_by(StudyReminder.is_overdue.desc(), StudyReminder.due_at.asc(), StudyReminder.id.asc())
        .all()
    )
    items = [StudyReminderResponse.model_validate(r) for r in rows]
    active = [r for r in items if r.status == "active"]
    overdue_cnt = sum(1 for r in active if r.is_overdue)
    return StudyReminderListResponse(
        reminders=active,
        active_count=len(active),
        overdue_count=overdue_cnt,
    )


def update_reminder_status(
    db: Session,
    student: Student,
    reminder_id: int,
    payload: StudyReminderUpdateRequest,
) -> StudyReminderResponse:
    """Dismiss or complete an active in-app reminder belonging to the student."""
    rem = db.query(StudyReminder).filter(StudyReminder.id == reminder_id).first()
    if rem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    if rem.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this reminder.",
        )

    now = datetime.now(timezone.utc)
    rem.status = payload.status
    if payload.status == "dismissed":
        rem.dismissed_at = now
    elif payload.status == "completed":
        rem.completed_at = now
    db.commit()
    db.refresh(rem)
    return StudyReminderResponse.model_validate(rem)
