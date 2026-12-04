"""Scope-aware semantic retrieval with PostgreSQL authorization and evidence checks."""

import re
import time
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.embedding_service import EmbeddingService, get_embedding_service
from backend.services.vector_store_service import StudentVectorStore, get_vector_store

_COREFERENCE_RE = re.compile(
    r"\b(it|this|that|they|them|those|these|above|same|previous|again|more|example|simplify|shorter)\b",
    re.IGNORECASE,
)


@dataclass
class RetrievalResult:
    """Retrieved and threshold-filtered study chunks ready for grounded RAG prompting."""

    chunks: list[dict[str, Any]]
    insufficient_evidence: bool
    search_query_used: str
    indexed_docs_in_scope: int
    top_similarity_score: float
    retrieval_latency_ms: int
    scope_message: str | None = None


def _normalize_text_fingerprint(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()[:180]


def contextualize_follow_up_query(
    question: str,
    recent_user_messages: list[str] | None = None,
    subject_name: str | None = None,
    topic_name: str | None = None,
) -> str:
    """Gently enrich ambiguous follow-up questions with recent topic/question context."""
    cleaned = question.strip()
    words = cleaned.split()
    needs_context = len(words) < 7 or bool(_COREFERENCE_RE.search(cleaned))
    if not needs_context:
        return cleaned

    context_parts: list[str] = []
    if subject_name:
        context_parts.append(subject_name)
    if topic_name:
        context_parts.append(topic_name)
    if recent_user_messages:
        last_q = recent_user_messages[-1].strip()
        if last_q and last_q.lower() != cleaned.lower():
            context_parts.append(last_q[:200])

    if not context_parts:
        return cleaned
    return f"{cleaned} (Context: {' | '.join(context_parts)})"


def _resolve_allowed_documents(
    db: Session,
    student: Student,
    subject_id: int | None,
    topic_id: int | None,
    document_ids: list[int] | None,
) -> tuple[dict[int, Document], str | None]:
    """Validate requested scope and return indexed Document map strictly owned by student."""
    if document_ids:
        unique_ids = list(dict.fromkeys(document_ids))
        requested_docs = db.query(Document).filter(Document.id.in_(unique_ids)).all()
        found_by_id = {d.id: d for d in requested_docs}
        missing = [did for did in unique_ids if did not in found_by_id]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Requested study document(s) not found: {missing}.",
            )
        unauthorized = [did for did, doc in found_by_id.items() if doc.student_id != student.id]
        if unauthorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to query one or more selected documents.",
            )
        indexed_docs = {did: doc for did, doc in found_by_id.items() if doc.status == "Indexed"}
        if not indexed_docs:
            return {}, "None of the selected study materials are currently Indexed."
        return indexed_docs, None

    query = db.query(Document).filter(
        Document.student_id == student.id,
        Document.status == "Indexed",
    )
    if subject_id is not None:
        query = query.filter(Document.subject_id == subject_id)
    if topic_id is not None:
        query = query.filter(Document.topic_id == topic_id)

    docs = query.all()
    if not docs:
        return {}, "No indexed study materials match the selected subject/topic scope."
    return {d.id: d for d in docs}, None


def retrieve_relevant_chunks(
    db: Session,
    student: Student,
    question: str,
    subject_id: int | None = None,
    topic_id: int | None = None,
    document_ids: list[int] | None = None,
    recent_user_messages: list[str] | None = None,
    top_k: int | None = None,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
) -> RetrievalResult:
    """Retrieve, authorize, deduplicate, and score-filter chunks for the student's query."""
    start = time.perf_counter()
    settings = get_settings()
    embedder = embedding_service or get_embedding_service()
    store = vector_store or get_vector_store()

    subject_name = None
    topic_name = None
    if subject_id is not None:
        s_row = db.query(Subject.name).filter(Subject.id == subject_id).first()
        subject_name = s_row[0] if s_row else None
    if topic_id is not None:
        t_row = db.query(Topic.name).filter(Topic.id == topic_id).first()
        topic_name = t_row[0] if t_row else None

    search_query = contextualize_follow_up_query(
        question=question,
        recent_user_messages=recent_user_messages,
        subject_name=subject_name,
        topic_name=topic_name,
    )

    allowed_docs, scope_msg = _resolve_allowed_documents(
        db=db,
        student=student,
        subject_id=subject_id,
        topic_id=topic_id,
        document_ids=document_ids,
    )
    if not allowed_docs:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return RetrievalResult(
            chunks=[],
            insufficient_evidence=True,
            search_query_used=search_query,
            indexed_docs_in_scope=0,
            top_similarity_score=0.0,
            retrieval_latency_ms=elapsed_ms,
            scope_message=scope_msg,
        )

    final_k = min(top_k or settings.rag_context_top_k, settings.rag_candidate_top_k)
    candidate_k = max(settings.rag_candidate_top_k, final_k * 2)
    is_scoped = bool(document_ids or subject_id is not None or topic_id is not None)
    allowed_doc_ids = set(allowed_docs.keys()) if is_scoped else None

    query_vec = embedder.embed_query(search_query)
    raw_hits = store.search_student_index(
        db=db,
        student_id=student.id,
        query_vector=query_vec,
        top_k=candidate_k,
        allowed_doc_ids=allowed_doc_ids,
    )

    if not raw_hits:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return RetrievalResult(
            chunks=[],
            insufficient_evidence=True,
            search_query_used=search_query,
            indexed_docs_in_scope=len(allowed_docs),
            top_similarity_score=0.0,
            retrieval_latency_ms=elapsed_ms,
            scope_message="No matching study material excerpts were found in the vector index.",
        )

    hit_ids = [cid for cid, _ in raw_hits]
    chunk_rows = (
        db.query(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(
            DocumentChunk.id.in_(hit_ids),
            Document.student_id == student.id,
            Document.status == "Indexed",
        )
        .all()
    )
    row_by_chunk_id: dict[int, tuple[DocumentChunk, Document]] = {
        chunk.id: (chunk, doc) for chunk, doc in chunk_rows
    }

    threshold = settings.rag_min_similarity_threshold
    selected: list[dict[str, Any]] = []
    seen_fingerprints: set[str] = set()
    doc_counts: dict[int, int] = {}
    top_score = 0.0
    max_per_doc = 3 if len(allowed_docs) > 1 else final_k

    for cid, score in raw_hits:
        top_score = max(top_score, score)
        if score < threshold:
            continue
        pair = row_by_chunk_id.get(cid)
        if pair is None:
            continue
        chunk, doc = pair
        if doc.id not in allowed_docs:
            continue

        fp = _normalize_text_fingerprint(chunk.chunk_text)
        if fp in seen_fingerprints:
            continue
        if doc_counts.get(doc.id, 0) >= max_per_doc:
            continue

        seen_fingerprints.add(fp)
        doc_counts[doc.id] = doc_counts.get(doc.id, 0) + 1
        label = f"S{len(selected) + 1}"
        selected.append(
            {
                "citation_label": label,
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "subject_id": doc.subject_id,
                "topic_id": doc.topic_id,
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "page_range": chunk.page_range,
                "section_heading": chunk.section_heading,
                "chunk_text": chunk.chunk_text,
                "excerpt": chunk.chunk_text[:450],
                "token_count": chunk.token_count,
                "similarity_score": round(float(score), 4),
            }
        )
        if len(selected) >= final_k:
            break

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return RetrievalResult(
        chunks=selected,
        insufficient_evidence=len(selected) == 0,
        search_query_used=search_query,
        indexed_docs_in_scope=len(allowed_docs),
        top_similarity_score=round(float(top_score), 4),
        retrieval_latency_ms=elapsed_ms,
        scope_message=(
            None
            if selected
            else "Retrieved excerpts did not meet the minimum semantic relevance threshold."
        ),
    )
