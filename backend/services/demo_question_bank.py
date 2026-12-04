"""Combined validated demonstration question bank (5 subjects, 15 topics, 225 questions)."""

import hashlib
from typing import Any

from backend.services.demo_question_bank_part1 import SUBJECTS_PART_1
from backend.services.demo_question_bank_part2 import SUBJECTS_PART_2

DEMO_SUBJECTS_DATA: list[dict[str, Any]] = SUBJECTS_PART_1 + SUBJECTS_PART_2

MARKS_BY_DIFFICULTY = {
    "Beginner": 1,
    "Intermediate": 2,
    "Advanced": 3,
}


def compute_question_hash(subject_name: str, topic_name: str, question_text: str) -> str:
    """Create a deterministic SHA-256 hash to prevent duplicate seeded questions."""
    normalized = f"{subject_name.strip().lower()}::{topic_name.strip().lower()}::{question_text.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def validate_demo_question_bank(subjects_data: list[dict[str, Any]] = DEMO_SUBJECTS_DATA) -> dict[str, int]:
    """Validate structural integrity, option distinctness, and uniqueness of demo questions."""
    total_subjects = 0
    total_topics = 0
    total_questions = 0
    seen_hashes: set[str] = set()

    for subject in subjects_data:
        total_subjects += 1
        subject_name = subject["name"].strip()
        for topic in subject["topics"]:
            total_topics += 1
            topic_name = topic["name"].strip()
            for q_tuple in topic["questions"]:
                difficulty, text, opt_a, opt_b, opt_c, opt_d, correct, explanation = q_tuple
                if difficulty not in MARKS_BY_DIFFICULTY:
                    raise ValueError(f"Unsupported difficulty '{difficulty}' in {topic_name}")
                if correct not in {"A", "B", "C", "D"}:
                    raise ValueError(f"Invalid correct option '{correct}' in {topic_name}")
                options = [opt_a.strip(), opt_b.strip(), opt_c.strip(), opt_d.strip()]
                if any(not opt for opt in options):
                    raise ValueError(f"Blank option found in question: {text}")
                if len({opt.lower() for opt in options}) != 4:
                    raise ValueError(f"Duplicate options found in question: {text}")
                if not explanation.strip():
                    raise ValueError(f"Missing explanation in question: {text}")

                q_hash = compute_question_hash(subject_name, topic_name, text)
                if q_hash in seen_hashes:
                    raise ValueError(f"Duplicate question detected: {text}")
                seen_hashes.add(q_hash)
                total_questions += 1

    return {
        "subjects": total_subjects,
        "topics": total_topics,
        "questions": total_questions,
    }
