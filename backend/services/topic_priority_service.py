"""Configurable topic prioritization with safe prerequisite ordering and evidence awareness."""

from collections import deque
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.models.academic_goal import AcademicGoal
from backend.models.revision import RevisionSchedule
from backend.models.student import Student
from backend.models.study_plan import StudyAvailability
from backend.models.subject import Subject, Topic
from backend.models.tutor_feedback import TutorFeedback
from backend.schemas.study_plan import TopicPriorityItem
from backend.services.performance_service import compute_student_performance


def safe_topological_topic_order(topics: list[Topic]) -> list[Topic]:
    """Order topics respecting prerequisite_topic_ids safely even if cycles or invalid IDs exist."""
    by_id = {t.id: t for t in topics}
    in_degree: dict[int, int] = {t.id: 0 for t in topics}
    dependents: dict[int, list[int]] = {t.id: [] for t in topics}

    for t in topics:
        seen_prereqs: set[int] = set()
        for raw_pid in (t.prerequisite_topic_ids or []):
            try:
                pid = int(raw_pid)
            except (TypeError, ValueError):
                continue
            if pid == t.id or pid not in by_id or pid in seen_prereqs:
                continue
            seen_prereqs.add(pid)
            in_degree[t.id] += 1
            dependents[pid].append(t.id)

    queue: deque[int] = deque(
        sorted(
            [tid for tid, deg in in_degree.items() if deg == 0],
            key=lambda tid: (by_id[tid].subject_id, by_id[tid].sequence_order, tid),
        )
    )
    ordered: list[Topic] = []
    visited: set[int] = set()

    while queue:
        curr_id = queue.popleft()
        if curr_id in visited:
            continue
        visited.add(curr_id)
        ordered.append(by_id[curr_id])
        for dep_id in sorted(
            dependents[curr_id],
            key=lambda tid: (by_id[tid].subject_id, by_id[tid].sequence_order, tid),
        ):
            in_degree[dep_id] -= 1
            if in_degree[dep_id] <= 0 and dep_id not in visited:
                queue.append(dep_id)

    # Break any cycles deterministically using sequence_order & id
    if len(ordered) < len(topics):
        remaining = [t for t in topics if t.id not in visited]
        remaining.sort(key=lambda t: (t.subject_id, t.sequence_order, t.id))
        ordered.extend(remaining)
    return ordered


def compute_topic_priorities(
    db: Session,
    student: Student,
    subject_ids: list[int] | None = None,
    goal: AcademicGoal | None = None,
    availability: StudyAvailability | None = None,
    reference_date: date | None = None,
    settings: Settings | None = None,
) -> list[TopicPriorityItem]:
    """Score and rank active topics deterministically using initial engineering weights."""
    cfg = settings or get_settings()
    today = reference_date or date.today()
    profile = student.profile

    topics_q = db.query(Topic).filter(Topic.is_active.is_(True))
    if subject_ids:
        topics_q = topics_q.filter(Topic.subject_id.in_(subject_ids))
    topics = topics_q.order_by(Topic.subject_id, Topic.sequence_order, Topic.id).all()
    if not topics:
        return []

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    perf = compute_student_performance(db, student, cfg)
    topic_perf_map = {tp["topic_id"]: tp for tp in perf.get("topic_performance", [])}

    active_goals = (
        db.query(AcademicGoal)
        .filter(AcademicGoal.student_id == student.id, AcademicGoal.status == "active")
        .all()
    )
    revisions = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.student_id == student.id, RevisionSchedule.is_active.is_(True))
        .all()
    )
    rev_by_topic = {r.topic_id: r for r in revisions}

    # Tutor difficulty feedback signals (explicit "too_difficult" or "still_confused")
    confused_count = (
        db.query(TutorFeedback)
        .filter(
            TutorFeedback.student_id == student.id,
            TutorFeedback.feedback_type.in_(["too_difficult", "still_confused"]),
        )
        .count()
    )

    difficult_subjects = {s.lower() for s in (profile.difficult_subjects or [])} if profile else set()
    difficult_topics = {t.lower() for t in (profile.difficult_topics or [])} if profile else set()
    exam_entries = (availability.exam_dates or []) if availability else []

    w_gap = cfg.priority_knowledge_gap_weight
    w_exam = cfg.priority_exam_urgency_weight
    w_goal = cfg.priority_goal_relevance_weight
    w_rev = cfg.priority_revision_urgency_weight
    w_diff = cfg.priority_reported_difficulty_weight

    results: list[TopicPriorityItem] = []
    for topic in topics:
        subj_name = subject_map.get(topic.subject_id, "Subject")
        tp = topic_perf_map.get(topic.id)

        # 1. Knowledge Gap (never marks unassessed topics weak!)
        is_unassessed = tp is None or tp.get("questions_attempted", 0) == 0
        if is_unassessed:
            gap_norm = 0.0
            evidence_status = "Unassessed"
            exploration_bonus = 0.22  # Ensures unassessed topics receive baseline diagnostic coverage
            rec_diff = "Beginner" if topic.difficulty_level == "Beginner" else "Intermediate"
        else:
            acc = float(tp.get("accuracy_percentage", 0.0))
            gap_norm = max(0.0, min(1.0, (100.0 - acc) / 100.0))
            evidence_status = tp.get("evidence_strength", "Provisional")
            exploration_bonus = 0.0
            if acc < 60.0:
                rec_diff = "Beginner"
            elif acc >= 85.0 and evidence_status == "Established":
                rec_diff = "Advanced"
            else:
                rec_diff = "Intermediate"

        # 2. Exam Urgency (from study_availability.exam_dates & exam_prep goals)
        exam_norm = 0.0
        nearest_exam_days: int | None = None
        for ex in exam_entries:
            if ex.get("subject_id") != topic.subject_id:
                continue
            try:
                ex_date = date.fromisoformat(str(ex.get("exam_date")))
            except ValueError:
                continue
            days_left = (ex_date - today).days
            if days_left < 0:
                continue
            nearest_exam_days = days_left if nearest_exam_days is None else min(nearest_exam_days, days_left)
        for g in active_goals:
            if g.category == "exam_prep" and g.subject_id == topic.subject_id and g.target_date:
                days_left = (g.target_date - today).days
                if days_left >= 0:
                    nearest_exam_days = days_left if nearest_exam_days is None else min(nearest_exam_days, days_left)
        if nearest_exam_days is not None:
            if nearest_exam_days <= 3:
                exam_norm = 1.0
            elif nearest_exam_days <= 7:
                exam_norm = 0.85
            elif nearest_exam_days <= 14:
                exam_norm = 0.6
            elif nearest_exam_days <= 30:
                exam_norm = 0.35

        # 3. Goal Relevance
        goal_norm = 0.0
        if goal is not None:
            if goal.topic_id == topic.id:
                goal_norm = 1.0
            elif goal.subject_id == topic.subject_id:
                goal_norm = 0.75
        else:
            for g in active_goals:
                if g.topic_id == topic.id:
                    goal_norm = max(goal_norm, 1.0 if g.priority == "high" else 0.8)
                elif g.subject_id == topic.subject_id:
                    goal_norm = max(goal_norm, 0.7 if g.priority == "high" else 0.5)

        # 4. Revision Urgency
        rev_norm = 0.0
        rev_row = rev_by_topic.get(topic.id)
        if rev_row is not None:
            days_overdue = (today - rev_row.next_review_date).days
            if days_overdue > 0:
                rev_norm = 1.0
            elif days_overdue == 0:
                rev_norm = 0.85
            elif days_overdue >= -2:
                rev_norm = 0.4

        # 5. Student-Reported Difficulty (kept distinct from measured mastery)
        diff_norm = 0.0
        if topic.name.lower() in difficult_topics:
            diff_norm = 1.0
        elif subj_name.lower() in difficult_subjects:
            diff_norm = 0.65
        elif confused_count > 0 and goal_norm > 0:
            diff_norm = 0.3

        weighted = (
            w_gap * gap_norm
            + w_exam * exam_norm
            + w_goal * goal_norm
            + w_rev * rev_norm
            + w_diff * diff_norm
            + exploration_bonus
        )
        score = round(min(1.0, weighted), 4)
        priority_label = "high" if score >= 0.55 else ("medium" if score >= 0.30 else "low")

        reasons: list[str] = []
        if is_unassessed:
            reasons.append("Unassessed topic (recommended for baseline diagnostic/exploratory study, not marked weak)")
        elif tp and float(tp.get("accuracy_percentage", 0.0)) < cfg.weak_topic_threshold:
            reasons.append(f"Measured assessment gap ({tp['accuracy_percentage']:.0f}% accuracy, {evidence_status})")
        elif tp:
            reasons.append(f"Assessed performance at {tp['accuracy_percentage']:.0f}% ({evidence_status})")
        if nearest_exam_days is not None:
            reasons.append(f"Exam approaching in {nearest_exam_days} day(s)")
        if goal_norm > 0:
            reasons.append("Directly aligned with active academic goal")
        if rev_norm >= 0.85:
            reasons.append("Spaced repetition review due/overdue")
        if diff_norm > 0:
            reasons.append("Self-reported challenging area")

        results.append(
            TopicPriorityItem(
                topic_id=topic.id,
                topic_name=topic.name,
                subject_id=topic.subject_id,
                subject_name=subj_name,
                priority_score=score,
                priority_label=priority_label,
                evidence_status=evidence_status,
                is_unassessed=is_unassessed,
                recommended_difficulty=rec_diff,
                reason="; ".join(reasons) if reasons else "Balanced curriculum progression",
                components={
                    "knowledge_gap": round(gap_norm, 3),
                    "exam_urgency": round(exam_norm, 3),
                    "goal_relevance": round(goal_norm, 3),
                    "revision_urgency": round(rev_norm, 3),
                    "reported_difficulty": round(diff_norm, 3),
                    "unassessed_exploration": round(exploration_bonus, 3),
                },
            )
        )

    # Secondary sort respects prerequisite order cleanly
    topo_order = {t.id: idx for idx, t in enumerate(safe_topological_topic_order(topics))}
    results.sort(key=lambda item: (-item.priority_score, topo_order.get(item.topic_id, 999)))
    return results
