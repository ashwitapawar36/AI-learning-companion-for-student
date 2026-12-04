"""Deterministic Study Availability, Study Plan Generation, and Schedule Management."""

from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from backend.config import get_settings
from backend.models.academic_goal import AcademicGoal
from backend.models.document import Document
from backend.models.learning_resource import LearningResource
from backend.models.student import Student
from backend.models.study_plan import StudyAvailability, StudyPlan, StudyPlanActivity
from backend.models.subject import Subject, Topic
from backend.schemas.study_plan import (
    StudyAvailabilityResponse,
    StudyAvailabilityUpdateRequest,
    StudyPlanActivityResponse,
    StudyPlanActivityUpdateRequest,
    StudyPlanGenerateRequest,
    StudyPlanListResponse,
    StudyPlanResponse,
    StudyPlanSummaryResponse,
    TodayStudyPlanResponse,
)
from backend.services.ollama_service import check_ollama_health, generate_chat_completion
from backend.services.topic_priority_service import (
    compute_topic_priorities,
    safe_topological_topic_order,
)

_WEEKDAY_MAP = {0: "mon", 1: "tue", 2: "wed", 3: "thu", 4: "fri", 5: "sat", 6: "sun"}


def student_today(availability: StudyAvailability | None) -> date:
    """Return today's date in the student's configured IANA timezone cleanly."""
    tz_name = (availability.timezone_name if availability else "UTC") or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz).date()


def compute_max_weekly_capacity(avail: StudyAvailability) -> int:
    """Calculate total weekly minutes allowed across selected available days."""
    days = set(avail.available_days or [])
    weekdays = sum(1 for d in days if d in ("mon", "tue", "wed", "thu", "fri"))
    weekends = sum(1 for d in days if d in ("sat", "sun"))
    return weekdays * avail.weekday_minutes + weekends * avail.weekend_minutes


def daily_budget_for_date(avail: StudyAvailability, target_date: date) -> int:
    """Return effective study minutes available on `target_date` honoring breaks and unavailability."""
    day_code = _WEEKDAY_MAP[target_date.weekday()]
    if day_code not in set(avail.available_days or []):
        return 0
    if target_date.isoformat() in set(avail.unavailable_dates or []):
        return 0
    raw = avail.weekend_minutes if target_date.weekday() >= 5 else avail.weekday_minutes
    if raw <= 0:
        return 0
    if avail.breaks_count_toward_budget and avail.break_minutes > 0:
        # Account for breaks proportionally against configured session block length
        cycle = max(10, avail.max_session_minutes + avail.break_minutes)
        num_breaks = max(0, (raw // cycle))
        return max(0, raw - num_breaks * avail.break_minutes)
    return raw


def get_or_create_availability(db: Session, student: Student) -> StudyAvailability:
    """Fetch existing StudyAvailability or initialize cleanly from student_profiles.daily_study_goal."""
    avail = (
        db.query(StudyAvailability)
        .filter(StudyAvailability.student_id == student.id)
        .first()
    )
    if avail is not None:
        return avail

    daily_goal = student.profile.daily_study_goal if student.profile else 60
    weekend_default = min(720, max(daily_goal, int(daily_goal * 1.25)))
    avail = StudyAvailability(
        student_id=student.id,
        weekday_minutes=daily_goal,
        weekend_minutes=weekend_default,
        available_days=["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        preferred_sessions=["evening"],
        max_session_minutes=min(max(25, daily_goal), 45),
        break_minutes=5,
        breaks_count_toward_budget=False,
        weekly_target_minutes=daily_goal * 5 + weekend_default * 2,
        exam_dates=[],
        unavailable_dates=[],
        timezone_name="UTC",
    )
    db.add(avail)
    db.commit()
    db.refresh(avail)
    return avail


def serialize_availability(student: Student, avail: StudyAvailability) -> StudyAvailabilityResponse:
    """Serialize StudyAvailability together with profile daily_study_goal and capacity."""
    profile_goal = student.profile.daily_study_goal if student.profile else avail.weekday_minutes
    return StudyAvailabilityResponse(
        student_id=avail.student_id,
        weekday_minutes=avail.weekday_minutes,
        weekend_minutes=avail.weekend_minutes,
        profile_daily_study_goal=profile_goal,
        available_days=list(avail.available_days or []),
        preferred_sessions=list(avail.preferred_sessions or []),
        max_session_minutes=avail.max_session_minutes,
        break_minutes=avail.break_minutes,
        breaks_count_toward_budget=avail.breaks_count_toward_budget,
        weekly_target_minutes=avail.weekly_target_minutes,
        max_weekly_capacity_minutes=compute_max_weekly_capacity(avail),
        exam_dates=list(avail.exam_dates or []),
        unavailable_dates=list(avail.unavailable_dates or []),
        timezone_name=avail.timezone_name,
        updated_at=avail.updated_at,
    )


def update_availability(
    db: Session,
    student: Student,
    payload: StudyAvailabilityUpdateRequest,
) -> StudyAvailabilityResponse:
    """Update student availability while optionally syncing student_profiles.daily_study_goal."""
    # Verify any referenced exam subject IDs exist
    for ex in payload.exam_dates:
        if db.query(Subject.id).filter(Subject.id == ex.subject_id).first() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Referenced exam subject {ex.subject_id} not found.",
            )

    avail = get_or_create_availability(db, student)
    avail.weekday_minutes = payload.weekday_minutes
    avail.weekend_minutes = payload.weekend_minutes
    avail.available_days = payload.available_days
    avail.preferred_sessions = payload.preferred_sessions
    avail.max_session_minutes = payload.max_session_minutes
    avail.break_minutes = payload.break_minutes
    avail.breaks_count_toward_budget = payload.breaks_count_toward_budget
    avail.weekly_target_minutes = int(payload.weekly_target_minutes or 0)
    avail.exam_dates = [
        {"subject_id": ex.subject_id, "exam_name": ex.exam_name, "exam_date": ex.exam_date.isoformat()}
        for ex in payload.exam_dates
    ]
    avail.unavailable_dates = sorted({d.isoformat() for d in payload.unavailable_dates})
    avail.timezone_name = payload.timezone_name

    # Keep profile daily_study_goal aligned cleanly if within profile bounds (10..720)
    if payload.sync_profile_daily_goal and student.profile is not None and payload.weekday_minutes >= 10:
        student.profile.daily_study_goal = min(720, payload.weekday_minutes)

    db.commit()
    db.refresh(avail)
    return serialize_availability(student, avail)


def get_owned_plan(
    db: Session,
    student: Student,
    plan_id: int,
    with_activities: bool = True,
) -> StudyPlan:
    """Load an owned StudyPlan verifying strict student authorization."""
    query = db.query(StudyPlan)
    if with_activities:
        query = query.options(selectinload(StudyPlan.activities))
    plan = query.filter(StudyPlan.id == plan_id).first()
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Study plan not found.",
        )
    if plan.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this study plan.",
        )
    return plan


def serialize_activity(
    act: StudyPlanActivity,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
) -> StudyPlanActivityResponse:
    return StudyPlanActivityResponse(
        id=act.id,
        plan_id=act.plan_id,
        student_id=act.student_id,
        subject_id=act.subject_id,
        subject_name=subject_map.get(act.subject_id),
        topic_id=act.topic_id,
        topic_name=topic_map.get(act.topic_id) if act.topic_id else None,
        goal_id=act.goal_id,
        resource_id=act.resource_id,
        document_id=act.document_id,
        title=act.title,
        description=act.description,
        activity_type=act.activity_type,
        scheduled_date=act.scheduled_date,
        slot_order=act.slot_order,
        estimated_minutes=act.estimated_minutes,
        priority_score=act.priority_score,
        priority_label=act.priority_label,
        reason=act.reason,
        resource_unavailable=act.resource_unavailable,
        status=act.status,
        is_manually_edited=act.is_manually_edited,
        rescheduled_from_date=act.rescheduled_from_date,
        completed_at=act.completed_at,
    )


def serialize_plan(
    db: Session,
    plan: StudyPlan,
    subject_map: dict[int, str] | None = None,
    topic_map: dict[int, str] | None = None,
) -> StudyPlanResponse:
    s_map = subject_map if subject_map is not None else {s.id: s.name for s in db.query(Subject).all()}
    t_map = topic_map if topic_map is not None else {t.id: t.name for t in db.query(Topic).all()}
    acts = sorted(
        list(plan.activities or []),
        key=lambda a: (a.scheduled_date, a.slot_order, a.id),
    )
    return StudyPlanResponse(
        id=plan.id,
        student_id=plan.student_id,
        goal_id=plan.goal_id,
        plan_type=plan.plan_type,
        title=plan.title,
        start_date=plan.start_date,
        end_date=plan.end_date,
        planned_total_minutes=plan.planned_total_minutes,
        status=plan.status,
        version=plan.version,
        capacity_warning=plan.capacity_warning,
        summary_text=plan.summary_text,
        explanation_source=plan.explanation_source,
        pending_reschedule_json=plan.pending_reschedule_json,
        activities=[serialize_activity(a, s_map, t_map) for a in acts],
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def _optional_ollama_plan_summary(
    plan_title: str,
    activities_count: int,
    total_minutes: int,
    top_topics: list[str],
    include_ai: bool,
) -> tuple[str, str]:
    deterministic = (
        f"Scheduled {activities_count} focused learning session(s) totaling {total_minutes} minutes "
        f"using ordered daily study slots. Top focus areas: {', '.join(top_topics[:3]) or 'Balanced review'}."
    )
    if not include_ai or activities_count == 0:
        return deterministic, "deterministic"

    ok, model_ok, _ = check_ollama_health(timeout_seconds=1.5)
    if not (ok and model_ok):
        return deterministic, "deterministic"

    res = generate_chat_completion(
        messages=[
            {
                "role": "system",
                "content": "Write 2 short encouraging academic study plan guidance sentences without inventing scores.",
            },
            {
                "role": "user",
                "content": (
                    f"Plan: {plan_title}. Total sessions: {activities_count}, total minutes: {total_minutes}. "
                    f"Priority topics: {', '.join(top_topics[:4])}."
                ),
            },
        ],
        timeout_seconds=8.0,
        max_output_tokens=120,
    )
    if res.status == "completed" and res.content:
        return res.content, "ollama+deterministic"
    return deterministic, "deterministic"


def _activity_sequence_for_priority_item(item, has_doc: bool) -> list[tuple[str, str, str]]:
    """Determine realistic pedagogical activity types tailored to evidence status."""
    if item.is_unassessed:
        return [
            (
                "diagnostic_assessment",
                f"Baseline Diagnostic: {item.topic_name}",
                f"Take a diagnostic quiz on {item.topic_name} to measure actual baseline understanding before deep practice.",
            ),
            (
                "concept_study",
                f"Explore Core Concepts: {item.topic_name}",
                f"Review core foundations of {item.topic_name} at {item.recommended_difficulty} level.",
            ),
        ]

    steps: list[tuple[str, str, str]] = []
    if item.components.get("revision_urgency", 0.0) >= 0.85:
        steps.append(
            (
                "spaced_revision",
                f"Spaced Revision: {item.topic_name}",
                f"Complete scheduled recall review for {item.topic_name} and rate recall confidence.",
            )
        )
    if has_doc:
        steps.append(
            (
                "read_material",
                f"Study Notes Review: {item.topic_name}",
                f"Read your uploaded study material excerpts covering {item.topic_name}.",
            )
        )
    if item.components.get("knowledge_gap", 0.0) >= 0.4:
        steps.extend(
            [
                (
                    "ai_tutor_doubt",
                    f"AI Tutor Clarification: {item.topic_name}",
                    f"Ask the Personalized AI Tutor about difficult sub-concepts in {item.topic_name}.",
                ),
                (
                    "practice_questions",
                    f"Targeted Practice: {item.topic_name}",
                    f"Solve {item.recommended_difficulty} practice questions on {item.topic_name}.",
                ),
            ]
        )
    else:
        steps.append(
            (
                "practice_questions",
                f"Reinforcement Practice: {item.topic_name}",
                f"Reinforce {item.topic_name} with {item.recommended_difficulty} practice exercises.",
            )
        )
    return steps


def generate_study_plan(
    db: Session,
    student: Student,
    payload: StudyPlanGenerateRequest,
) -> StudyPlanResponse:
    """Generate a deterministic, conflict-free, prerequisite-aware study plan."""
    settings = get_settings()
    avail = get_or_create_availability(db, student)
    today = student_today(avail)

    goal: AcademicGoal | None = None
    if payload.goal_id is not None:
        goal = db.query(AcademicGoal).filter(AcademicGoal.id == payload.goal_id).first()
        if goal is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academic goal not found.")
        if goal.student_id != student.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot plan against another student's goal.")

    start_d = payload.start_date or today
    if payload.end_date is not None:
        end_d = payload.end_date
    elif payload.duration_days is not None:
        end_d = start_d + timedelta(days=payload.duration_days - 1)
    elif payload.plan_type == "daily":
        end_d = start_d
    else:
        end_d = start_d + timedelta(days=settings.default_study_plan_days - 1)

    if end_d < start_d:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_date cannot precede start_date.")

    subject_scope = list(payload.subject_ids) if payload.subject_ids else None
    if subject_scope is None and goal is not None:
        subject_scope = [goal.subject_id]

    priorities = compute_topic_priorities(
        db=db,
        student=student,
        subject_ids=subject_scope,
        goal=goal,
        availability=avail,
        reference_date=start_d,
        settings=settings,
    )
    if payload.plan_type == "revision":
        rev_only = [p for p in priorities if p.components.get("revision_urgency", 0.0) >= 0.4]
        if rev_only:
            priorities = rev_only

    # Lookup prerequisite topology so prerequisite topics come BEFORE dependents
    all_topics = db.query(Topic).filter(Topic.is_active.is_(True)).all()
    topic_by_id = {t.id: t for t in all_topics}
    topo_topics = safe_topological_topic_order(all_topics)
    topo_rank = {t.id: idx for idx, t in enumerate(topo_topics)}

    # Ensure if a high-priority topic has prerequisites in scope, prerequisites precede it cleanly
    priority_by_tid = {p.topic_id: p for p in priorities}
    ordered_queue = []
    added_tids: set[int] = set()
    for p in priorities:
        t_obj = topic_by_id.get(p.topic_id)
        if t_obj and t_obj.prerequisite_topic_ids:
            prereq_ids = sorted(
                [int(pid) for pid in t_obj.prerequisite_topic_ids if pid is not None and str(pid).lstrip("-").isdigit() and int(pid) in priority_by_tid],
                key=lambda pid: topo_rank.get(pid, 999),
            )
            for pid in prereq_ids:
                prereq_item = priority_by_tid[pid]
                # Schedule prerequisite first unless already proficient (>=75%)
                if pid not in added_tids and (prereq_item.is_unassessed or prereq_item.components.get("knowledge_gap", 0.0) > 0.25):
                    ordered_queue.append(prereq_item)
                    added_tids.add(pid)
        if p.topic_id not in added_tids:
            ordered_queue.append(p)
            added_tids.add(p.topic_id)

    # Check existing committed minutes and slot counts across ALL active plans
    existing_acts = (
        db.query(StudyPlanActivity)
        .join(StudyPlan, StudyPlan.id == StudyPlanActivity.plan_id)
        .filter(
            StudyPlanActivity.student_id == student.id,
            StudyPlan.status == "active",
            StudyPlanActivity.scheduled_date >= start_d,
            StudyPlanActivity.scheduled_date <= end_d,
            StudyPlanActivity.status.in_(["pending", "in_progress", "completed"]),
        )
        .all()
    )
    committed_minutes_by_date: dict[date, int] = {}
    existing_keys_by_date: dict[date, set[tuple[int | None, str]]] = {}
    for ex in existing_acts:
        committed_minutes_by_date[ex.scheduled_date] = (
            committed_minutes_by_date.get(ex.scheduled_date, 0) + ex.estimated_minutes
        )
        existing_keys_by_date.setdefault(ex.scheduled_date, set()).add((ex.topic_id, ex.activity_type))

    # Lookup student's indexed documents and available resources for attachment
    indexed_docs = (
        db.query(Document)
        .filter(Document.student_id == student.id, Document.status == "Indexed")
        .all()
    )
    doc_by_topic: dict[int, Document] = {}
    doc_by_subject: dict[int, Document] = {}
    for d in indexed_docs:
        if d.topic_id and d.topic_id not in doc_by_topic:
            doc_by_topic[d.topic_id] = d
        if d.subject_id not in doc_by_subject:
            doc_by_subject[d.subject_id] = d

    resources = (
        db.query(LearningResource)
        .filter(
            LearningResource.is_active.is_(True),
            (LearningResource.created_by_student_id.is_(None))
            | (LearningResource.created_by_student_id == student.id),
        )
        .all()
    )
    res_by_topic: dict[int, LearningResource] = {}
    res_by_subject: dict[int, LearningResource] = {}
    for r in resources:
        if r.topic_id and r.topic_id not in res_by_topic:
            res_by_topic[r.topic_id] = r
        if r.subject_id not in res_by_subject:
            res_by_subject[r.subject_id] = r

    # Build day slots from start_d..end_d honoring daily capacity minus existing active plan workload
    total_days = (end_d - start_d).days + 1
    date_list = [start_d + timedelta(days=i) for i in range(total_days)]
    remaining_by_date: dict[date, int] = {}
    total_avail_window = 0
    for d in date_list:
        cap = daily_budget_for_date(avail, d)
        used = committed_minutes_by_date.get(d, 0)
        rem = max(0, cap - used)
        remaining_by_date[d] = rem
        total_avail_window += rem

    session_block = max(15, min(avail.max_session_minutes, settings.default_study_session_minutes if avail.max_session_minutes >= 25 else avail.max_session_minutes))
    if avail.max_session_minutes >= 30:
        session_block = min(avail.max_session_minutes, 30)

    # Expand ordered topic queue into unique activity candidates
    candidates: list[dict[str, Any]] = []
    seen_candidate_keys: set[tuple[int, str]] = set()
    for p_item in ordered_queue:
        matched_doc = doc_by_topic.get(p_item.topic_id) or doc_by_subject.get(p_item.subject_id)
        matched_res = res_by_topic.get(p_item.topic_id) or res_by_subject.get(p_item.subject_id)
        steps = _activity_sequence_for_priority_item(p_item, has_doc=(matched_doc is not None))
        for act_type, act_title, act_desc in steps:
            key = (p_item.topic_id, act_type)
            if key in seen_candidate_keys:
                continue
            seen_candidate_keys.add(key)
            candidates.append(
                {
                    "topic_item": p_item,
                    "activity_type": act_type,
                    "title": act_title[:220],
                    "description": act_desc,
                    "document_id": matched_doc.id if act_type == "read_material" and matched_doc else None,
                    "resource_id": matched_res.id if matched_res else None,
                    "estimated_minutes": session_block,
                }
            )

    plan_title = (payload.title or "").strip() or (
        f"{payload.plan_type.replace('_', ' ').title()} Plan ({start_d.isoformat()} to {end_d.isoformat()})"
    )

    scheduled_activities: list[StudyPlanActivity] = []
    slot_counters: dict[date, int] = {d: 0 for d in date_list}
    planned_minutes = 0
    unscheduled_count = 0

    cand_idx = 0
    for d in date_list:
        rem = remaining_by_date[d]
        while rem >= 15 and cand_idx < len(candidates):
            cand = candidates[cand_idx]
            p_item = cand["topic_item"]
            # Avoid duplicating same topic+activity_type on same day across active plans
            day_keys = existing_keys_by_date.setdefault(d, set())
            if (p_item.topic_id, cand["activity_type"]) in day_keys:
                cand_idx += 1
                continue

            dur = min(cand["estimated_minutes"], rem)
            if dur < 15:
                break

            slot_counters[d] += 1
            day_keys.add((p_item.topic_id, cand["activity_type"]))
            rem -= dur
            planned_minutes += dur
            scheduled_activities.append(
                StudyPlanActivity(
                    student_id=student.id,
                    subject_id=p_item.subject_id,
                    topic_id=p_item.topic_id,
                    goal_id=goal.id if goal else None,
                    resource_id=cand["resource_id"],
                    document_id=cand["document_id"],
                    title=cand["title"],
                    description=cand["description"],
                    activity_type=cand["activity_type"],
                    scheduled_date=d,
                    slot_order=slot_counters[d],
                    estimated_minutes=dur,
                    priority_score=p_item.priority_score,
                    priority_label=p_item.priority_label,
                    reason=p_item.reason,
                    status="pending",
                    is_manually_edited=False,
                )
            )
            cand_idx += 1
        remaining_by_date[d] = rem

    if cand_idx < len(candidates):
        unscheduled_count = len(candidates) - cand_idx

    capacity_warning: str | None = None
    if total_avail_window == 0:
        capacity_warning = (
            "Zero available study minutes remain in this date range due to availability settings, "
            "unavailable dates, or existing active plan commitments. Adjust study availability to schedule tasks."
        )
    elif unscheduled_count > 0:
        capacity_warning = (
            f"Scheduled {len(scheduled_activities)} highest-priority activities within your "
            f"{total_avail_window}-minute available budget; {unscheduled_count} lower-priority item(s) "
            f"were deferred to avoid over-scheduling."
        )

    top_topic_names = [p.topic_name for p in ordered_queue[:4]]
    summary_text, exp_source = _optional_ollama_plan_summary(
        plan_title=plan_title,
        activities_count=len(scheduled_activities),
        total_minutes=planned_minutes,
        top_topics=top_topic_names,
        include_ai=payload.include_ai_summary,
    )

    plan = StudyPlan(
        student_id=student.id,
        goal_id=goal.id if goal else None,
        plan_type=payload.plan_type,
        title=plan_title[:200],
        start_date=start_d,
        end_date=end_d,
        planned_total_minutes=planned_minutes,
        status="active",
        version=1,
        capacity_warning=capacity_warning,
        summary_text=summary_text,
        explanation_source=exp_source,
        activities=scheduled_activities,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return serialize_plan(db, plan)


def list_study_plans(db: Session, student: Student) -> StudyPlanListResponse:
    """List plans belonging strictly to the authenticated student."""
    plans = (
        db.query(StudyPlan)
        .options(selectinload(StudyPlan.activities))
        .filter(StudyPlan.student_id == student.id)
        .order_by(StudyPlan.created_at.desc(), StudyPlan.id.desc())
        .all()
    )
    items = []
    for p in plans:
        acts = p.activities or []
        items.append(
            StudyPlanSummaryResponse(
                id=p.id,
                plan_type=p.plan_type,
                title=p.title,
                start_date=p.start_date,
                end_date=p.end_date,
                planned_total_minutes=p.planned_total_minutes,
                status=p.status,
                version=p.version,
                total_activities=len(acts),
                completed_activities=sum(1 for a in acts if a.status == "completed"),
                missed_activities=sum(1 for a in acts if a.status == "missed"),
                created_at=p.created_at,
            )
        )
    return StudyPlanListResponse(plans=items, total_count=len(items))


def get_today_study_plan(db: Session, student: Student) -> TodayStudyPlanResponse:
    """Aggregate today's activities and overdue pending items across all active student plans."""
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    avail_today = daily_budget_for_date(avail, today)

    all_active_acts = (
        db.query(StudyPlanActivity)
        .join(StudyPlan, StudyPlan.id == StudyPlanActivity.plan_id)
        .filter(
            StudyPlanActivity.student_id == student.id,
            StudyPlan.status == "active",
            StudyPlanActivity.scheduled_date <= today,
        )
        .order_by(StudyPlanActivity.scheduled_date.asc(), StudyPlanActivity.slot_order.asc())
        .all()
    )

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}

    today_acts = [a for a in all_active_acts if a.scheduled_date == today]
    overdue_acts = [
        a
        for a in all_active_acts
        if a.scheduled_date < today and a.status in ("pending", "missed")
    ]

    planned_min = sum(a.estimated_minutes for a in today_acts)
    completed_min = sum(a.estimated_minutes for a in today_acts if a.status == "completed")
    remaining_min = max(0, avail_today - completed_min)

    return TodayStudyPlanResponse(
        today_date=today,
        available_minutes_today=avail_today,
        planned_minutes_today=planned_min,
        completed_minutes_today=completed_min,
        remaining_minutes_today=remaining_min,
        activities=[serialize_activity(a, subject_map, topic_map) for a in today_acts],
        overdue_activities=[serialize_activity(a, subject_map, topic_map) for a in overdue_acts],
    )


def update_study_plan_activity(
    db: Session,
    student: Student,
    activity_id: int,
    payload: StudyPlanActivityUpdateRequest,
) -> StudyPlanActivityResponse:
    """Update status or manually customize an owned study plan activity safely."""
    act = db.query(StudyPlanActivity).filter(StudyPlanActivity.id == activity_id).first()
    if act is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study plan activity not found.")
    if act.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another student's activity.")

    plan = db.query(StudyPlan).filter(StudyPlan.id == act.plan_id).first()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent study plan not found.")

    if payload.expected_plan_version is not None and payload.expected_plan_version != plan.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plan version conflict (expected {payload.expected_plan_version}, current {plan.version}). Refresh before editing.",
        )

    manual_change = False
    if payload.scheduled_date is not None and payload.scheduled_date != act.scheduled_date:
        # Pick next open slot_order on the destination date inside this plan
        max_slot = (
            db.query(StudyPlanActivity.slot_order)
            .filter(
                StudyPlanActivity.plan_id == plan.id,
                StudyPlanActivity.scheduled_date == payload.scheduled_date,
            )
            .order_by(StudyPlanActivity.slot_order.desc())
            .first()
        )
        act.rescheduled_from_date = act.scheduled_date
        act.scheduled_date = payload.scheduled_date
        act.slot_order = (max_slot[0] + 1) if max_slot else 1
        manual_change = True
        if payload.scheduled_date > plan.end_date:
            plan.end_date = payload.scheduled_date
        if payload.scheduled_date < plan.start_date:
            plan.start_date = payload.scheduled_date

    if payload.estimated_minutes is not None and payload.estimated_minutes != act.estimated_minutes:
        act.estimated_minutes = payload.estimated_minutes
        manual_change = True

    if payload.title is not None and payload.title.strip() != act.title:
        act.title = payload.title.strip()
        manual_change = True

    if payload.status is not None:
        act.status = payload.status
        if payload.status == "completed":
            act.completed_at = datetime.now(timezone.utc)
        elif payload.status in ("pending", "in_progress", "missed", "skipped"):
            act.completed_at = None

    if manual_change:
        act.is_manually_edited = True

    plan.version += 1
    plan.planned_total_minutes = sum(
        a.estimated_minutes
        for a in db.query(StudyPlanActivity).filter(StudyPlanActivity.plan_id == plan.id).all()
    )
    db.commit()
    db.refresh(act)

    subj = db.query(Subject.name).filter(Subject.id == act.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == act.topic_id).first() if act.topic_id else None
    return serialize_activity(
        act,
        {act.subject_id: subj[0]} if subj else {},
        {act.topic_id: top[0]} if (act.topic_id and top) else {},
    )


def delete_study_plan(db: Session, student: Student, plan_id: int) -> dict[str, str | int]:
    """Delete an owned study plan cleanly."""
    plan = get_owned_plan(db, student, plan_id, with_activities=False)
    title = plan.title
    db.delete(plan)
    db.commit()
    return {"message": f"Deleted study plan '{title}'.", "plan_id": plan_id}
