"""Deterministic personalized recommendation engine with PostgreSQL persistence."""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.models.recommendation import LearningRecommendation
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.adaptive_learning_service import compute_adaptive_summary
from backend.services.performance_service import compute_student_performance


def refresh_student_recommendations(
    db: Session,
    student: Student,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Recompute and persist deduplicated recommendations from current profile and performance."""
    cfg = settings or get_settings()
    profile = student.profile
    daily_goal = profile.daily_study_goal if profile else 60
    pace = profile.preferred_learning_pace if profile else "moderate"
    style = profile.preferred_learning_style if profile else "Step-by-Step"
    self_level = profile.self_assessed_knowledge_level if profile else "Beginner"
    subjects_studied = (profile.subjects_studied or []) if profile else []
    difficult_subjects = (profile.difficult_subjects or []) if profile else []
    difficult_topics = (profile.difficult_topics or []) if profile else []

    perf = compute_student_performance(db, student, cfg)
    adaptive = compute_adaptive_summary(
        daily_study_goal=daily_goal,
        preferred_pace=pace,
        preferred_style=style,
        self_assessed_level=self_level,
        total_assessments=perf["total_assessments_completed"],
        overall_average=perf["overall_average_score"],
        weak_topics=perf["weak_topics"],
        revision_topics=perf["topics_requiring_revision"],
        settings=cfg,
    )

    subjects = list(
        db.scalars(select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.id))
    )
    topics = list(
        db.scalars(
            select(Topic)
            .where(Topic.is_active.is_(True))
            .order_by(Topic.subject_id, Topic.sequence_order, Topic.id)
        )
    )
    subject_by_id = {s.id: s for s in subjects}
    topic_by_id = {t.id: t for t in topics}

    assessed_topic_map = {tp["topic_id"]: tp for tp in perf["topic_performance"]}
    candidates: list[dict[str, Any]] = []

    def _add_candidate(item: dict[str, Any]) -> None:
        key = (item["category"], item["title"].lower())
        if not any((c["category"], c["title"].lower()) == key for c in candidates):
            candidates.append(item)

    # 1. Insufficient history / diagnostic onboarding rule
    if not perf["has_assessments"]:
        target_subject = next(
            (s for s in subjects if s.name.lower() in {x.lower() for x in (difficult_subjects or subjects_studied)}),
            subjects[0] if subjects else None,
        )
        first_topic = next(
            (t for t in topics if target_subject and t.subject_id == target_subject.id),
            topics[0] if topics else None,
        )
        _add_candidate(
            {
                "category": "next_assessment",
                "title": f"Start Diagnostic Assessment: {target_subject.name if target_subject else 'Core Subject'}",
                "description": (
                    f"Take a 5-question {adaptive['recommended_difficulty']} diagnostic assessment "
                    f"to measure your current knowledge rather than relying only on self-assessment."
                ),
                "reason": "No completed assessments found yet; baseline assessment evidence is required.",
                "subject_id": target_subject.id if target_subject else None,
                "topic_id": first_topic.id if first_topic else None,
                "subject_name": target_subject.name if target_subject else None,
                "topic_name": first_topic.name if first_topic else None,
                "priority_level": "high",
                "suggested_difficulty": adaptive["recommended_difficulty"],
            }
        )

    # 2. Weak topics -> Topics to revise + prerequisite check + practice questions
    for tp in perf["topic_performance"]:
        if tp["status"] == "Weak":
            topic_obj = topic_by_id.get(tp["topic_id"])
            prereq_names = [
                topic_by_id[pid].name
                for pid in (topic_obj.prerequisite_topic_ids or [])
                if pid in topic_by_id
            ] if topic_obj else []
            prereq_note = (
                f" Review prerequisite topic(s) first: {', '.join(prereq_names)}."
                if prereq_names
                else ""
            )
            _add_candidate(
                {
                    "category": "topic_to_revise",
                    "title": f"Revise Weak Topic: {tp['topic_name']}",
                    "description": (
                        f"Revisit core definitions and worked examples using a {style} approach.{prereq_note}"
                    ),
                    "reason": (
                        f"Assessment accuracy is {tp['accuracy_percentage']:.1f}% "
                        f"({tp['correct_answers']}/{tp['questions_attempted']} correct, {tp['evidence_strength']} evidence)."
                    ),
                    "subject_id": tp["subject_id"] or None,
                    "topic_id": tp["topic_id"],
                    "subject_name": tp["subject_name"],
                    "topic_name": tp["topic_name"],
                    "priority_level": "high",
                    "suggested_difficulty": "Beginner",
                }
            )
            _add_candidate(
                {
                    "category": "practice_questions",
                    "title": f"Targeted Beginner Practice: {tp['topic_name']}",
                    "description": "Complete 5 foundational Beginner questions and read every answer explanation carefully.",
                    "reason": f"Low accuracy ({tp['accuracy_percentage']:.1f}%) indicates foundational gaps.",
                    "subject_id": tp["subject_id"] or None,
                    "topic_id": tp["topic_id"],
                    "subject_name": tp["subject_name"],
                    "topic_name": tp["topic_name"],
                    "priority_level": "high",
                    "suggested_difficulty": "Beginner",
                }
            )

        elif tp["status"] == "Needs Revision":
            _add_candidate(
                {
                    "category": "topic_to_revise",
                    "title": f"Consolidate Topic: {tp['topic_name']}",
                    "description": (
                        f"Practice 5 Intermediate questions on {tp['topic_name']} to push mastery above {cfg.strong_topic_threshold:.0f}%."
                    ),
                    "reason": f"Moderate accuracy ({tp['accuracy_percentage']:.1f}%) suggests partial understanding.",
                    "subject_id": tp["subject_id"] or None,
                    "topic_id": tp["topic_id"],
                    "subject_name": tp["subject_name"],
                    "topic_name": tp["topic_name"],
                    "priority_level": "medium",
                    "suggested_difficulty": "Intermediate",
                }
            )

    # 3. Topics to learn next & learning sequence (respecting prerequisites & strong topics)
    strong_topic_ids = {
        tp["topic_id"] for tp in perf["topic_performance"] if tp["status"] == "Strong"
    }
    next_topic_obj = None
    for t in topics:
        if t.id not in assessed_topic_map:
            prereqs = set(t.prerequisite_topic_ids or [])
            if not prereqs or prereqs.issubset(strong_topic_ids):
                next_topic_obj = t
                break
    if next_topic_obj is None:
        next_topic_obj = next((t for t in topics if t.id not in assessed_topic_map), None)

    if next_topic_obj is not None:
        subj = subject_by_id.get(next_topic_obj.subject_id)
        _add_candidate(
            {
                "category": "next_topic",
                "title": f"Next Topic to Learn: {next_topic_obj.name}",
                "description": (
                    f"Explore '{next_topic_obj.name}' ({next_topic_obj.difficulty_level}) in "
                    f"{subj.name if subj else 'your curriculum'} with a diagnostic quiz afterward."
                ),
                "reason": (
                    "Prerequisites are satisfied or this is the next unassessed topic in sequence."
                ),
                "subject_id": subj.id if subj else None,
                "topic_id": next_topic_obj.id,
                "subject_name": subj.name if subj else None,
                "topic_name": next_topic_obj.name,
                "priority_level": "medium",
                "suggested_difficulty": adaptive["recommended_difficulty"],
            }
        )

    # 4. Recommended difficulty level & learning sequence
    _add_candidate(
        {
            "category": "difficulty_adjustment",
            "title": f"Recommended Assessment Difficulty: {adaptive['recommended_difficulty']}",
            "description": (
                f"Attempt upcoming practice at the {adaptive['recommended_difficulty']} level, "
                f"aligned with your {pace} learning pace and {style} preference."
            ),
            "reason": adaptive["adaptive_summary"],
            "subject_id": None,
            "topic_id": None,
            "subject_name": None,
            "topic_name": None,
            "priority_level": "medium",
            "suggested_difficulty": adaptive["recommended_difficulty"],
        }
    )

    sequence_topics = [t.name for t in topics[:3]]
    if perf["weak_topics"]:
        sequence_list = perf["weak_topics"][:2] + (
            [next_topic_obj.name] if next_topic_obj else []
        )
    else:
        sequence_list = sequence_topics
    if sequence_list:
        _add_candidate(
            {
                "category": "learning_sequence",
                "title": "Recommended Learning Sequence",
                "description": f"Follow this ordered path: {' -> '.join(sequence_list)}.",
                "reason": "Orders foundational or weak concepts ahead of subsequent dependent topics.",
                "subject_id": None,
                "topic_id": None,
                "subject_name": None,
                "topic_name": None,
                "priority_level": "low",
                "suggested_difficulty": adaptive["recommended_difficulty"],
            }
        )

    # 5. Study duration & self-reported priority areas
    _add_candidate(
        {
            "category": "study_duration",
            "title": f"Suggested Study Block: {adaptive['recommended_daily_study_minutes']} min/day",
            "description": (
                f"Split your {daily_goal}-minute daily study goal into focused 25-minute blocks "
                "with short post-quiz explanation reviews."
            ),
            "reason": f"Calibrated to your daily goal ({daily_goal} min) and {pace} pace.",
            "subject_id": None,
            "topic_id": None,
            "subject_name": None,
            "topic_name": None,
            "priority_level": "low",
            "suggested_difficulty": adaptive["recommended_difficulty"],
        }
    )

    if difficult_topics or difficult_subjects:
        focus_items = difficult_topics[:2] or difficult_subjects[:2]
        _add_candidate(
            {
                "category": "priority_area",
                "title": f"Self-Reported Priority Area: {', '.join(focus_items)}",
                "description": (
                    "Schedule an early diagnostic quiz in these self-reported challenging areas "
                    "to separate perceived difficulty from measured mastery."
                ),
                "reason": "Student listed these areas as difficult in their learning profile.",
                "subject_id": None,
                "topic_id": None,
                "subject_name": None,
                "topic_name": None,
                "priority_level": "medium",
                "suggested_difficulty": "Beginner",
            }
        )

    # Replace active recommendations atomically to prevent stale or duplicate rows
    db.execute(
        delete(LearningRecommendation).where(
            LearningRecommendation.student_id == student.id
        )
    )
    created_rows: list[LearningRecommendation] = []
    for item in candidates:
        row = LearningRecommendation(
            student_id=student.id,
            subject_id=item["subject_id"],
            topic_id=item["topic_id"],
            category=item["category"],
            title=item["title"],
            description=item["description"],
            reason=item["reason"],
            subject_name=item["subject_name"],
            topic_name=item["topic_name"],
            priority_level=item["priority_level"],
            suggested_difficulty=item["suggested_difficulty"],
            is_active=True,
        )
        db.add(row)
        created_rows.append(row)

    db.commit()
    for row in created_rows:
        db.refresh(row)

    return {
        "student_id": student.id,
        "self_assessed_knowledge_level": self_level,
        "assessment_derived_knowledge_level": perf["assessment_derived_knowledge_level"],
        "recommended_difficulty": adaptive["recommended_difficulty"],
        "recommended_daily_study_minutes": adaptive["recommended_daily_study_minutes"],
        "evidence_status": perf["evidence_status"],
        "adaptive_summary": adaptive["adaptive_summary"],
        "next_suggested_activity": adaptive["next_suggested_activity"],
        "recommendations": created_rows,
    }
