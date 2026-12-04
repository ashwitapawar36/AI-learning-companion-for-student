"""Configurable Spaced Repetition Revision Scheduler with timezone-aware overdue tracking."""

from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.revision import RevisionHistory, RevisionSchedule
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.schemas.revision import (
    RevisionCompleteRequest,
    RevisionDashboardResponse,
    RevisionHistoryResponse,
    RevisionScheduleCreateRequest,
    RevisionScheduleResponse,
)
from backend.services.study_planner_service import get_or_create_availability, student_today


def _serialize_schedule(
    sched: RevisionSchedule,
    today: date,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
) -> RevisionScheduleResponse:
    days_overdue = max(0, (today - sched.next_review_date).days)
    return RevisionScheduleResponse(
        id=sched.id,
        student_id=sched.student_id,
        subject_id=sched.subject_id,
        subject_name=subject_map.get(sched.subject_id),
        topic_id=sched.topic_id,
        topic_name=topic_map.get(sched.topic_id),
        interval_step=sched.interval_step,
        current_interval_days=sched.current_interval_days,
        last_reviewed_at=sched.last_reviewed_at,
        next_review_date=sched.next_review_date,
        is_overdue=(sched.next_review_date < today),
        days_overdue=days_overdue,
        last_rating=sched.last_rating,
        repetition_count=sched.repetition_count,
        successful_recalls=sched.successful_recalls,
        is_active=sched.is_active,
    )


def enroll_or_schedule_topic_revision(
    db: Session,
    student: Student,
    payload: RevisionScheduleCreateRequest,
) -> RevisionScheduleResponse:
    """Create or return an active spaced-repetition schedule for a student-topic pair."""
    settings = get_settings()
    intervals = settings.parsed_revision_intervals
    topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
    if topic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")
    avail = get_or_create_availability(db, student)
    today = student_today(avail)

    sched = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.student_id == student.id,
            RevisionSchedule.topic_id == topic.id,
        )
        .first()
    )
    if sched is None:
        first_interval = intervals[0]
        next_d = payload.start_date or (today + timedelta(days=first_interval))
        sched = RevisionSchedule(
            student_id=student.id,
            subject_id=topic.subject_id,
            topic_id=topic.id,
            interval_step=0,
            current_interval_days=first_interval,
            next_review_date=next_d,
            is_active=True,
        )
        db.add(sched)
        db.commit()
        db.refresh(sched)

    subj = db.query(Subject.name).filter(Subject.id == sched.subject_id).first()
    return _serialize_schedule(
        sched,
        today,
        {sched.subject_id: subj[0]} if subj else {},
        {topic.id: topic.name},
    )


def compute_next_interval(current_step: int, rating: str, intervals: list[int]) -> tuple[int, int]:
    """Compute (next_step, next_interval_days) deterministically from recall rating."""
    max_step = len(intervals) - 1
    if rating == "Again":
        new_step = 0
    elif rating == "Hard":
        new_step = max(0, current_step - 1) if current_step > 0 else 0
    elif rating == "Good":
        new_step = min(max_step, current_step + 1)
    elif rating == "Easy":
        new_step = min(max_step, current_step + 2)
    else:
        new_step = current_step
    return new_step, intervals[new_step]


def get_revision_dashboard(
    db: Session,
    student: Student,
) -> RevisionDashboardResponse:
    """Return due today, overdue (prioritized, capped daily workload), and upcoming revisions."""
    settings = get_settings()
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    rows = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.student_id == student.id, RevisionSchedule.is_active.is_(True))
        .order_by(RevisionSchedule.next_review_date.asc(), RevisionSchedule.id.asc())
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    serialized = [_serialize_schedule(r, today, subject_map, topic_map) for r in rows]

    overdue_all = [r for r in serialized if r.is_overdue]
    due_today = [r for r in serialized if r.next_review_date == today]
    upcoming = [r for r in serialized if r.next_review_date > today]

    limit = settings.daily_revision_limit
    overdue_capped = overdue_all[:limit]
    remaining_cap = max(0, limit - len(overdue_capped))
    due_capped = due_today[:remaining_cap] if overdue_capped else due_today[:limit]

    note = (
        f"Showing up to {limit} daily review item(s) prioritized by overdue age "
        f"(intervals {settings.revision_intervals_days} days). Recall ratings act as study signals, not mastery proof."
    )
    if len(overdue_all) > limit:
        note = (
            f"Daily workload cap ({limit}) applied: {len(overdue_all) - len(overdue_capped)} older overdue topic(s) "
            "remain queued cleanly for upcoming days."
        )

    return RevisionDashboardResponse(
        due_today=due_capped,
        overdue=overdue_capped,
        upcoming=upcoming,
        daily_limit=limit,
        advisory_note=note,
    )


def complete_revision_review(
    db: Session,
    student: Student,
    revision_id: int,
    payload: RevisionCompleteRequest,
) -> RevisionScheduleResponse:
    """Record a revision review rating, advance interval schedule, and block duplicate same-cycle submits."""
    settings = get_settings()
    intervals = settings.parsed_revision_intervals
    sched = db.query(RevisionSchedule).filter(RevisionSchedule.id == revision_id).first()
    if sched is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revision schedule not found.")
    if sched.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to complete this revision.",
        )

    avail = get_or_create_availability(db, student)
    today = student_today(avail)

    # Prevent duplicate review submission within the same scheduled cycle / same UTC date
    cycle_date = sched.next_review_date
    if sched.last_reviewed_at is not None and sched.last_reviewed_at.date() == today:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This topic revision was already submitted today.",
        )

    prev_interval = sched.current_interval_days
    new_step, next_interval = compute_next_interval(sched.interval_step, payload.rating, intervals)
    next_date = today + timedelta(days=next_interval)

    history_row = RevisionHistory(
        schedule_id=sched.id,
        student_id=student.id,
        topic_id=sched.topic_id,
        completed_for_date=cycle_date,
        review_date=today,
        rating=payload.rating,
        previous_interval_days=prev_interval,
        next_interval_days=next_interval,
        notes=payload.notes,
    )
    db.add(history_row)

    sched.interval_step = new_step
    sched.current_interval_days = next_interval
    sched.last_reviewed_at = datetime.now(timezone.utc)
    sched.next_review_date = next_date
    sched.last_rating = payload.rating
    sched.repetition_count += 1
    if payload.rating in ("Good", "Easy"):
        sched.successful_recalls += 1

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate revision submission for the same scheduled cycle.",
        ) from exc

    db.refresh(sched)
    subj = db.query(Subject.name).filter(Subject.id == sched.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == sched.topic_id).first()
    return _serialize_schedule(
        sched,
        today,
        {sched.subject_id: subj[0]} if subj else {},
        {sched.topic_id: top[0]} if top else {},
    )


def list_revision_history(db: Session, student: Student) -> list[RevisionHistoryResponse]:
    """List past revision reviews owned by the authenticated student."""
    rows = (
        db.query(RevisionHistory)
        .filter(RevisionHistory.student_id == student.id)
        .order_by(RevisionHistory.review_date.desc(), RevisionHistory.id.desc())
        .all()
    )
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return [
        RevisionHistoryResponse(
            id=r.id,
            schedule_id=r.schedule_id,
            topic_id=r.topic_id,
            topic_name=topic_map.get(r.topic_id),
            completed_for_date=r.completed_for_date,
            review_date=r.review_date,
            rating=r.rating,
            previous_interval_days=r.previous_interval_days,
            next_interval_days=r.next_interval_days,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]
