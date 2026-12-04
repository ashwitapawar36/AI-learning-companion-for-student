"""Non-destructive adaptive study plan rescheduling with version concurrency control."""

from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.student import Student
from backend.models.study_plan import StudyPlanActivity
from backend.schemas.study_plan import (
    RescheduleChangeItem,
    StudyPlanRescheduleApplyRequest,
    StudyPlanReschedulePreviewResponse,
    StudyPlanResponse,
)
from backend.services.performance_service import compute_student_performance
from backend.services.study_planner_service import (
    daily_budget_for_date,
    get_or_create_availability,
    get_owned_plan,
    serialize_plan,
    student_today,
)


def preview_reschedule(
    db: Session,
    student: Student,
    plan_id: int,
) -> StudyPlanReschedulePreviewResponse:
    """Compute a non-destructive reschedule preview preserving completed and manual activities."""
    plan = get_owned_plan(db, student, plan_id, with_activities=True)
    avail = get_or_create_availability(db, student)
    today = student_today(avail)
    perf = compute_student_performance(db, student)
    topic_perf = {tp["topic_id"]: tp for tp in perf.get("topic_performance", [])}

    acts = sorted(list(plan.activities or []), key=lambda a: (a.scheduled_date, a.slot_order, a.id))
    horizon_end = max(plan.end_date, today + timedelta(days=7))
    search_dates = [today + timedelta(days=i) for i in range((horizon_end - today).days + 1)]

    # Compute current committed load across all active plans excluding candidate moved items later
    all_committed = (
        db.query(StudyPlanActivity)
        .filter(
            StudyPlanActivity.student_id == student.id,
            StudyPlanActivity.scheduled_date >= today,
            StudyPlanActivity.scheduled_date <= horizon_end,
            StudyPlanActivity.status.in_(["pending", "completed", "in_progress"]),
        )
        .all()
    )
    used_by_date: dict[date, int] = {}
    for item in all_committed:
        used_by_date[item.scheduled_date] = used_by_date.get(item.scheduled_date, 0) + item.estimated_minutes

    changes: list[RescheduleChangeItem] = []

    def _find_target_day(min_needed: int, start_from: date) -> date | None:
        for d in search_dates:
            if d < start_from:
                continue
            cap = daily_budget_for_date(avail, d)
            if cap - used_by_date.get(d, 0) >= min_needed:
                return d
        return None

    for act in acts:
        # Strictly preserve completed activities and manual customizations
        if act.status == "completed" or act.is_manually_edited:
            continue

        # 1. Missed or past-due pending activities -> move to nearest feasible future date
        if act.status == "missed" or (act.status == "pending" and act.scheduled_date < today):
            target_d = _find_target_day(act.estimated_minutes, today)
            if target_d is None and search_dates:
                # Try reducing duration to fit tight budget if exact duration didn't fit
                for d in search_dates:
                    free = max(0, daily_budget_for_date(avail, d) - used_by_date.get(d, 0))
                    if free >= 15:
                        used_by_date[d] = used_by_date.get(d, 0) + free
                        changes.append(
                            RescheduleChangeItem(
                                activity_id=act.id,
                                title=act.title,
                                action="move_date",
                                from_date=act.scheduled_date,
                                to_date=d,
                                old_minutes=act.estimated_minutes,
                                new_minutes=free,
                                reason="Missed activity moved and trimmed slightly to fit reduced available study time.",
                            )
                        )
                        target_d = d
                        break
            elif target_d is not None:
                used_by_date[target_d] = used_by_date.get(target_d, 0) + act.estimated_minutes
                changes.append(
                    RescheduleChangeItem(
                        activity_id=act.id,
                        title=act.title,
                        action="move_date",
                        from_date=act.scheduled_date,
                        to_date=target_d,
                        old_minutes=act.estimated_minutes,
                        new_minutes=act.estimated_minutes,
                        reason="Missed/overdue activity rescheduled to next available slot.",
                    )
                )
            continue

        # 2. Daily budget decreased on upcoming pending day -> trim or move overflow
        cap_day = daily_budget_for_date(avail, act.scheduled_date)
        if act.status == "pending" and used_by_date.get(act.scheduled_date, 0) > cap_day:
            next_d = _find_target_day(act.estimated_minutes, act.scheduled_date + timedelta(days=1))
            if next_d is not None:
                used_by_date[act.scheduled_date] = max(0, used_by_date.get(act.scheduled_date, 0) - act.estimated_minutes)
                used_by_date[next_d] = used_by_date.get(next_d, 0) + act.estimated_minutes
                changes.append(
                    RescheduleChangeItem(
                        activity_id=act.id,
                        title=act.title,
                        action="move_date",
                        from_date=act.scheduled_date,
                        to_date=next_d,
                        old_minutes=act.estimated_minutes,
                        new_minutes=act.estimated_minutes,
                        reason="Moved to stay within updated daily study availability.",
                    )
                )
                continue

        # 3. Improved performance (>= 85% accuracy on concept_study) -> trim foundational duration cleanly
        if act.topic_id and act.activity_type == "concept_study":
            tp = topic_perf.get(act.topic_id)
            if tp and tp.get("questions_attempted", 0) >= 3 and tp.get("accuracy_percentage", 0.0) >= 85.0 and act.estimated_minutes > 15:
                changes.append(
                    RescheduleChangeItem(
                        activity_id=act.id,
                        title=act.title,
                        action="adjust_minutes",
                        from_date=act.scheduled_date,
                        to_date=act.scheduled_date,
                        old_minutes=act.estimated_minutes,
                        new_minutes=15,
                        reason=f"Reduced foundational review time after {tp['accuracy_percentage']:.0f}% assessment accuracy.",
                    )
                )

    preview_payload: dict[str, Any] = {
        "base_version": plan.version,
        "generated_at": today.isoformat(),
        "changes": [c.model_dump(mode="json") for c in changes],
    }
    plan.pending_reschedule_json = preview_payload
    db.commit()

    cap_note = None if changes else "No feasible schedule adjustments needed; completed and manual tasks preserved."
    return StudyPlanReschedulePreviewResponse(
        plan_id=plan.id,
        base_version=plan.version,
        has_changes=len(changes) > 0,
        capacity_note=cap_note,
        proposed_changes=changes,
    )


def apply_reschedule_decision(
    db: Session,
    student: Student,
    plan_id: int,
    payload: StudyPlanRescheduleApplyRequest,
) -> StudyPlanResponse:
    """Apply or discard previewed reschedule changes inside a single version-checked transaction."""
    plan = get_owned_plan(db, student, plan_id, with_activities=True)
    if payload.expected_version != plan.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Plan was modified concurrently (expected v{payload.expected_version}, current v{plan.version}). Generate a fresh preview.",
        )

    pending = plan.pending_reschedule_json
    if payload.action == "reject":
        plan.pending_reschedule_json = None
        db.commit()
        db.refresh(plan)
        return serialize_plan(db, plan)

    if not pending or pending.get("base_version") != plan.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No matching pending reschedule preview found for the current plan version.",
        )

    excluded = set(payload.excluded_activity_ids or [])
    act_by_id = {a.id: a for a in (plan.activities or [])}

    # Track slot orders per date inside this plan cleanly so unique constraint never collides
    used_slots: dict[date, int] = {}
    for a in (plan.activities or []):
        used_slots[a.scheduled_date] = max(used_slots.get(a.scheduled_date, 0), a.slot_order)

    for ch in pending.get("changes") or []:
        aid = ch.get("activity_id")
        if aid in excluded:
            continue
        act = act_by_id.get(aid)
        if act is None or act.status == "completed" or act.is_manually_edited:
            continue

        if ch.get("action") == "move_date" and ch.get("to_date"):
            target_d = date.fromisoformat(str(ch["to_date"]))
            if target_d != act.scheduled_date:
                act.rescheduled_from_date = act.scheduled_date
                act.scheduled_date = target_d
                used_slots[target_d] = used_slots.get(target_d, 0) + 1
                act.slot_order = used_slots[target_d]
                if target_d > plan.end_date:
                    plan.end_date = target_d
            if act.status == "missed":
                act.status = "pending"
            if ch.get("new_minutes"):
                act.estimated_minutes = int(ch["new_minutes"])
        elif ch.get("action") == "adjust_minutes" and ch.get("new_minutes"):
            act.estimated_minutes = int(ch["new_minutes"])

    plan.pending_reschedule_json = None
    plan.version += 1
    plan.planned_total_minutes = sum(a.estimated_minutes for a in (plan.activities or []))
    db.commit()
    db.refresh(plan)
    return serialize_plan(db, plan)
