"""Student knowledge-level and performance analytics service."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.models.assessment import AssessmentResponse, AssessmentResult
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.adaptive_learning_service import (
    assess_evidence_strength,
    classify_knowledge_level,
)


def compute_student_performance(
    db: Session,
    student: Student,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Compute overall, subject-wise, topic-wise, and difficulty-wise analytics from real DB records."""
    cfg = settings or get_settings()
    profile = student.profile
    self_level = profile.self_assessed_knowledge_level if profile else "Beginner"

    results = list(
        db.scalars(
            select(AssessmentResult)
            .where(AssessmentResult.student_id == student.id)
            .order_by(AssessmentResult.created_at.asc(), AssessmentResult.id.asc())
        )
    )

    total_active_topics = db.scalar(
        select(func.count(Topic.id)).where(Topic.is_active.is_(True))
    ) or 0

    if not results:
        return {
            "has_assessments": False,
            "total_assessments_completed": 0,
            "total_questions_answered": 0,
            "correct_answer_percentage": None,
            "incorrect_answer_percentage": None,
            "overall_average_score": None,
            "latest_assessment_score": None,
            "self_assessed_knowledge_level": self_level,
            "assessment_derived_knowledge_level": None,
            "evidence_status": "Insufficient",
            "strong_topics": [],
            "weak_topics": [],
            "topics_requiring_revision": [],
            "unassessed_topics_count": total_active_topics,
            "score_trend": [],
            "subject_performance": [],
            "topic_performance": [],
            "difficulty_performance": [],
        }

    session_ids = [r.session_id for r in results]
    responses = list(
        db.scalars(
            select(AssessmentResponse).where(AssessmentResponse.session_id.in_(session_ids))
        )
    )

    total_questions = sum(r.total_questions for r in results)
    total_correct = sum(r.correct_count for r in results)
    total_answered = sum(r.answered_questions for r in results)
    overall_avg = round(sum(r.percentage for r in results) / len(results), 2)
    latest_score = round(results[-1].percentage, 2)
    correct_pct = round((total_correct / total_questions) * 100, 2) if total_questions else 0.0
    incorrect_pct = round(100.0 - correct_pct, 2)
    derived_level = classify_knowledge_level(overall_avg, cfg)
    evidence_status = assess_evidence_strength(len(results), total_questions, cfg)

    # Subject aggregation using result snapshots + subject map
    subject_buckets: dict[int, dict[str, Any]] = {}
    for res in results:
        b = subject_buckets.setdefault(
            res.subject_id,
            {
                "subject_id": res.subject_id,
                "subject_name": res.subject_name_snapshot,
                "assessments": 0,
                "pct_sum": 0.0,
                "questions": 0,
                "correct": 0,
            },
        )
        b["assessments"] += 1
        b["pct_sum"] += res.percentage
        b["questions"] += res.total_questions
        b["correct"] += res.correct_count

    subject_performance: list[dict[str, Any]] = []
    for b in subject_buckets.values():
        avg_score = round(b["pct_sum"] / b["assessments"], 2)
        acc_pct = round((b["correct"] / b["questions"]) * 100, 2) if b["questions"] else 0.0
        subject_performance.append(
            {
                "subject_id": b["subject_id"],
                "subject_name": b["subject_name"],
                "assessments_completed": b["assessments"],
                "questions_attempted": b["questions"],
                "correct_answers": b["correct"],
                "accuracy_percentage": acc_pct,
                "average_score_percentage": avg_score,
                "derived_knowledge_level": classify_knowledge_level(avg_score, cfg),
            }
        )
    subject_performance.sort(key=lambda x: x["subject_name"])

    # Topic & Difficulty aggregation from immutable response snapshots
    topic_subject_lookup = {
        t.id: (t.subject_id, s_name)
        for t, s_name in db.execute(
            select(Topic, Subject.name).join(Subject, Topic.subject_id == Subject.id)
        ).all()
    }

    topic_buckets: dict[int, dict[str, Any]] = {}
    diff_buckets: dict[str, dict[str, int]] = {}
    for resp in responses:
        subj_id, subj_name = topic_subject_lookup.get(
            resp.topic_id_snapshot,
            (0, resp.subject_name_snapshot),
        )
        tb = topic_buckets.setdefault(
            resp.topic_id_snapshot,
            {
                "topic_id": resp.topic_id_snapshot,
                "topic_name": resp.topic_name_snapshot,
                "subject_id": subj_id,
                "subject_name": subj_name,
                "questions": 0,
                "correct": 0,
            },
        )
        tb["questions"] += 1
        if resp.is_correct:
            tb["correct"] += 1

        dbucket = diff_buckets.setdefault(
            resp.difficulty_snapshot,
            {"questions": 0, "correct": 0},
        )
        dbucket["questions"] += 1
        if resp.is_correct:
            dbucket["correct"] += 1

    topic_performance: list[dict[str, Any]] = []
    strong_topics: list[str] = []
    weak_topics: list[str] = []
    revision_topics: list[str] = []

    for tb in topic_buckets.values():
        acc = round((tb["correct"] / tb["questions"]) * 100, 2) if tb["questions"] else 0.0
        topic_evidence = (
            "Established"
            if tb["questions"] >= cfg.min_questions_for_strong_claim
            else "Provisional"
        )
        if acc >= cfg.strong_topic_threshold:
            t_status = "Strong"
            strong_topics.append(tb["topic_name"])
        elif acc >= cfg.weak_topic_threshold:
            t_status = "Needs Revision"
            revision_topics.append(tb["topic_name"])
        else:
            t_status = "Weak"
            weak_topics.append(tb["topic_name"])

        topic_performance.append(
            {
                "topic_id": tb["topic_id"],
                "topic_name": tb["topic_name"],
                "subject_id": tb["subject_id"],
                "subject_name": tb["subject_name"],
                "questions_attempted": tb["questions"],
                "correct_answers": tb["correct"],
                "accuracy_percentage": acc,
                "status": t_status,
                "evidence_strength": topic_evidence,
            }
        )
    topic_performance.sort(key=lambda x: (x["accuracy_percentage"], x["topic_name"]))

    difficulty_order = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}
    difficulty_performance = [
        {
            "difficulty_level": diff,
            "questions_attempted": counts["questions"],
            "correct_answers": counts["correct"],
            "accuracy_percentage": round((counts["correct"] / counts["questions"]) * 100, 2)
            if counts["questions"]
            else 0.0,
        }
        for diff, counts in sorted(
            diff_buckets.items(),
            key=lambda item: difficulty_order.get(item[0], 99),
        )
    ]

    score_trend = [
        {
            "assessment_id": res.session_id,
            "submitted_at": res.created_at,
            "subject_name": res.subject_name_snapshot,
            "topic_name": res.topic_name_snapshot,
            "percentage": round(res.percentage, 2),
            "derived_knowledge_level": res.derived_knowledge_level,
        }
        for res in results
    ]

    assessed_topic_ids = set(topic_buckets.keys())
    unassessed_count = max(0, total_active_topics - len(assessed_topic_ids))

    return {
        "has_assessments": True,
        "total_assessments_completed": len(results),
        "total_questions_answered": total_answered,
        "correct_answer_percentage": correct_pct,
        "incorrect_answer_percentage": incorrect_pct,
        "overall_average_score": overall_avg,
        "latest_assessment_score": latest_score,
        "self_assessed_knowledge_level": self_level,
        "assessment_derived_knowledge_level": derived_level,
        "evidence_status": evidence_status,
        "strong_topics": sorted(strong_topics),
        "weak_topics": sorted(weak_topics),
        "topics_requiring_revision": sorted(revision_topics),
        "unassessed_topics_count": unassessed_count,
        "score_trend": score_trend,
        "subject_performance": subject_performance,
        "topic_performance": topic_performance,
        "difficulty_performance": difficulty_performance,
    }
