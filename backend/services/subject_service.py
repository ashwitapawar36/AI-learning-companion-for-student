"""Subject, topic, and demonstration question-bank seeding & query services."""

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.question import Question
from backend.models.subject import Subject, Topic
from backend.services.demo_question_bank import (
    DEMO_SUBJECTS_DATA,
    MARKS_BY_DIFFICULTY,
    compute_question_hash,
    validate_demo_question_bank,
)


def seed_demonstration_data(db: Session) -> dict[str, int]:
    """Idempotently seed demonstration subjects, topics, prerequisites, and questions."""
    validate_demo_question_bank(DEMO_SUBJECTS_DATA)

    subjects_created = 0
    topics_created = 0
    questions_created = 0

    for subject_data in DEMO_SUBJECTS_DATA:
        subject = db.scalar(select(Subject).where(Subject.name == subject_data["name"]))
        if subject is None:
            subject = Subject(
                name=subject_data["name"],
                description=subject_data["description"],
                academic_level=subject_data["academic_level"],
                is_demo=subject_data["is_demo"],
                is_active=True,
            )
            db.add(subject)
            db.flush()
            subjects_created += 1

        topic_by_name: dict[str, Topic] = {}
        for topic_data in subject_data["topics"]:
            topic = db.scalar(
                select(Topic).where(
                    Topic.subject_id == subject.id,
                    Topic.name == topic_data["name"],
                )
            )
            if topic is None:
                topic = Topic(
                    subject_id=subject.id,
                    name=topic_data["name"],
                    description=topic_data["description"],
                    difficulty_level=topic_data["difficulty_level"],
                    prerequisite_topic_ids=[],
                    sequence_order=topic_data["sequence_order"],
                    is_active=True,
                )
                db.add(topic)
                db.flush()
                topics_created += 1
            topic_by_name[topic.name] = topic

        # Resolve prerequisite topic IDs after all topics for the subject exist
        for topic_data in subject_data["topics"]:
            topic = topic_by_name[topic_data["name"]]
            prereq_ids = [
                topic_by_name[pname].id
                for pname in topic_data.get("prerequisites", [])
                if pname in topic_by_name
            ]
            if topic.prerequisite_topic_ids != prereq_ids:
                topic.prerequisite_topic_ids = prereq_ids
                db.add(topic)

            for q_tuple in topic_data["questions"]:
                difficulty, text, opt_a, opt_b, opt_c, opt_d, correct, explanation = q_tuple
                q_hash = compute_question_hash(subject.name, topic.name, text)
                existing_q = db.scalar(
                    select(Question.id).where(Question.question_hash == q_hash)
                )
                if existing_q is None:
                    db.add(
                        Question(
                            subject_id=subject.id,
                            topic_id=topic.id,
                            question_hash=q_hash,
                            question_text=text.strip(),
                            option_a=opt_a.strip(),
                            option_b=opt_b.strip(),
                            option_c=opt_c.strip(),
                            option_d=opt_d.strip(),
                            correct_option=correct,
                            explanation=explanation.strip(),
                            difficulty_level=difficulty,
                            marks=MARKS_BY_DIFFICULTY[difficulty],
                            source_type="seeded",
                            is_active=True,
                        )
                    )
                    questions_created += 1

    db.commit()

    return {
        "subjects_created": subjects_created,
        "topics_created": topics_created,
        "questions_created": questions_created,
        "total_subjects": db.scalar(select(func.count(Subject.id))) or 0,
        "total_topics": db.scalar(select(func.count(Topic.id))) or 0,
        "total_questions": db.scalar(select(func.count(Question.id))) or 0,
    }


def list_active_subjects(db: Session) -> list[dict[str, Any]]:
    """Return all active subjects with topic and active question counts."""
    subjects = list(
        db.scalars(
            select(Subject)
            .where(Subject.is_active.is_(True))
            .order_by(Subject.id)
        )
    )
    topic_counts = dict(
        db.execute(
            select(Topic.subject_id, func.count(Topic.id))
            .where(Topic.is_active.is_(True))
            .group_by(Topic.subject_id)
        ).all()
    )
    question_counts = dict(
        db.execute(
            select(Question.subject_id, func.count(Question.id))
            .where(Question.is_active.is_(True))
            .group_by(Question.subject_id)
        ).all()
    )

    return [
        {
            "id": subject.id,
            "name": subject.name,
            "description": subject.description,
            "academic_level": subject.academic_level,
            "is_demo": subject.is_demo,
            "is_active": subject.is_active,
            "topic_count": topic_counts.get(subject.id, 0),
            "question_count": question_counts.get(subject.id, 0),
        }
        for subject in subjects
    ]


def list_subject_topics(db: Session, subject_id: int) -> tuple[Subject, list[dict[str, Any]]]:
    """Return active topics for a subject along with prerequisite names and question availability."""
    subject = db.scalar(
        select(Subject).where(Subject.id == subject_id, Subject.is_active.is_(True))
    )
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found.",
        )

    topics = list(
        db.scalars(
            select(Topic)
            .where(Topic.subject_id == subject_id, Topic.is_active.is_(True))
            .order_by(Topic.sequence_order, Topic.id)
        )
    )
    name_map = {t.id: t.name for t in topics}

    diff_rows = db.execute(
        select(Question.topic_id, Question.difficulty_level, func.count(Question.id))
        .where(Question.subject_id == subject_id, Question.is_active.is_(True))
        .group_by(Question.topic_id, Question.difficulty_level)
    ).all()

    counts_by_topic: dict[int, dict[str, int]] = {}
    for topic_id, diff, cnt in diff_rows:
        bucket = counts_by_topic.setdefault(
            topic_id,
            {"Beginner": 0, "Intermediate": 0, "Advanced": 0},
        )
        bucket[diff] = cnt

    result_topics: list[dict[str, Any]] = []
    for topic in topics:
        diff_counts = counts_by_topic.get(
            topic.id,
            {"Beginner": 0, "Intermediate": 0, "Advanced": 0},
        )
        prereq_names = [
            name_map[pid] for pid in (topic.prerequisite_topic_ids or []) if pid in name_map
        ]
        result_topics.append(
            {
                "id": topic.id,
                "subject_id": topic.subject_id,
                "name": topic.name,
                "description": topic.description,
                "difficulty_level": topic.difficulty_level,
                "sequence_order": topic.sequence_order,
                "prerequisite_topic_ids": topic.prerequisite_topic_ids or [],
                "prerequisite_topic_names": prereq_names,
                "is_active": topic.is_active,
                "question_counts": {
                    **diff_counts,
                    "total": sum(diff_counts.values()),
                },
            }
        )

    return subject, result_topics
