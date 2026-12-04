"""Personalized Resource Recommendation Engine extending Phase 2 logic and Phase 3 RAG."""

from sqlalchemy.orm import Session

from backend.models.academic_goal import AcademicGoal
from backend.models.document import Document
from backend.models.learning_resource import (
    LearningResource,
    ResourceRecommendation,
    SavedResource,
)
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.schemas.resource import (
    ResourceRecommendationResponse,
    ResourceRecommendationsListResponse,
)
from backend.services.recommendation_service import refresh_student_recommendations
from backend.services.resource_service import sync_student_documents_as_resources
from backend.services.retrieval_service import retrieve_relevant_chunks
from backend.services.topic_priority_service import compute_topic_priorities


def get_personalized_resource_recommendations(
    db: Session,
    student: Student,
    refresh: bool = True,
) -> ResourceRecommendationsListResponse:
    """Compute/refresh deduplicated resource recommendations backed by priorities and student RAG docs."""
    sync_student_documents_as_resources(db, student)

    if not refresh:
        existing = (
            db.query(ResourceRecommendation)
            .filter(
                ResourceRecommendation.student_id == student.id,
                ResourceRecommendation.is_active.is_(True),
            )
            .order_by(ResourceRecommendation.priority_score.desc(), ResourceRecommendation.id.asc())
            .all()
        )
        if existing:
            return _serialize_recommendations(db, existing)

    # Keep Phase 2 base recommendations synchronized as well
    refresh_student_recommendations(db, student)

    # Deactivate old active resource recommendations cleanly
    db.query(ResourceRecommendation).filter(
        ResourceRecommendation.student_id == student.id,
        ResourceRecommendation.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    completed_ids = {
        s.resource_id
        for s in db.query(SavedResource)
        .filter(SavedResource.student_id == student.id, SavedResource.is_completed.is_(True))
        .all()
    }
    priorities = compute_topic_priorities(db, student)
    available_resources = (
        db.query(LearningResource)
        .filter(
            LearningResource.is_active.is_(True),
            (LearningResource.created_by_student_id.is_(None))
            | (LearningResource.created_by_student_id == student.id),
        )
        .all()
    )
    indexed_docs = (
        db.query(Document)
        .filter(Document.student_id == student.id, Document.status == "Indexed")
        .all()
    )
    indexed_doc_ids = {d.id for d in indexed_docs}

    seen_titles: set[str] = set()
    created_rows: list[ResourceRecommendation] = []

    for prio in priorities[:6]:
        # 1. Semantic retrieval over student-owned study materials for top priority topics
        matching_docs = [
            d for d in indexed_docs if d.topic_id == prio.topic_id or d.subject_id == prio.subject_id
        ]
        if matching_docs:
            ret = retrieve_relevant_chunks(
                db=db,
                student=student,
                question=f"Key explanations and core concepts for {prio.topic_name} in {prio.subject_name}",
                subject_id=prio.subject_id,
                top_k=2,
            )
            for chunk in ret.chunks:
                if chunk["document_id"] not in indexed_doc_ids:
                    continue
                loc = (
                    f"Page {chunk['page_range'] or chunk['page_number']}"
                    if (chunk.get("page_range") or chunk.get("page_number"))
                    else "Study Notes"
                )
                rec_title = f"{chunk['document_title']} ({loc}) — {prio.topic_name}"[:220]
                if rec_title.lower() in seen_titles:
                    continue
                seen_titles.add(rec_title.lower())
                linked_res = next(
                    (r for r in available_resources if r.document_id == chunk["document_id"]),
                    None,
                )
                row = ResourceRecommendation(
                    student_id=student.id,
                    resource_id=linked_res.id if linked_res else None,
                    subject_id=prio.subject_id,
                    topic_id=prio.topic_id,
                    document_id=chunk["document_id"],
                    title=rec_title,
                    reason=(
                        f"Retrieved passage from your study material for high-priority topic "
                        f"'{prio.topic_name}': {prio.reason}."
                    ),
                    difficulty_level=prio.recommended_difficulty,
                    estimated_minutes=20,
                    priority_score=round(min(1.0, prio.priority_score + 0.08), 4),
                    priority_label=prio.priority_label,
                    excerpt_preview=chunk["excerpt"][:350],
                    is_active=True,
                )
                db.add(row)
                created_rows.append(row)
                break

        # 2. Curated/library resources matching topic & adapted difficulty (skipping completed)
        candidates = [
            r
            for r in available_resources
            if r.id not in completed_ids
            and (r.topic_id == prio.topic_id or r.subject_id == prio.subject_id)
            and r.title.lower() not in seen_titles
        ]
        candidates.sort(
            key=lambda r: (
                0 if r.topic_id == prio.topic_id else 1,
                0 if r.difficulty_level == prio.recommended_difficulty else 1,
                0 if r.verification_status == "verified" else 1,
                r.id,
            )
        )
        for cand in candidates[:2]:
            seen_titles.add(cand.title.lower())
            row = ResourceRecommendation(
                student_id=student.id,
                resource_id=cand.id,
                subject_id=cand.subject_id,
                topic_id=cand.topic_id or prio.topic_id,
                document_id=cand.document_id,
                title=cand.title[:220],
                reason=f"Recommended ({cand.difficulty_level}) for {prio.topic_name}: {prio.reason}.",
                difficulty_level=cand.difficulty_level,
                estimated_minutes=cand.estimated_minutes,
                priority_score=prio.priority_score,
                priority_label=prio.priority_label,
                excerpt_preview=cand.description[:300],
                is_active=True,
            )
            db.add(row)
            created_rows.append(row)
            if len(created_rows) >= 10:
                break
        if len(created_rows) >= 10:
            break

    db.commit()
    for row in created_rows:
        db.refresh(row)
    return _serialize_recommendations(db, created_rows)


def _serialize_recommendations(
    db: Session,
    rows: list[ResourceRecommendation],
) -> ResourceRecommendationsListResponse:
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    res_ids = [r.resource_id for r in rows if r.resource_id is not None]
    res_map = (
        {
            lr.id: lr
            for lr in db.query(LearningResource).filter(LearningResource.id.in_(res_ids)).all()
        }
        if res_ids
        else {}
    )
    items: list[ResourceRecommendationResponse] = []
    for rec in rows:
        lr = res_map.get(rec.resource_id) if rec.resource_id else None
        items.append(
            ResourceRecommendationResponse(
                id=rec.id,
                resource_id=rec.resource_id,
                subject_id=rec.subject_id,
                subject_name=subject_map.get(rec.subject_id) if rec.subject_id else None,
                topic_id=rec.topic_id,
                topic_name=topic_map.get(rec.topic_id) if rec.topic_id else None,
                document_id=rec.document_id,
                title=rec.title,
                reason=rec.reason,
                difficulty_level=rec.difficulty_level,
                estimated_minutes=rec.estimated_minutes,
                priority_score=rec.priority_score,
                priority_label=rec.priority_label,
                source_type=lr.source_type if lr else ("student_document" if rec.document_id else "curated_verified"),
                verification_status=lr.verification_status if lr else "verified",
                source_url=lr.source_url if lr else None,
                excerpt_preview=rec.excerpt_preview,
            )
        )
    return ResourceRecommendationsListResponse(recommendations=items, total_count=len(items))
