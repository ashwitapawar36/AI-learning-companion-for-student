"""Phase 5 Intelligent AI Mentor: consolidated learning state, difficulty indicators, strategy selection, check-ins, and learning paths."""

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.academic_goal import AcademicGoal
from backend.models.assessment import AssessmentResponse, AssessmentSession
from backend.models.conversation import ChatConversation
from backend.models.document import Document
from backend.models.learning_resource import LearningResource
from backend.models.mentor import MentorRecommendationLog, StudentCheckIn
from backend.models.practice import PracticeSession
from backend.models.recommendation import LearningRecommendation
from backend.models.revision import RevisionHistory, RevisionSchedule
from backend.models.student import Student, StudentProfile
from backend.models.study_plan import StudyPlanActivity
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic
from backend.models.tutor_feedback import LearningInteraction, TutorFeedback
from backend.schemas.mentor import (
    AdaptiveTeachingStrategyResponse,
    LearningPathNodeResponse,
    MentorAnalyticsBreakdown,
    MentorOverviewResponse,
    MentorRecommendationResponse,
    MentorRecommendationUpdateRequest,
    MentorSummaryResponse,
    PersonalizedLearningPathResponse,
    StudentCheckInCreateRequest,
    StudentCheckInResponse,
    TeachingStrategyOverrideRequest,
    TopicDifficultyIndicatorResponse,
    TopicLearningStateResponse,
)
from backend.services.goal_service import list_goals
from backend.services.ollama_service import generate_chat_completion
from backend.services.performance_service import compute_student_performance
from backend.services.study_planner_service import get_or_create_availability, student_today
from backend.services.topic_priority_service import safe_topological_topic_order
from backend.utils.prompt_templates import RESPONSE_MODE_CATALOG

_MODE_LABEL_BY_KEY = {item["key"]: item["label"] for item in RESPONSE_MODE_CATALOG}

_HEURISTIC_DISCLAIMER = (
    "Heuristic guidance based strictly on your recorded assessments, practice scores, study activities, "
    "revisions, and optional check-ins — not a clinical diagnosis or scientifically validated prediction."
)

_STRATEGY_CATALOG: dict[str, dict[str, Any]] = {
    "foundational_step_by_step": {
        "title": "Foundational Step-by-Step Scaffolding",
        "response_mode": "step_by_step",
        "difficulty": "Beginner",
        "session_minutes": 25,
        "tactics": [
            "Break complex concepts into numbered foundational steps before moving to edge cases.",
            "Anchor abstract definitions with simple terminology and short self-checks.",
            "Pair each concept read with 3–4 Beginner practice items before advancing.",
        ],
    },
    "simpler_alternative_examples": {
        "title": "Plain-Language & Worked Example Support",
        "response_mode": "simple_language",
        "difficulty": "Beginner",
        "session_minutes": 20,
        "tactics": [
            "Switch to jargon-free explanations using concrete everyday analogies.",
            "Walk through one solved example step by step before attempting practice.",
            "Flag confusing sub-concepts in the AI Tutor so follow-ups stay focused.",
        ],
    },
    "guided_practice_reinforcement": {
        "title": "Conceptual & Guided Practice Reinforcement",
        "response_mode": "explain_concept",
        "difficulty": "Intermediate",
        "session_minutes": 30,
        "tactics": [
            "Review core conceptual structure and common misconceptions.",
            "Complete targeted Intermediate practice sets and review missed explanations.",
            "Connect each topic to practical examples or your uploaded study notes.",
        ],
    },
    "deep_challenge_problem_solving": {
        "title": "Advanced Problem-Solving & Synthesis",
        "response_mode": "practice_check",
        "difficulty": "Advanced",
        "session_minutes": 40,
        "tactics": [
            "Tackle Advanced application questions requiring multi-step synthesis.",
            "Compare alternative approaches and edge-case failure modes independently.",
            "Maintain spaced-repetition intervals to lock in long-term retention.",
        ],
    },
    "prerequisite_recovery": {
        "title": "Prerequisite Repair & Targeted Remediation",
        "response_mode": "example_analogy",
        "difficulty": "Beginner",
        "session_minutes": 25,
        "tactics": [
            "Revise weaker prerequisite concepts first so downstream topics click faster.",
            "Use worked examples and analogies to close foundational gaps.",
            "Verify readiness with a quick topic check before resuming advanced work.",
        ],
    },
    "exam_focused_revision": {
        "title": "High-Yield Exam & Spaced Recall Focus",
        "response_mode": "exam_revision",
        "difficulty": "Intermediate",
        "session_minutes": 30,
        "tactics": [
            "Prioritize exam-relevant definitions, pitfalls, and overdue recall reviews.",
            "Run short active-recall sessions and review previously incorrect questions.",
            "Focus remaining time on highest-priority topics tied to upcoming dates.",
        ],
    },
    "light_manageable_session": {
        "title": "Low-Friction Manageable Focus Block",
        "response_mode": "key_points",
        "difficulty": "Beginner",
        "session_minutes": 15,
        "tactics": [
            "Keep today's study block short (15–20 minutes) with one clear takeaway.",
            "Use scannable key-point summaries instead of heavy multi-topic sessions.",
            "Take a planned break afterward without pressure to finish everything at once.",
        ],
    },
}


def _ensure_profile(db: Session, student: Student) -> StudentProfile:
    if student.profile is not None:
        return student.profile
    profile = StudentProfile(student_id=student.id)
    db.add(profile)
    db.flush()
    db.refresh(student)
    return profile


def _serialize_checkin(
    row: StudentCheckIn,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
) -> StudentCheckInResponse:
    return StudentCheckInResponse(
        id=row.id,
        student_id=row.student_id,
        subject_id=row.subject_id,
        subject_name=subject_map.get(row.subject_id) if row.subject_id else None,
        topic_id=row.topic_id,
        topic_name=topic_map.get(row.topic_id) if row.topic_id else None,
        mood_state=row.mood_state,
        needs_simpler_explanation=row.needs_simpler_explanation,
        needs_more_practice=row.needs_more_practice,
        energy_level=row.energy_level,
        notes=row.notes,
        created_at=row.created_at,
    )


def create_student_checkin(
    db: Session,
    student: Student,
    payload: StudentCheckInCreateRequest,
) -> StudentCheckInResponse:
    """Persist an optional student check-in, deactivating prior active check-ins cleanly."""
    if payload.subject_id is not None and db.query(Subject.id).filter(Subject.id == payload.subject_id).first() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")
    if payload.topic_id is not None:
        top = db.query(Topic).filter(Topic.id == payload.topic_id).first()
        if top is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")
        if payload.subject_id is not None and top.subject_id != payload.subject_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Topic does not belong to subject.")

    db.query(StudentCheckIn).filter(
        StudentCheckIn.student_id == student.id,
        StudentCheckIn.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    row = StudentCheckIn(
        student_id=student.id,
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        mood_state=payload.mood_state,
        needs_simpler_explanation=payload.needs_simpler_explanation,
        needs_more_practice=payload.needs_more_practice,
        energy_level=payload.energy_level,
        notes=(payload.notes or "").strip() or None,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _serialize_checkin(row, subject_map, topic_map)


def list_student_checkins(db: Session, student: Student) -> list[StudentCheckInResponse]:
    """Return active and recent check-ins strictly owned by `student`."""
    rows = (
        db.query(StudentCheckIn)
        .filter(StudentCheckIn.student_id == student.id, StudentCheckIn.is_active.is_(True))
        .order_by(StudentCheckIn.created_at.desc(), StudentCheckIn.id.desc())
        .limit(10)
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return [_serialize_checkin(r, subject_map, topic_map) for r in rows]


def delete_student_checkin(db: Session, student: Student, checkin_id: int | None = None) -> dict[str, Any]:
    """Delete a single check-in (with ownership check) or clear all check-ins for `student`."""
    if checkin_id is not None:
        row = db.query(StudentCheckIn).filter(StudentCheckIn.id == checkin_id).first()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Check-in record not found.")
        if row.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete another student's check-in.",
            )
        db.delete(row)
        db.commit()
        return {"message": "Check-in removed.", "deleted_count": 1}

    deleted = (
        db.query(StudentCheckIn)
        .filter(StudentCheckIn.student_id == student.id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"message": "All saved check-in entries deleted.", "deleted_count": int(deleted)}


def set_teaching_strategy_override(
    db: Session,
    student: Student,
    payload: TeachingStrategyOverrideRequest,
) -> AdaptiveTeachingStrategyResponse:
    """Allow student to override automatic strategy selection or revert to `auto`."""
    profile = _ensure_profile(db, student)
    profile.preferred_teaching_strategy = None if payload.strategy_key == "auto" else payload.strategy_key
    db.commit()
    overview = build_mentor_overview(db, student)
    return overview.teaching_strategy


def _compute_trend(scores: list[float]) -> str:
    if len(scores) < 2:
        return "insufficient_data"
    delta = scores[-1] - scores[0]
    if delta >= 8.0:
        return "improving"
    if delta <= -8.0:
        return "declining"
    return "steady"


def _upsert_mentor_recommendation(
    db: Session,
    student_id: int,
    dedup_key: str,
    action_type: str,
    title: str,
    subject_id: int | None,
    topic_id: int | None,
    priority: str,
    reason: str,
    evidence_summary: str,
    suggested_next_step: str,
    target_page: str,
) -> MentorRecommendationLog:
    existing = (
        db.query(MentorRecommendationLog)
        .filter(
            MentorRecommendationLog.student_id == student_id,
            MentorRecommendationLog.dedup_key == dedup_key,
        )
        .first()
    )
    if existing is not None:
        if existing.status in ("dismissed", "completed"):
            return existing
        existing.action_type = action_type
        existing.title = title[:220]
        existing.subject_id = subject_id
        existing.topic_id = topic_id
        existing.priority = priority
        existing.reason = reason
        existing.evidence_summary = evidence_summary
        existing.suggested_next_step = suggested_next_step
        existing.target_page = target_page
        return existing

    row = MentorRecommendationLog(
        student_id=student_id,
        dedup_key=dedup_key,
        action_type=action_type,
        title=title[:220],
        subject_id=subject_id,
        topic_id=topic_id,
        priority=priority,
        reason=reason,
        evidence_summary=evidence_summary,
        suggested_next_step=suggested_next_step,
        target_page=target_page,
        status="active",
    )
    db.add(row)
    return row


def update_mentor_recommendation_status(
    db: Session,
    student: Student,
    recommendation_id: int,
    payload: MentorRecommendationUpdateRequest,
) -> MentorRecommendationResponse:
    """Dismiss or complete an active mentor recommendation strictly verifying ownership."""
    row = db.query(MentorRecommendationLog).filter(MentorRecommendationLog.id == recommendation_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mentor recommendation not found.")
    if row.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify another student's recommendation.",
        )
    row.status = payload.status
    db.commit()
    db.refresh(row)

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return MentorRecommendationResponse(
        id=row.id,
        action_type=row.action_type,
        title=row.title,
        subject_id=row.subject_id,
        subject_name=subject_map.get(row.subject_id) if row.subject_id else None,
        topic_id=row.topic_id,
        topic_name=topic_map.get(row.topic_id) if row.topic_id else None,
        priority=row.priority,
        reason=row.reason,
        evidence_summary=row.evidence_summary,
        suggested_next_step=row.suggested_next_step,
        target_page=row.target_page,
        status=row.status,
    )


def build_mentor_overview(db: Session, student: Student) -> MentorOverviewResponse:
    """Compute complete deterministic AI Mentor state, indicators, strategy, recommendations, and path."""
    settings = get_settings()
    profile = _ensure_profile(db, student)
    avail = get_or_create_availability(db, student)
    today = student_today(avail)

    subjects = db.query(Subject).order_by(Subject.id.asc()).all()
    subject_map = {s.id: s.name for s in subjects}
    topics = db.query(Topic).filter(Topic.is_active.is_(True)).order_by(Topic.subject_id, Topic.sequence_order, Topic.id).all()
    topic_map = {t.id: t.name for t in topics}
    topic_by_id = {t.id: t for t in topics}
    ordered_topics = safe_topological_topic_order(topics)

    perf = compute_student_performance(db, student, settings)
    topic_perf_map = {tp["topic_id"]: tp for tp in perf.get("topic_performance", [])}

    # Diagnostic assessment trends per topic (chronological)
    completed_sessions = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.student_id == student.id, AssessmentSession.status == "completed")
        .order_by(AssessmentSession.submitted_at.asc(), AssessmentSession.id.asc())
        .all()
    )
    assess_scores_by_topic: dict[int, list[float]] = {}
    wrong_concepts_by_topic: dict[int, list[str]] = {}
    if completed_sessions:
        sess_ids = [s.id for s in completed_sessions]
        resps = (
            db.query(AssessmentResponse)
            .filter(AssessmentResponse.session_id.in_(sess_ids))
            .order_by(AssessmentResponse.id.asc())
            .all()
        )
        per_sess_topic: dict[tuple[int, int], list[bool]] = {}
        for r in resps:
            per_sess_topic.setdefault((r.session_id, r.topic_id_snapshot), []).append(bool(r.is_correct))
            if not r.is_correct and len(wrong_concepts_by_topic.setdefault(r.topic_id_snapshot, [])) < 3:
                wrong_concepts_by_topic[r.topic_id_snapshot].append(r.question_text_snapshot[:90])
        for s in completed_sessions:
            for tid_key in {tid for (sid, tid) in per_sess_topic if sid == s.id}:
                flags = per_sess_topic[(s.id, tid_key)]
                pct = round(100.0 * sum(1 for f in flags if f) / len(flags), 1)
                assess_scores_by_topic.setdefault(tid_key, []).append(pct)

    # Practice sessions & responses (kept strictly separate from diagnostic mastery!)
    practice_sessions = (
        db.query(PracticeSession)
        .filter(PracticeSession.student_id == student.id, PracticeSession.status == "completed")
        .order_by(PracticeSession.submitted_at.asc(), PracticeSession.id.asc())
        .all()
    )
    practice_scores_by_topic: dict[int, list[float]] = {}
    practice_trend_series: list[dict] = []
    for ps in practice_sessions:
        pct = float(ps.score_percentage or 0.0)
        if ps.topic_id is not None:
            practice_scores_by_topic.setdefault(ps.topic_id, []).append(pct)
        practice_trend_series.append(
            {
                "session_id": ps.id,
                "date": (ps.submitted_at or ps.started_at).date().isoformat(),
                "subject": subject_map.get(ps.subject_id, "Subject"),
                "topic": topic_map.get(ps.topic_id) if ps.topic_id else "Mixed Topics",
                "difficulty": ps.difficulty_level,
                "score_percentage": round(pct, 1),
            }
        )
        # Inspect missed practice items
        for resp in ps.responses or []:
            if resp.is_correct is False and ps.topic_id is not None:
                snap = next((s for s in (ps.question_snapshots or []) if s.get("slot_index") == resp.slot_index), None)
                if snap and len(wrong_concepts_by_topic.setdefault(ps.topic_id, [])) < 4:
                    q_txt = str(snap.get("question_text") or "")[:90]
                    if q_txt and q_txt not in wrong_concepts_by_topic[ps.topic_id]:
                        wrong_concepts_by_topic[ps.topic_id].append(q_txt)

    # Study plan activities (completed & missed)
    plan_acts = (
        db.query(StudyPlanActivity)
        .filter(StudyPlanActivity.student_id == student.id)
        .all()
    )
    missed_by_topic: dict[int, int] = {}
    completed_by_topic: dict[int, int] = {}
    total_by_topic: dict[int, int] = {}
    missed_acts_list: list[StudyPlanActivity] = []
    week_start = today - timedelta(days=6)
    planned_min_week = 0
    for act in plan_acts:
        if week_start <= act.scheduled_date <= today + timedelta(days=6):
            planned_min_week += act.estimated_minutes
        if act.topic_id is not None:
            total_by_topic[act.topic_id] = total_by_topic.get(act.topic_id, 0) + 1
            if act.status == "missed":
                missed_by_topic[act.topic_id] = missed_by_topic.get(act.topic_id, 0) + 1
                missed_acts_list.append(act)
            elif act.status == "completed":
                completed_by_topic[act.topic_id] = completed_by_topic.get(act.topic_id, 0) + 1

    # Confirmed study sessions (effort & consistency only)
    study_sessions = (
        db.query(StudySession)
        .filter(
            StudySession.student_id == student.id,
            StudySession.status == "completed",
            StudySession.was_confirmed.is_(True),
        )
        .all()
    )
    completed_min_week = 0
    active_days_last_7: set[date] = set()
    for ss in study_sessions:
        dt_ref = (ss.ended_at or ss.started_at).date()
        if week_start <= dt_ref <= today:
            completed_min_week += ss.duration_minutes
            active_days_last_7.add(dt_ref)

    # Spaced repetition schedules & history
    revisions = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.student_id == student.id, RevisionSchedule.is_active.is_(True))
        .all()
    )
    rev_by_topic = {r.topic_id: r for r in revisions}
    rev_history = (
        db.query(RevisionHistory)
        .filter(RevisionHistory.student_id == student.id)
        .order_by(RevisionHistory.created_at.desc())
        .all()
    )
    again_rev_by_topic: dict[int, int] = {}
    for rh in rev_history:
        if rh.rating == "Again":
            again_rev_by_topic[rh.topic_id] = again_rev_by_topic.get(rh.topic_id, 0) + 1

    # Tutor feedback & simpler-explanation interactions
    convs = {c.id: c for c in db.query(ChatConversation).filter(ChatConversation.student_id == student.id).all()}
    feedbacks = db.query(TutorFeedback).filter(TutorFeedback.student_id == student.id).all()
    interactions = db.query(LearningInteraction).filter(LearningInteraction.student_id == student.id).all()
    confusion_by_topic: dict[int, int] = {}
    simple_req_by_topic: dict[int, int] = {}
    for fb in feedbacks:
        if fb.feedback_type in ("too_difficult", "still_confused"):
            conv = convs.get(fb.conversation_id)
            if conv and conv.topic_id:
                confusion_by_topic[conv.topic_id] = confusion_by_topic.get(conv.topic_id, 0) + 1
    for li in interactions:
        if li.topic_id and li.response_mode in ("simple_language", "step_by_step"):
            simple_req_by_topic[li.topic_id] = simple_req_by_topic.get(li.topic_id, 0) + 1

    # Documents, curated resources, goals & check-in
    docs = db.query(Document).filter(Document.student_id == student.id, Document.status == "Indexed").all()
    docs_by_topic: dict[int, list[Document]] = {}
    docs_by_subject: dict[int, list[Document]] = {}
    for d in docs:
        if d.topic_id:
            docs_by_topic.setdefault(d.topic_id, []).append(d)
        docs_by_subject.setdefault(d.subject_id, []).append(d)

    curated_res = (
        db.query(LearningResource)
        .filter(
            LearningResource.is_active.is_(True),
            (LearningResource.created_by_student_id.is_(None))
            | (LearningResource.created_by_student_id == student.id),
        )
        .all()
    )
    res_titles_by_topic: dict[int, list[str]] = {}
    res_titles_by_subject: dict[int, list[str]] = {}
    for r in curated_res:
        if r.topic_id:
            res_titles_by_topic.setdefault(r.topic_id, []).append(r.title)
        res_titles_by_subject.setdefault(r.subject_id, []).append(r.title)

    goals_data = list_goals(db, student)
    goals_list = goals_data.goals
    goals_by_topic: dict[int, list[str]] = {}
    goals_by_subject: dict[int, list[str]] = {}
    for g in goals_list:
        if g.status == "active":
            if g.topic_id:
                goals_by_topic.setdefault(g.topic_id, []).append(g.title)
            goals_by_subject.setdefault(g.subject_id, []).append(g.title)

    latest_checkin = (
        db.query(StudentCheckIn)
        .filter(StudentCheckIn.student_id == student.id, StudentCheckIn.is_active.is_(True))
        .order_by(StudentCheckIn.created_at.desc(), StudentCheckIn.id.desc())
        .first()
    )
    active_checkin_resp = _serialize_checkin(latest_checkin, subject_map, topic_map) if latest_checkin else None

    reported_difficult_topics = {t.lower() for t in (profile.difficult_topics or [])}
    reported_difficult_subjects = {s.lower() for s in (profile.difficult_subjects or [])}

    # Precompute basic accuracy lookup for prerequisite gap evaluation
    acc_by_topic: dict[int, float | None] = {}
    for tid_k, tp in topic_perf_map.items():
        if tp.get("questions_attempted", 0) > 0:
            acc_by_topic[tid_k] = float(tp.get("accuracy_percentage", 0.0))
        else:
            acc_by_topic[tid_k] = None

    # Build TopicLearningState & Early Learning Difficulty Indicator for every active topic
    topic_states: list[TopicLearningStateResponse] = []
    all_indicators: list[TopicDifficultyIndicatorResponse] = []
    indicator_counts = {
        "Insufficient evidence": 0,
        "On track": 0,
        "Needs attention": 0,
        "Needs additional support": 0,
    }
    state_by_tid: dict[int, TopicLearningStateResponse] = {}

    for t in ordered_topics:
        subj_name = subject_map.get(t.subject_id, "Subject")
        tp = topic_perf_map.get(t.id)
        attempted_q = int(tp.get("questions_attempted", 0)) if tp else 0
        is_unassessed = attempted_q == 0
        assess_acc = round(float(tp["accuracy_percentage"]), 1) if (tp and not is_unassessed) else None
        assess_level = tp.get("derived_knowledge_level") if (tp and not is_unassessed) else None
        ev_strength = tp.get("evidence_strength", "Insufficient") if (tp and not is_unassessed) else "Insufficient"
        assess_trend = _compute_trend(assess_scores_by_topic.get(t.id, []))

        p_scores = practice_scores_by_topic.get(t.id, [])
        practice_acc = round(sum(p_scores) / len(p_scores), 1) if p_scores else None
        practice_trend = _compute_trend(p_scores)

        # Prerequisite checks: distinguish assessed weak prereqs vs unassessed prereqs
        prereq_gaps: list[str] = []
        for raw_pid in (t.prerequisite_topic_ids or []):
            try:
                pid = int(raw_pid)
            except (TypeError, ValueError):
                continue
            p_acc = acc_by_topic.get(pid)
            p_name = topic_map.get(pid)
            if p_name and p_acc is not None and p_acc < settings.weak_topic_threshold:
                prereq_gaps.append(f"{p_name} ({p_acc:.0f}% accuracy)")

        rev_row = rev_by_topic.get(t.id)
        if rev_row is None:
            rev_status = "unscheduled"
            next_rev_str = None
        elif rev_row.next_review_date < today:
            rev_status = "overdue"
            next_rev_str = rev_row.next_review_date.isoformat()
        elif rev_row.next_review_date == today:
            rev_status = "due"
            next_rev_str = rev_row.next_review_date.isoformat()
        else:
            rev_status = "scheduled"
            next_rev_str = rev_row.next_review_date.isoformat()

        confusion_signals = confusion_by_topic.get(t.id, 0)
        simple_reqs = simple_req_by_topic.get(t.id, 0)
        missed_cnt = missed_by_topic.get(t.id, 0)
        again_cnt = again_rev_by_topic.get(t.id, 0)
        self_reported_diff = (
            t.name.lower() in reported_difficult_topics or subj_name.lower() in reported_difficult_subjects
        )
        checkin_matches_topic = bool(
            latest_checkin
            and (latest_checkin.topic_id == t.id or (latest_checkin.topic_id is None and latest_checkin.subject_id == t.subject_id))
            and (
                latest_checkin.mood_state in ("confused", "frustrated", "overwhelmed")
                or latest_checkin.needs_simpler_explanation
            )
        )

        tot_acts = total_by_topic.get(t.id, 0)
        comp_acts = completed_by_topic.get(t.id, 0)
        consistency_pct = round(100.0 * comp_acts / tot_acts, 1) if tot_acts > 0 else 0.0

        # Deterministic Early Learning Difficulty Indicator
        reasons: list[str] = []
        actions: list[str] = []
        severity_signals = 0

        if assess_acc is not None and assess_acc < settings.weak_topic_threshold:
            severity_signals += 2
            reasons.append(f"Low diagnostic assessment accuracy ({assess_acc:.0f}% across {attempted_q} question(s)).")
            actions.append(f"Review foundational concepts for {t.name} in the AI Tutor.")
        if assess_trend == "declining":
            severity_signals += 1
            reasons.append("Declining accuracy across recent diagnostic assessments.")
        if practice_acc is not None and practice_acc < 60.0:
            severity_signals += 1
            reasons.append(f"Low adaptive practice accuracy ({practice_acc:.0f}% average).")
            actions.append(f"Complete Beginner-level practice on {t.name} and review incorrect answers.")
        if prereq_gaps:
            severity_signals += 1
            reasons.append(f"Prerequisite knowledge gap detected: {', '.join(prereq_gaps)}.")
            actions.append(f"Revise prerequisite topic(s): {', '.join(prereq_gaps)}.")
        if confusion_signals > 0 or simple_reqs >= 2:
            severity_signals += 1
            reasons.append("Repeated requests for simpler explanations or reported confusion in AI Tutor.")
            actions.append("Switch AI Tutor explanation mode to Simple Language or Examples & Analogies.")
        if again_cnt >= 1 or rev_status == "overdue":
            severity_signals += 1
            reasons.append("Spaced repetition review overdue or recalled as difficult ('Again').")
            actions.append(f"Complete due spaced-repetition review for {t.name}.")
        if missed_cnt >= 1:
            severity_signals += 1
            reasons.append(f"{missed_cnt} missed study plan activity slot(s) on this topic.")
            actions.append("Preview adaptive rescheduling in My Study Planner to catch up.")
        if self_reported_diff or checkin_matches_topic:
            severity_signals += 1
            reasons.append("Student explicitly reported this area as challenging or needing clearer explanation.")
            actions.append("Work through one step-by-step worked example before timed practice.")

        if is_unassessed and not p_scores and confusion_signals == 0 and missed_cnt == 0 and not checkin_matches_topic:
            indicator_level = "Insufficient evidence"
            reasons = [
                f"No diagnostic assessment or practice attempts recorded yet for {t.name}; not classified as weak."
            ]
            actions = [f"Take a baseline diagnostic assessment on {t.name} to measure current readiness."]
            next_act = f"Take baseline assessment on {t.name}"
            next_page = "Take Assessment"
        elif severity_signals >= 3 or (assess_acc is not None and assess_acc < 50.0 and (practice_acc is not None and practice_acc < 60.0 or confusion_signals > 0 or bool(prereq_gaps))):
            indicator_level = "Needs additional support"
            next_act = actions[0] if actions else f"Get simpler step-by-step tutor walkthrough for {t.name}"
            next_page = "AI Tutor" if (confusion_signals > 0 or assess_acc is None or assess_acc < 60.0) else "Adaptive Practice"
        elif severity_signals >= 1:
            indicator_level = "Needs attention"
            next_act = actions[0] if actions else f"Targeted practice on {t.name}"
            next_page = "Revision Schedule" if rev_status in ("overdue", "due") else "Adaptive Practice"
        else:
            indicator_level = "On track"
            reasons = [
                f"Consistent performance on {t.name} (Assessment: {assess_acc:.0f}%{f', Practice: {practice_acc:.0f}%' if practice_acc is not None else ''})."
                if assess_acc is not None
                else f"Positive practice progress ({practice_acc:.0f}%) with no negative difficulty signals."
            ]
            actions = [f"Advance to Intermediate/Advanced practice or schedule periodic revision for {t.name}."]
            next_act = f"Schedule periodic revision or advanced practice on {t.name}"
            next_page = "Adaptive Practice"

        indicator_counts[indicator_level] += 1
        ind_obj = TopicDifficultyIndicatorResponse(
            topic_id=t.id,
            topic_name=t.name,
            subject_id=t.subject_id,
            subject_name=subj_name,
            indicator_level=indicator_level,
            is_unassessed=is_unassessed,
            evidence_strength=ev_strength,
            assessment_accuracy=assess_acc,
            practice_accuracy=practice_acc,
            confusion_signals=confusion_signals,
            missed_activities_count=missed_cnt,
            reasons=reasons,
            recommended_actions=actions,
        )
        all_indicators.append(ind_obj)

        aligned_goals = list(dict.fromkeys(goals_by_topic.get(t.id, []) + goals_by_subject.get(t.subject_id, [])))[:4]
        state_obj = TopicLearningStateResponse(
            topic_id=t.id,
            topic_name=t.name,
            subject_id=t.subject_id,
            subject_name=subj_name,
            assessed_knowledge_level=assess_level,
            assessment_accuracy=assess_acc,
            recent_assessment_trend=assess_trend,
            practice_accuracy=practice_acc,
            practice_trend=practice_trend,
            frequently_incorrect_concepts=wrong_concepts_by_topic.get(t.id, [])[:3],
            prerequisite_gaps=prereq_gaps,
            is_unassessed=is_unassessed,
            evidence_strength=ev_strength,
            confusion_signals=confusion_signals,
            revision_status=rev_status,
            next_review_date=next_rev_str,
            study_consistency_percent=consistency_pct,
            aligned_goals=aligned_goals,
            difficulty_indicator=ind_obj,
            recommended_next_activity=next_act,
            target_page=next_page,
        )
        topic_states.append(state_obj)
        state_by_tid[t.id] = state_obj

    # Topics needing support or attention sorted first
    severity_rank = {"Needs additional support": 0, "Needs attention": 1, "Insufficient evidence": 2, "On track": 3}
    topics_needing_attention = sorted(
        [ind for ind in all_indicators if ind.indicator_level in ("Needs additional support", "Needs attention")],
        key=lambda x: (severity_rank[x.indicator_level], -(x.confusion_signals + x.missed_activities_count), x.assessment_accuracy if x.assessment_accuracy is not None else 101.0),
    )

    # Check upcoming exams within 7 days
    has_upcoming_exam = False
    for ex in (avail.exam_dates or []):
        try:
            d_ex = date.fromisoformat(str(ex.get("exam_date")))
            if 0 <= (d_ex - today).days <= 7:
                has_upcoming_exam = True
        except ValueError:
            continue
    if any(g.category == "exam_prep" and g.status == "active" and g.target_date and 0 <= (g.target_date - today).days <= 7 for g in goals_list):
        has_upcoming_exam = True

    overdue_rev_count = sum(1 for r in revisions if r.next_review_date < today)
    due_rev_count = sum(1 for r in revisions if r.next_review_date == today)
    total_confusions = sum(confusion_by_topic.values())
    has_prereq_gaps = any(bool(ts.prerequisite_gaps) for ts in topic_states)

    # Determine adaptive teaching strategy (with explicit check-in & student override integration)
    rationale: list[str] = []
    auto_strategy_key = "guided_practice_reinforcement"

    if latest_checkin and latest_checkin.mood_state in ("overwhelmed", "tired"):
        auto_strategy_key = "light_manageable_session"
        rationale.append(f"Recent check-in reported feeling '{latest_checkin.mood_state}'; recommending a manageable short block.")
    elif latest_checkin and (latest_checkin.mood_state in ("confused", "frustrated") or latest_checkin.needs_simpler_explanation):
        auto_strategy_key = "simpler_alternative_examples"
        rationale.append("Explicit check-in requested simpler explanations or flagged confusion/frustration.")
    elif total_confusions >= 2:
        auto_strategy_key = "simpler_alternative_examples"
        rationale.append("Multiple recent tutor signals indicated explanations felt too difficult.")
    elif has_upcoming_exam or overdue_rev_count >= 2:
        auto_strategy_key = "exam_focused_revision"
        rationale.append("Upcoming exam window or multiple overdue revisions detected.")
    elif has_prereq_gaps:
        auto_strategy_key = "prerequisite_recovery"
        rationale.append("Prerequisite concept gaps appear upstream of topics needing support.")
    elif latest_checkin and latest_checkin.mood_state == "confident" and not topics_needing_attention and perf.get("assessment_derived_knowledge_level") in ("Proficient", "Advanced"):
        auto_strategy_key = "deep_challenge_problem_solving"
        rationale.append("High confidence plus strong assessed proficiency support deeper Advanced challenges.")
    elif perf.get("assessment_derived_knowledge_level") == "Beginner" or (not completed_sessions and profile.self_assessed_knowledge_level == "Beginner"):
        auto_strategy_key = "foundational_step_by_step"
        rationale.append("Foundational Beginner scaffolding matches current readiness level.")
    else:
        auto_strategy_key = "guided_practice_reinforcement"
        rationale.append("Balanced conceptual explanation and guided practice fit current progress.")

    override_key = profile.preferred_teaching_strategy
    is_overridden = bool(override_key and override_key in _STRATEGY_CATALOG)
    final_key = override_key if is_overridden else auto_strategy_key
    if is_overridden:
        rationale.append(f"Student explicitly selected strategy override '{_STRATEGY_CATALOG[final_key]['title']}'.")

    strat_meta = _STRATEGY_CATALOG[final_key]
    teaching_strategy = AdaptiveTeachingStrategyResponse(
        strategy_key=final_key,
        strategy_title=strat_meta["title"],
        is_overridden=is_overridden,
        override_key=override_key if is_overridden else None,
        recommended_response_mode=strat_meta["response_mode"],
        recommended_response_mode_label=_MODE_LABEL_BY_KEY.get(strat_meta["response_mode"], strat_meta["response_mode"]),
        recommended_difficulty=strat_meta["difficulty"],
        recommended_session_minutes=strat_meta["session_minutes"],
        rationale=rationale,
        pedagogical_tactics=list(strat_meta["tactics"]),
    )

    # Proactive deduplicated Mentor Recommendations (never auto-modify plans!)
    candidate_recs: list[dict[str, Any]] = []

    if latest_checkin and latest_checkin.mood_state in ("confused", "frustrated", "overwhelmed", "tired"):
        mood = latest_checkin.mood_state
        if mood in ("overwhelmed", "tired"):
            candidate_recs.append(
                {
                    "dedup_key": f"checkin-{latest_checkin.id}-{mood}",
                    "action_type": "light_study_session",
                    "title": f"Switch to a lighter 15-min review ({mood.title()} check-in)",
                    "subject_id": latest_checkin.subject_id,
                    "topic_id": latest_checkin.topic_id,
                    "priority": "high",
                    "reason": f"Your active check-in noted feeling {mood}. Smaller manageable sessions protect consistency without burnout.",
                    "evidence_summary": f"Check-in recorded at {latest_checkin.created_at.strftime('%Y-%m-%d %H:%M UTC')}.",
                    "suggested_next_step": "Run one focused 15-minute Study Timer block or key-point summary.",
                    "target_page": "Study Timer",
                }
            )
        else:
            candidate_recs.append(
                {
                    "dedup_key": f"checkin-{latest_checkin.id}-{mood}",
                    "action_type": "simpler_tutor_mode",
                    "title": "Try a simpler step-by-step explanation in AI Tutor",
                    "subject_id": latest_checkin.subject_id,
                    "topic_id": latest_checkin.topic_id,
                    "priority": "high",
                    "reason": "Your check-in flagged confusion/frustration or requested simpler language.",
                    "evidence_summary": "Explicit student check-in signal.",
                    "suggested_next_step": "Open AI Tutor with Simple Language or Examples & Analogies mode enabled.",
                    "target_page": "AI Tutor",
                }
            )

    if missed_acts_list:
        first_missed = missed_acts_list[0]
        candidate_recs.append(
            {
                "dedup_key": f"missed-plan-{first_missed.plan_id}",
                "action_type": "reschedule_missed",
                "title": f"Review {len(missed_acts_list)} missed study activity slot(s)",
                "subject_id": first_missed.subject_id,
                "topic_id": first_missed.topic_id,
                "priority": "high",
                "reason": "Missed scheduled tasks were detected without auto-modifying your study plan.",
                "evidence_summary": f"Oldest missed slot: {first_missed.title} ({first_missed.scheduled_date}).",
                "suggested_next_step": "Open My Study Planner to preview non-destructive rescheduling.",
                "target_page": "My Study Planner",
            }
        )

    if overdue_rev_count > 0 or due_rev_count > 0:
        due_row = next((r for r in revisions if r.next_review_date <= today), revisions[0])
        t_name = topic_map.get(due_row.topic_id, "Topic")
        candidate_recs.append(
            {
                "dedup_key": f"revision-due-{today.isoformat()}",
                "action_type": "complete_revision",
                "title": f"Complete {overdue_rev_count + due_rev_count} due/overdue spaced revision(s)",
                "subject_id": due_row.subject_id,
                "topic_id": due_row.topic_id,
                "priority": "high" if overdue_rev_count > 0 else "medium",
                "reason": f"Spaced repetition recall check is ready starting with {t_name}.",
                "evidence_summary": f"{overdue_rev_count} overdue, {due_rev_count} due today.",
                "suggested_next_step": "Open Revision Schedule and rate recall honestly.",
                "target_page": "Revision Schedule",
            }
        )

    for ind in topics_needing_attention[:3]:
        ts = state_by_tid[ind.topic_id]
        if ts.prerequisite_gaps:
            candidate_recs.append(
                {
                    "dedup_key": f"prereq-gap-{ind.topic_id}",
                    "action_type": "revise_prerequisite",
                    "title": f"Revise prerequisites before advancing {ind.topic_name}",
                    "subject_id": ind.subject_id,
                    "topic_id": ind.topic_id,
                    "priority": "high",
                    "reason": f"{ind.topic_name} shows prerequisite gaps: {', '.join(ts.prerequisite_gaps)}.",
                    "evidence_summary": "; ".join(ind.reasons),
                    "suggested_next_step": f"Review prerequisite material in Learning Resources or AI Tutor first.",
                    "target_page": "Learning Resources",
                }
            )
        else:
            candidate_recs.append(
                {
                    "dedup_key": f"support-topic-{ind.topic_id}",
                    "action_type": "targeted_practice",
                    "title": f"Support needed on {ind.topic_name} ({ind.indicator_level})",
                    "subject_id": ind.subject_id,
                    "topic_id": ind.topic_id,
                    "priority": "high" if ind.indicator_level == "Needs additional support" else "medium",
                    "reason": ind.reasons[0] if ind.reasons else f"{ind.topic_name} requires targeted practice.",
                    "evidence_summary": f"Diagnostic: {ind.assessment_accuracy if ind.assessment_accuracy is not None else 'N/A'}% | Practice: {ind.practice_accuracy if ind.practice_accuracy is not None else 'N/A'}%",
                    "suggested_next_step": ind.recommended_actions[0] if ind.recommended_actions else "Complete targeted practice.",
                    "target_page": ts.target_page,
                }
            )

    if not completed_sessions:
        first_top = ordered_topics[0] if ordered_topics else None
        candidate_recs.append(
            {
                "dedup_key": "baseline-diagnostic-assessment",
                "action_type": "baseline_assessment",
                "title": "Attempt a baseline diagnostic assessment",
                "subject_id": first_top.subject_id if first_top else None,
                "topic_id": first_top.id if first_top else None,
                "priority": "high",
                "reason": "No diagnostic assessment history exists yet; unassessed topics need measured evidence.",
                "evidence_summary": f"{indicator_counts['Insufficient evidence']} topics currently have insufficient evidence.",
                "suggested_next_step": "Open Take Assessment to benchmark your strongest and weakest topics.",
                "target_page": "Take Assessment",
            }
        )

    if docs and len(candidate_recs) < 5:
        d0 = docs[0]
        candidate_recs.append(
            {
                "dedup_key": f"study-uploaded-doc-{d0.id}",
                "action_type": "read_uploaded_material",
                "title": f"Practice or ask questions from '{d0.title}'",
                "subject_id": d0.subject_id,
                "topic_id": d0.topic_id,
                "priority": "medium",
                "reason": "You have indexed study notes ready for grounded RAG Q&A and practice generation.",
                "evidence_summary": f"Uploaded material indexed with {d0.chunk_count} chunk(s).",
                "suggested_next_step": "Generate note-grounded questions in Adaptive Practice or ask the AI Tutor.",
                "target_page": "Adaptive Practice",
            }
        )

    if not goals_list:
        candidate_recs.append(
            {
                "dedup_key": "create-first-goal",
                "action_type": "review_goal",
                "title": "Set your first measurable Academic Goal",
                "subject_id": subjects[0].id if subjects else None,
                "topic_id": None,
                "priority": "medium",
                "reason": "Active goals guide weekly study plan topic prioritization and progress tracking.",
                "evidence_summary": "0 active academic goals currently configured.",
                "suggested_next_step": "Open Academic Goals to define a subject or exam target.",
                "target_page": "Academic Goals",
            }
        )

    upserted_rows: list[MentorRecommendationLog] = []
    for item in candidate_recs:
        upserted_rows.append(_upsert_mentor_recommendation(db, student.id, **item))
    db.commit()
    for r in upserted_rows:
        db.refresh(r)

    active_recs = [
        MentorRecommendationResponse(
            id=r.id,
            action_type=r.action_type,
            title=r.title,
            subject_id=r.subject_id,
            subject_name=subject_map.get(r.subject_id) if r.subject_id else None,
            topic_id=r.topic_id,
            topic_name=topic_map.get(r.topic_id) if r.topic_id else None,
            priority=r.priority,
            reason=r.reason,
            evidence_summary=r.evidence_summary,
            suggested_next_step=r.suggested_next_step,
            target_page=r.target_page,
            status=r.status,
        )
        for r in upserted_rows
        if r.status == "active"
    ]

    # Personalized Learning Path respecting prerequisite order
    path_nodes: list[LearningPathNodeResponse] = []
    prof_cnt = attn_cnt = unass_cnt = 0
    for idx, t in enumerate(ordered_topics, start=1):
        ts = state_by_tid[t.id]
        ind = ts.difficulty_indicator
        if ts.is_unassessed and ts.practice_accuracy is None:
            n_stat = "Unassessed"
            unass_cnt += 1
            sug_diff = "Beginner"
        elif ind.indicator_level in ("Needs additional support", "Needs attention"):
            n_stat = "Needs Support"
            attn_cnt += 1
            sug_diff = "Beginner" if (ts.assessment_accuracy or 100.0) < 60.0 else "Intermediate"
        elif ts.assessment_accuracy is not None and ts.assessment_accuracy >= 80.0:
            n_stat = "Proficient"
            prof_cnt += 1
            sug_diff = "Advanced"
        else:
            n_stat = "In Progress"
            sug_diff = "Intermediate"

        prereq_names = [
            topic_map[int(pid)]
            for pid in (t.prerequisite_topic_ids or [])
            if str(pid).isdigit() and int(pid) in topic_map
        ]
        res_suggestions = res_titles_by_topic.get(t.id, [])[:2] or res_titles_by_subject.get(t.subject_id, [])[:2]
        t_docs_cnt = len(docs_by_topic.get(t.id, []))
        path_nodes.append(
            LearningPathNodeResponse(
                order_index=idx,
                subject_id=t.subject_id,
                subject_name=subject_map.get(t.subject_id, "Subject"),
                topic_id=t.id,
                topic_name=t.name,
                node_status=n_stat,
                indicator_level=ind.indicator_level,
                prerequisite_topic_names=prereq_names,
                suggested_practice_difficulty=sug_diff,
                revision_status=ts.revision_status,
                suggested_resources=res_suggestions,
                uploaded_materials_count=t_docs_cnt,
                recommended_action=ts.recommended_next_activity,
                target_page=ts.target_page,
            )
        )

    pos_label = (
        f"{prof_cnt} proficient · {attn_cnt} need attention · {unass_cnt} unassessed (out of {len(path_nodes)} topics)"
    )
    learning_path = PersonalizedLearningPathResponse(
        current_position_label=pos_label,
        completed_or_proficient_count=prof_cnt,
        attention_needed_count=attn_cnt,
        unassessed_count=unass_cnt,
        total_topics=len(path_nodes),
        nodes=path_nodes,
    )

    # Recent real events & advanced analytics breakdown
    recent_events: list[dict] = []
    for s in completed_sessions[-4:]:
        recent_events.append(
            {
                "type": "Diagnostic Assessment",
                "title": f"{subject_map.get(s.subject_id, 'Subject')} Assessment",
                "detail": f"{s.difficulty_level} · {s.result.percentage:.1f}%" if s.result else s.difficulty_level,
                "timestamp": (s.submitted_at or s.started_at).isoformat(),
            }
        )
    for ps in practice_sessions[-4:]:
        recent_events.append(
            {
                "type": "Adaptive Practice",
                "title": f"{subject_map.get(ps.subject_id, 'Subject')} ({topic_map.get(ps.topic_id) or 'Mixed'})",
                "detail": f"{ps.difficulty_level} · {float(ps.score_percentage or 0.0):.1f}%",
                "timestamp": (ps.submitted_at or ps.started_at).isoformat(),
            }
        )
    for ss in study_sessions[-4:]:
        recent_events.append(
            {
                "type": f"Study ({ss.entry_mode.title()})",
                "title": topic_map.get(ss.topic_id) or subject_map.get(ss.subject_id, "Study Block"),
                "detail": f"{ss.duration_minutes} min",
                "timestamp": (ss.ended_at or ss.started_at).isoformat(),
            }
        )
    recent_events.sort(key=lambda x: x["timestamp"], reverse=True)

    active_goals = [g for g in goals_list if g.status == "active"]
    completed_goals = [g for g in goals_list if g.status == "completed"]
    avg_goal_prog = (
        round(sum(g.progress_percentage for g in active_goals) / len(active_goals), 1)
        if active_goals
        else 0.0
    )

    analytics = MentorAnalyticsBreakdown(
        practice_trend=practice_trend_series,
        planned_vs_completed_weekly={
            "planned_minutes": planned_min_week,
            "completed_minutes": completed_min_week,
        },
        study_consistency_days_last_7=len(active_days_last_7),
        active_goals_count=len(active_goals),
        completed_goals_count=len(completed_goals),
        average_goal_progress_percent=avg_goal_prog,
        revision_completed_count=len(rev_history),
        revision_due_or_overdue_count=overdue_rev_count + due_rev_count,
        difficulty_indicator_counts=indicator_counts,
        recent_learning_events=recent_events[:8],
    )

    has_history = bool(
        completed_sessions or practice_sessions or study_sessions or plan_acts or revisions or docs
    )
    if not has_history:
        overall_label = "New Learner Baseline — Ready for Onboarding"
        feedback = [
            "Complete a baseline diagnostic assessment so the AI Mentor can calibrate topic readiness.",
            "Upload lecture notes or PDFs to unlock note-grounded RAG tutoring and practice questions.",
        ]
    elif indicator_counts["Needs additional support"] > 0:
        overall_label = "Targeted Support Recommended"
        feedback = [
            f"{indicator_counts['Needs additional support']} topic(s) show multiple converging difficulty signals; follow top Mentor recommendations first.",
            f"Study consistency: active on {len(active_days_last_7)}/7 recent days ({completed_min_week} confirmed min recorded).",
        ]
    elif indicator_counts["Needs attention"] > 0:
        overall_label = "Steady Progress — Minor Review Needed"
        feedback = [
            f"{indicator_counts['On track']} topic(s) are on track while {indicator_counts['Needs attention']} need attention.",
            f"Weekly study effort: {completed_min_week} confirmed min vs {planned_min_week} planned min (time alone does not replace assessment mastery checks).",
        ]
    else:
        overall_label = "On Track"
        feedback = [
            f"All assessed topics are currently on track with {len(active_days_last_7)}/7 active days this week.",
            "Continue periodic spaced repetition and explore unassessed topics in your learning path.",
        ]

    return MentorOverviewResponse(
        student_name=student.full_name,
        has_learning_history=has_history,
        overall_status_label=overall_label,
        heuristic_disclaimer=_HEURISTIC_DISCLAIMER,
        active_checkin=active_checkin_resp,
        teaching_strategy=teaching_strategy,
        top_recommendations=active_recs,
        topics_needing_attention=topics_needing_attention,
        all_difficulty_indicators=all_indicators,
        topic_states=topic_states,
        learning_path=learning_path,
        analytics=analytics,
        progress_feedback=feedback,
    )


def generate_mentor_coaching_summary(db: Session, student: Student) -> MentorSummaryResponse:
    """Generate an optional natural-language coaching summary via Ollama with deterministic fallback."""
    overview = build_mentor_overview(db, student)
    attention_names = [t.topic_name for t in overview.topics_needing_attention[:3]]
    top_actions = [r.title for r in overview.top_recommendations[:3]]

    facts = (
        f"Student: {overview.student_name}. Status: {overview.overall_status_label}. "
        f"Recommended teaching strategy: {overview.teaching_strategy.strategy_title} "
        f"(AI Tutor mode: {overview.teaching_strategy.recommended_response_mode_label}, "
        f"session {overview.teaching_strategy.recommended_session_minutes} min). "
        f"Topics needing support/attention: {', '.join(attention_names) if attention_names else 'None recorded yet'}. "
        f"Priority actions: {'; '.join(top_actions) if top_actions else 'Start baseline assessment'}. "
        f"Study effort last 7 days: {overview.analytics.planned_vs_completed_weekly['completed_minutes']} min "
        f"across {overview.analytics.study_consistency_days_last_7}/7 days."
    )

    llm_res = generate_chat_completion(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an encouraging, strictly factual academic mentor. Summarize only the observed metrics provided. "
                    "Never invent scores, medical/psychological claims, or unverified mastery. Keep it under 120 words."
                ),
            },
            {"role": "user", "content": f"Write a concise coaching note based strictly on:\n{facts}"},
        ],
        timeout_seconds=min(60, get_settings().ollama_tutor_timeout_seconds),
        temperature=0.3,
    )

    if llm_res.status == "completed" and llm_res.content.strip():
        return MentorSummaryResponse(
            summary_text=llm_res.content.strip(),
            source="ollama",
            model_name=llm_res.model_name,
            generated_at=datetime.now(timezone.utc),
        )

    deterministic_summary = (
        f"**Mentor Status ({overview.overall_status_label}):** "
        f"Using **{overview.teaching_strategy.strategy_title}** "
        f"({overview.teaching_strategy.recommended_session_minutes}-min blocks, "
        f"{overview.teaching_strategy.recommended_response_mode_label}). "
        + (
            f"Focus next on **{', '.join(attention_names)}**. "
            if attention_names
            else "No weak assessed gaps flagged yet — "
        )
        + (f"Top next step: {top_actions[0]}." if top_actions else "Attempt a diagnostic assessment to establish your baseline.")
    )
    return MentorSummaryResponse(
        summary_text=deterministic_summary,
        source="deterministic",
        model_name=None,
        generated_at=datetime.now(timezone.utc),
    )
