"""Server-accounted Study Timer, Abandoned Session Guard, Manual Logging, and Progress Overview."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.academic_goal import AcademicGoal
from backend.models.learning_resource import SavedResource
from backend.models.practice import PracticeSession
from backend.models.revision import RevisionHistory, RevisionSchedule
from backend.models.student import Student
from backend.models.study_plan import StudyPlan, StudyPlanActivity
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic
from backend.schemas.study_session import (
    StudyProgressOverviewResponse,
    StudySessionCompleteRequest,
    StudySessionManualRequest,
    StudySessionResponse,
    StudySessionStartRequest,
    StudySessionSummaryResponse,
)
from backend.services.study_planner_service import (
    daily_budget_for_date,
    get_or_create_availability,
    student_today,
)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_owned_session(db: Session, student: Student, session_id: int) -> StudySession:
    sess = db.query(StudySession).filter(StudySession.id == session_id).first()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study session not found.")
    if sess.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this study session.",
        )
    return sess


def _validate_session_refs(
    db: Session,
    student: Student,
    subject_id: int | None,
    topic_id: int | None,
    activity_id: int | None,
) -> tuple[int | None, int | None, StudyPlanActivity | None]:
    act: StudyPlanActivity | None = None
    if activity_id is not None:
        act = db.query(StudyPlanActivity).filter(StudyPlanActivity.id == activity_id).first()
        if act is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked study activity not found.")
        if act.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot link study session to another student's activity.",
            )
        subject_id = subject_id if subject_id is not None else act.subject_id
        topic_id = topic_id if topic_id is not None else act.topic_id

    if subject_id is not None and db.query(Subject.id).filter(Subject.id == subject_id).first() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")
    if topic_id is not None:
        top = db.query(Topic).filter(Topic.id == topic_id).first()
        if top is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")
        if subject_id is not None and top.subject_id != subject_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Topic does not belong to subject.")
    return subject_id, topic_id, act


def _serialize_session(
    sess: StudySession,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
) -> StudySessionResponse:
    live_secs = sess.accumulated_seconds
    if sess.status == "active" and sess.last_resumed_at is not None:
        resumed = _as_utc(sess.last_resumed_at)
        assert resumed is not None
        live_secs += max(0, int((datetime.now(timezone.utc) - resumed).total_seconds()))
    return StudySessionResponse(
        id=sess.id,
        student_id=sess.student_id,
        subject_id=sess.subject_id,
        subject_name=subject_map.get(sess.subject_id) if sess.subject_id else None,
        topic_id=sess.topic_id,
        topic_name=topic_map.get(sess.topic_id) if sess.topic_id else None,
        activity_id=sess.activity_id,
        entry_mode=sess.entry_mode,
        status=sess.status,
        started_at=sess.started_at,
        last_resumed_at=sess.last_resumed_at,
        last_heartbeat_at=sess.last_heartbeat_at,
        ended_at=sess.ended_at,
        accumulated_seconds=sess.accumulated_seconds,
        duration_minutes=sess.duration_minutes,
        live_elapsed_seconds=live_secs,
        planned_minutes=sess.planned_minutes,
        was_confirmed=sess.was_confirmed,
        notes=sess.notes,
    )


def mark_stale_abandoned_sessions(db: Session, student: Student) -> int:
    """Auto-close unattended stale sessions after `study_session_abandonment_hours` without crediting idle time."""
    settings = get_settings()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.study_session_abandonment_hours)
    open_rows = (
        db.query(StudySession)
        .filter(
            StudySession.student_id == student.id,
            StudySession.entry_mode == "timer",
            StudySession.status.in_(["active", "paused"]),
        )
        .all()
    )
    closed = 0
    now = datetime.now(timezone.utc)
    for row in open_rows:
        last_touch = _as_utc(row.last_heartbeat_at or row.last_resumed_at or row.started_at)
        if last_touch is not None and last_touch < cutoff:
            # Do NOT credit idle hours since abandonment; freeze strictly at confirmed accumulated_seconds
            row.status = "abandoned"
            row.ended_at = last_touch
            row.last_resumed_at = None
            row.duration_minutes = max(0, row.accumulated_seconds // 60)
            row.was_confirmed = False
            closed += 1
    if closed:
        db.commit()
    return closed


def start_study_session(
    db: Session,
    student: Student,
    payload: StudySessionStartRequest,
) -> StudySessionResponse:
    """Start a server-timed study session preventing concurrent open timers for the same student."""
    mark_stale_abandoned_sessions(db, student)
    existing_open = (
        db.query(StudySession)
        .filter(
            StudySession.student_id == student.id,
            StudySession.entry_mode == "timer",
            StudySession.status.in_(["active", "paused"]),
        )
        .first()
    )
    if existing_open is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already have an active/paused study session (#{existing_open.id}). Pause or complete it first.",
        )

    subj_id, top_id, act = _validate_session_refs(
        db, student, payload.subject_id, payload.topic_id, payload.activity_id
    )
    now = datetime.now(timezone.utc)
    if act is not None and act.status == "pending":
        act.status = "in_progress"

    sess = StudySession(
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        activity_id=act.id if act else None,
        entry_mode="timer",
        status="active",
        started_at=now,
        last_resumed_at=now,
        last_heartbeat_at=now,
        accumulated_seconds=0,
        duration_minutes=0,
        planned_minutes=payload.planned_minutes or (act.estimated_minutes if act else None),
        was_confirmed=False,
        notes=payload.notes,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def pause_study_session(db: Session, student: Student, session_id: int) -> StudySessionResponse:
    """Pause an active study timer and bank bounded server elapsed seconds."""
    settings = get_settings()
    sess = _get_owned_session(db, student, session_id)
    if sess.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only an active timer session can be paused.")

    now = datetime.now(timezone.utc)
    resumed = _as_utc(sess.last_resumed_at or sess.started_at) or now
    elapsed = max(0, int((now - resumed).total_seconds()))
    max_segment = settings.study_session_abandonment_hours * 3600
    sess.accumulated_seconds += min(elapsed, max_segment)
    sess.duration_minutes = sess.accumulated_seconds // 60
    sess.last_resumed_at = None
    sess.last_heartbeat_at = now
    sess.status = "paused"
    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def resume_study_session(db: Session, student: Student, session_id: int) -> StudySessionResponse:
    """Resume a paused study timer."""
    sess = _get_owned_session(db, student, session_id)
    if sess.status != "paused":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only a paused timer session can be resumed.")
    now = datetime.now(timezone.utc)
    sess.status = "active"
    sess.last_resumed_at = now
    sess.last_heartbeat_at = now
    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def heartbeat_study_session(db: Session, student: Student, session_id: int) -> StudySessionResponse:
    """Record client keep-alive heartbeat on an active study session."""
    sess = _get_owned_session(db, student, session_id)
    if sess.status != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Heartbeat only applies to active sessions.")
    sess.last_heartbeat_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def complete_study_session(
    db: Session,
    student: Student,
    session_id: int,
    payload: StudySessionCompleteRequest,
) -> StudySessionResponse:
    """Finalize an active/paused/abandoned timer session, honoring explicit confirmation cleanly."""
    settings = get_settings()
    sess = _get_owned_session(db, student, session_id)
    if sess.status == "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Study session is already completed.")

    now = datetime.now(timezone.utc)
    if sess.status == "active" and sess.last_resumed_at is not None:
        resumed = _as_utc(sess.last_resumed_at) or now
        raw_delta = max(0, int((now - resumed).total_seconds()))
        grace_cap = settings.study_session_heartbeat_grace_minutes * 60
        last_hb = _as_utc(sess.last_heartbeat_at or resumed) or resumed
        # If unattended gap > abandonment hours and no confirmation override, reject blind idle inflation
        if (now - last_hb).total_seconds() > settings.study_session_abandonment_hours * 3600 and payload.confirmed_minutes is None:
            raw_delta = min(raw_delta, grace_cap)
        sess.accumulated_seconds += raw_delta

    if payload.confirmed_minutes is not None:
        final_minutes = payload.confirmed_minutes
    else:
        # Round fractional >=30s up cleanly so quick tests or short sessions preserve >=1 min when active
        final_minutes = (
            max(1, round(sess.accumulated_seconds / 60))
            if sess.accumulated_seconds > 0
            else 0
        )

    sess.duration_minutes = final_minutes
    sess.last_resumed_at = None
    sess.ended_at = now
    sess.status = "completed"
    sess.was_confirmed = True
    if payload.notes is not None:
        sess.notes = payload.notes

    if payload.mark_activity_completed and sess.activity_id is not None:
        act = db.query(StudyPlanActivity).filter(StudyPlanActivity.id == sess.activity_id).first()
        if act is not None and act.student_id == student.id:
            act.status = "completed"
            act.completed_at = now

    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def log_manual_study_session(
    db: Session,
    student: Student,
    payload: StudySessionManualRequest,
) -> StudySessionResponse:
    """Log completed offline study duration cleanly marked entry_mode='manual'."""
    subj_id, top_id, act = _validate_session_refs(
        db, student, payload.subject_id, payload.topic_id, payload.activity_id
    )
    now = datetime.now(timezone.utc)
    if payload.mark_activity_completed and act is not None:
        act.status = "completed"
        act.completed_at = now

    sess = StudySession(
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        activity_id=act.id if act else None,
        entry_mode="manual",
        status="completed",
        started_at=now - timedelta(minutes=payload.duration_minutes),
        ended_at=now,
        accumulated_seconds=payload.duration_minutes * 60,
        duration_minutes=payload.duration_minutes,
        planned_minutes=act.estimated_minutes if act else None,
        was_confirmed=True,
        notes=payload.notes,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_session(sess, subject_map, topic_map)


def list_study_sessions(db: Session, student: Student) -> list[StudySessionResponse]:
    mark_stale_abandoned_sessions(db, student)
    rows = (
        db.query(StudySession)
        .filter(StudySession.student_id == student.id)
        .order_by(StudySession.started_at.desc(), StudySession.id.desc())
        .limit(50)
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return [_serialize_session(r, subject_map, topic_map) for r in rows]


def get_study_session_summary(db: Session, student: Student) -> StudySessionSummaryResponse:
    """Aggregate real completed study sessions separating timer vs manual modes."""
    mark_stale_abandoned_sessions(db, student)
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    week_start = today - timedelta(days=6)

    rows = db.query(StudySession).filter(StudySession.student_id == student.id).all()
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}

    active_row = next((r for r in rows if r.status in ("active", "paused")), None)
    abandoned_cnt = sum(1 for r in rows if r.status == "abandoned")
    completed = [r for r in rows if r.status == "completed" and r.was_confirmed]

    today_timer = 0
    today_manual = 0
    week_total = 0
    for s in completed:
        s_date = (_as_utc(s.ended_at or s.started_at) or datetime.now(timezone.utc)).date()
        if s_date == today:
            if s.entry_mode == "timer":
                today_timer += s.duration_minutes
            else:
                today_manual += s.duration_minutes
        if s_date >= week_start:
            week_total += s.duration_minutes

    today_total = today_timer + today_manual
    daily_goal = daily_budget_for_date(avail, today) or (
        student.profile.daily_study_goal if student.profile else 60
    )

    feedback: list[str] = []
    if today_total < daily_goal:
        feedback.append(f"You have {daily_goal - today_total} minute(s) remaining toward today's {daily_goal}-minute goal.")
    else:
        feedback.append(f"Daily study time goal reached ({today_total}/{daily_goal} min). Note: study duration tracks effort, not topic mastery.")
    if abandoned_cnt > 0:
        feedback.append(f"{abandoned_cnt} stale/abandoned timer session(s) detected and excluded from unconfirmed hours.")

    return StudySessionSummaryResponse(
        today_confirmed_minutes=today_total,
        today_timer_minutes=today_timer,
        today_manual_minutes=today_manual,
        week_confirmed_minutes=week_total,
        weekly_target_minutes=avail.weekly_target_minutes,
        daily_goal_minutes=daily_goal,
        active_session=_serialize_session(active_row, subject_map, topic_map) if active_row else None,
        abandoned_sessions_count=abandoned_cnt,
        total_sessions_completed=len(completed),
        feedback_messages=feedback,
    )


def get_study_progress_overview(db: Session, student: Student) -> StudyProgressOverviewResponse:
    """Compute unified persisted Phase 4 progress analytics without fabricated metrics."""
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    session_sum = get_study_session_summary(db, student)

    acts = (
        db.query(StudyPlanActivity)
        .join(StudyPlan, StudyPlan.id == StudyPlanActivity.plan_id)
        .filter(StudyPlanActivity.student_id == student.id, StudyPlan.status == "active")
        .order_by(StudyPlanActivity.scheduled_date.asc(), StudyPlanActivity.slot_order.asc())
        .all()
    )
    planned_week = sum(
        a.estimated_minutes for a in acts if today - timedelta(days=6) <= a.scheduled_date <= today + timedelta(days=6)
    )
    completed_acts = sum(1 for a in acts if a.status == "completed")
    pending_acts = sum(1 for a in acts if a.status in ("pending", "in_progress"))
    missed_acts = sum(1 for a in acts if a.status == "missed" or (a.status == "pending" and a.scheduled_date < today))

    goals = db.query(AcademicGoal).filter(AcademicGoal.student_id == student.id).all()
    active_goals = [g for g in goals if g.status == "active"]
    completed_goals = [g for g in goals if g.status == "completed"]
    avg_goal_prog = round(sum(g.progress_percentage for g in goals) / len(goals), 1) if goals else 0.0

    prac_done = (
        db.query(PracticeSession)
        .filter(PracticeSession.student_id == student.id, PracticeSession.status == "completed")
        .count()
    )
    rev_done = db.query(RevisionHistory).filter(RevisionHistory.student_id == student.id).count()
    rev_due = (
        db.query(RevisionSchedule)
        .filter(
            RevisionSchedule.student_id == student.id,
            RevisionSchedule.is_active.is_(True),
            RevisionSchedule.next_review_date <= today,
        )
        .count()
    )
    res_done = (
        db.query(SavedResource)
        .filter(SavedResource.student_id == student.id, SavedResource.is_completed.is_(True))
        .count()
    )

    next_act_obj = next((a for a in acts if a.status in ("pending", "in_progress") and a.scheduled_date >= today), None)
    next_act_str = (
        f"{next_act_obj.title} ({next_act_obj.estimated_minutes} min on {next_act_obj.scheduled_date.isoformat()})"
        if next_act_obj
        else "Generate a study plan or start an adaptive practice session."
    )

    highlights: list[str] = []
    if acts:
        highlights.append(f"You completed {completed_acts} of {len(acts)} planned study activities.")
    if rev_due > 0:
        highlights.append(f"{rev_due} topic revision(s) due or overdue today.")
    highlights.append(f"Next recommended activity: {next_act_str}")

    return StudyProgressOverviewResponse(
        planned_study_minutes_week=planned_week,
        completed_study_minutes_week=session_sum.week_confirmed_minutes,
        weekly_target_minutes=avail.weekly_target_minutes,
        daily_goal_minutes=session_sum.daily_goal_minutes,
        completed_study_minutes_today=session_sum.today_confirmed_minutes,
        completed_activities_count=completed_acts,
        pending_activities_count=pending_acts,
        missed_activities_count=missed_acts,
        active_goals_count=len(active_goals),
        completed_goals_count=len(completed_goals),
        average_goal_progress=avg_goal_prog,
        practice_sessions_completed=prac_done,
        revisions_completed_count=rev_done,
        revisions_due_count=rev_due,
        resources_completed_count=res_done,
        next_recommended_activity=next_act_str,
        feedback_highlights=highlights,
    )
