"""Configurable knowledge-level classification, adaptive rules, and optional Ollama phrasing."""

import logging
from typing import Any

import requests

from backend.config import Settings, get_settings

logger = logging.getLogger(__name__)


def classify_knowledge_level(
    percentage: float,
    settings: Settings | None = None,
) -> str:
    """Classify numeric assessment percentage into a knowledge level using config thresholds."""
    cfg = settings or get_settings()
    if percentage <= cfg.knowledge_beginner_max:
        return "Beginner"
    if percentage <= cfg.knowledge_intermediate_max:
        return "Intermediate"
    if percentage <= cfg.knowledge_proficient_max:
        return "Proficient"
    return "Advanced"


def assess_evidence_strength(
    assessments_completed: int,
    questions_answered: int,
    settings: Settings | None = None,
) -> str:
    """Distinguish insufficient, provisional, and established assessment evidence."""
    cfg = settings or get_settings()
    if assessments_completed <= 0 or questions_answered <= 0:
        return "Insufficient"
    if (
        assessments_completed < cfg.min_assessments_for_strong_claim
        or questions_answered < cfg.min_questions_for_strong_claim
    ):
        return "Provisional"
    return "Established"


def recommend_difficulty_for_performance(
    average_percentage: float | None,
    self_assessed_level: str,
    preferred_pace: str,
    settings: Settings | None = None,
) -> str:
    """Determine recommended next question difficulty from evidence and profile."""
    cfg = settings or get_settings()
    if average_percentage is None:
        if self_assessed_level in {"Proficient", "Advanced"} and preferred_pace == "fast":
            return "Intermediate"
        return "Beginner"

    if average_percentage <= cfg.knowledge_beginner_max:
        return "Beginner"
    if average_percentage <= cfg.knowledge_intermediate_max:
        return "Intermediate"
    if average_percentage <= cfg.knowledge_proficient_max:
        return "Intermediate" if preferred_pace == "slow" else "Advanced"
    return "Advanced"


def build_deterministic_assessment_feedback(
    subject_name: str,
    topic_name: str | None,
    percentage: float,
    knowledge_level: str,
    evidence_strength: str,
    correct_count: int,
    total_questions: int,
    unanswered_count: int,
) -> str:
    """Generate clear, factual, deterministic feedback for a completed assessment."""
    scope = f"{subject_name} ({topic_name})" if topic_name else subject_name
    base = (
        f"You scored {percentage:.1f}% ({correct_count}/{total_questions} correct) in {scope}. "
        f"Estimated assessment level: {knowledge_level} ({evidence_strength} evidence)."
    )
    if unanswered_count > 0:
        base += f" Note: {unanswered_count} question(s) were left unanswered."

    if percentage < 40.0:
        guidance = (
            " Focus next on foundational definitions and beginner-level practice before advancing."
        )
    elif percentage < 70.0:
        guidance = (
            " You have a developing grasp; revise missed explanations and practice intermediate problems."
        )
    elif percentage < 90.0:
        guidance = (
            " Strong performance! Consolidate remaining edge cases and try advanced questions."
        )
    else:
        guidance = (
            " Excellent mastery demonstrated; you are ready to progress to advanced or subsequent topics."
        )

    if evidence_strength == "Provisional":
        guidance += " Complete one or more additional assessments to confirm long-term mastery."
    return base + guidance


def polish_feedback_with_ollama(
    deterministic_feedback: str,
    student_style: str,
    learning_pace: str,
    settings: Settings | None = None,
) -> tuple[str, str]:
    """Optionally polish deterministic feedback using local Ollama with strict fallback.

    Returns (feedback_text, source) where source is 'ollama+deterministic' or 'deterministic'.
    """
    cfg = settings or get_settings()
    if not cfg.enable_ollama_feedback:
        return deterministic_feedback, "deterministic"

    prompt = (
        "Rewrite the following factual student assessment feedback into 2 encouraging, clear sentences "
        f"tailored for a {student_style} learner at a {learning_pace} pace. "
        "Preserve every number, percentage, and knowledge level exactly without inventing facts:\n\n"
        f"{deterministic_feedback}"
    )

    try:
        response = requests.post(
            f"{cfg.ollama_base_url.rstrip('/')}/api/generate",
            json={
                "model": cfg.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": 110, "temperature": 0.2},
            },
            timeout=cfg.ollama_feedback_timeout_seconds,
        )
        response.raise_for_status()
        text = str(response.json().get("response", "")).strip()
        if text:
            return text, "ollama+deterministic"
    except Exception as exc:
        logger.info("Ollama optional feedback skipped (%s); using deterministic feedback.", type(exc).__name__)

    return deterministic_feedback, "deterministic"


def compute_adaptive_summary(
    *,
    daily_study_goal: int,
    preferred_pace: str,
    preferred_style: str,
    self_assessed_level: str,
    total_assessments: int,
    overall_average: float | None,
    weak_topics: list[str],
    revision_topics: list[str],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Produce structured adaptive learning decisions respecting student profile and evidence."""
    cfg = settings or get_settings()
    recommended_diff = recommend_difficulty_for_performance(
        overall_average,
        self_assessed_level,
        preferred_pace,
        cfg,
    )

    # Respect student's daily study goal while adapting session block suggestion
    pace_factor = {"slow": 1.1, "moderate": 1.0, "fast": 0.9}.get(preferred_pace, 1.0)
    recommended_minutes = max(15, min(720, round((daily_study_goal * pace_factor) / 5) * 5))

    if total_assessments == 0 or overall_average is None:
        summary = (
            f"No diagnostic assessments completed yet (self-assessed level: {self_assessed_level}). "
            f"Start with a short {recommended_diff} assessment to establish baseline knowledge."
        )
        next_activity = f"Take a 5-question {recommended_diff} diagnostic assessment in one of your subjects."
    elif weak_topics:
        summary = (
            f"Average score is {overall_average:.1f}%. Priority revision is recommended for weak topic(s): "
            f"{', '.join(weak_topics[:3])}, using {preferred_style} explanations."
        )
        next_activity = f"Revise '{weak_topics[0]}' and practice {recommended_diff} questions."
    elif revision_topics:
        summary = (
            f"Average score is {overall_average:.1f}%. Consolidate topics needing revision: "
            f"{', '.join(revision_topics[:3])} before moving to harder material."
        )
        next_activity = f"Take an Intermediate/mixed practice set on '{revision_topics[0]}'."
    else:
        summary = (
            f"Consistent performance ({overall_average:.1f}% average). "
            f"Ready for {recommended_diff} challenges at a {preferred_pace} pace."
        )
        next_activity = f"Attempt an {recommended_diff} assessment or advance to the next topic in sequence."

    return {
        "recommended_difficulty": recommended_diff,
        "recommended_daily_study_minutes": recommended_minutes,
        "adaptive_summary": summary,
        "next_suggested_activity": next_activity,
    }
