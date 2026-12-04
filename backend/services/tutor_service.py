"""High-level AI Tutor service handling status, modes, ask orchestration, and persistence."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.conversation import ChatConversation, ChatMessage, MessageCitation
from backend.models.document import Document
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.models.vector_index import VectorIndexMetadata
from backend.schemas.conversation import (
    ALLOWED_TUTOR_DIFFICULTIES,
    ConversationCreateRequest,
    MessageCitationResponse,
)
from backend.schemas.tutor import (
    TutorAskRequest,
    TutorAskResponse,
    TutorModeOption,
    TutorModesResponse,
    TutorStatusResponse,
)
from backend.services.conversation_service import (
    create_conversation,
    get_owned_conversation,
    to_message_response,
)
from backend.services.embedding_service import EmbeddingService, get_embedding_service
from backend.services.ollama_service import check_ollama_health
from backend.services.rag_service import RagExecutionOutcome, execute_rag_pipeline
from backend.services.tutor_feedback_service import record_learning_interaction
from backend.services.vector_store_service import StudentVectorStore, get_vector_store
from backend.utils.prompt_templates import ANSWER_MODE_CATALOG, RESPONSE_MODE_CATALOG


def get_tutor_modes() -> TutorModesResponse:
    """Return available answer modes, 8 response modes, and supported difficulty levels."""
    return TutorModesResponse(
        answer_modes=[TutorModeOption(**m) for m in ANSWER_MODE_CATALOG],
        response_modes=[TutorModeOption(**m) for m in RESPONSE_MODE_CATALOG],
        difficulties=list(ALLOWED_TUTOR_DIFFICULTIES),
    )


def get_tutor_status(
    db: Session,
    student: Student,
    embedding_service: EmbeddingService | None = None,
) -> TutorStatusResponse:
    """Return real-time Ollama availability, embedding info, and student index counts."""
    settings = get_settings()
    embedder = embedding_service or get_embedding_service()
    ollama_ok, model_ok, status_msg = check_ollama_health()
    indexed_docs = (
        db.query(Document)
        .filter(Document.student_id == student.id, Document.status == "Indexed")
        .all()
    )
    chunks_count = sum(d.chunk_count for d in indexed_docs)
    meta = (
        db.query(VectorIndexMetadata)
        .filter(VectorIndexMetadata.student_id == student.id)
        .first()
    )
    sync_status = meta.sync_status if meta else "ready"
    return TutorStatusResponse(
        ollama_available=ollama_ok,
        model_configured=settings.ollama_model,
        model_available=model_ok,
        embedding_model=embedder.model_name,
        embedding_dimension=embedder.dimension,
        indexed_documents_count=len(indexed_docs),
        indexed_chunks_count=chunks_count,
        vector_index_sync_status=sync_status,
        status_message=status_msg,
    )


def _resolve_scope_labels(
    db: Session,
    subject_id: int | None,
    topic_id: int | None,
    document_ids: list[int] | None,
) -> str | None:
    if topic_id is not None:
        row = db.query(Topic.name).filter(Topic.id == topic_id).first()
        if row:
            return row[0]
    if subject_id is not None:
        row = db.query(Subject.name).filter(Subject.id == subject_id).first()
        if row:
            return row[0]
    if document_ids:
        row = db.query(Document.title).filter(Document.id == document_ids[0]).first()
        if row:
            return row[0]
    return None


def ask_tutor(
    db: Session,
    student: Student,
    payload: TutorAskRequest,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
    llm_generator=None,
) -> TutorAskResponse:
    """Process a student's tutor query, execute RAG + Ollama, and persist turn & citations."""
    # Validate requested subject/topic if provided before creating/opening conversation
    if payload.subject_id is not None:
        if db.query(Subject.id).filter(Subject.id == payload.subject_id).first() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Subject {payload.subject_id} not found.",
            )
    if payload.topic_id is not None:
        topic = db.query(Topic).filter(Topic.id == payload.topic_id).first()
        if topic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Topic {payload.topic_id} not found.",
            )
        if payload.subject_id is not None and topic.subject_id != payload.subject_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to the selected subject.",
            )

    if payload.conversation_id is not None:
        conv = get_owned_conversation(db, student, payload.conversation_id, with_messages=True)
    else:
        raw_pref_diff = (
            student.profile.preferred_explanation_difficulty
            if student.profile and student.profile.preferred_explanation_difficulty
            else "intermediate"
        ).strip().title()
        default_diff = raw_pref_diff if raw_pref_diff in ALLOWED_TUTOR_DIFFICULTIES else "Intermediate"
        created = create_conversation(
            db=db,
            student=student,
            payload=ConversationCreateRequest(
                title=payload.question,
                subject_id=payload.subject_id,
                topic_id=payload.topic_id,
                document_id=payload.document_ids[0] if payload.document_ids and len(payload.document_ids) == 1 else None,
                default_answer_mode=payload.answer_mode,
                default_response_mode=payload.response_mode,
                default_difficulty=payload.difficulty_override or default_diff,
            ),
        )
        conv = get_owned_conversation(db, student, created.id, with_messages=True)

    prior_messages = list(conv.messages or [])
    effective_subject_id = payload.subject_id if payload.subject_id is not None else conv.subject_id
    effective_topic_id = payload.topic_id if payload.topic_id is not None else conv.topic_id
    effective_doc_ids = payload.document_ids
    if effective_doc_ids is None and conv.document_id is not None:
        effective_doc_ids = [conv.document_id]

    outcome: RagExecutionOutcome = execute_rag_pipeline(
        db=db,
        student=student,
        question=payload.question,
        answer_mode=payload.answer_mode,
        response_mode=payload.response_mode,
        difficulty_override=payload.difficulty_override,
        subject_id=effective_subject_id,
        topic_id=effective_topic_id,
        document_ids=effective_doc_ids,
        top_k=payload.top_k,
        prior_messages=prior_messages,
        embedding_service=embedding_service or get_embedding_service(),
        vector_store=vector_store or get_vector_store(),
        llm_generator=llm_generator,
    )

    user_msg = ChatMessage(
        conversation_id=conv.id,
        student_id=student.id,
        role="user",
        content=payload.question,
        answer_mode=payload.answer_mode,
        response_mode=payload.response_mode,
        difficulty_level=outcome.effective_difficulty,
        generation_status="completed",
        model_name=None,
        latency_ms=0,
    )
    db.add(user_msg)
    db.flush()

    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        student_id=student.id,
        role="assistant",
        content=outcome.answer_text,
        answer_mode=payload.answer_mode,
        response_mode=payload.response_mode,
        difficulty_level=outcome.effective_difficulty,
        generation_status=outcome.generation_status,
        model_name=outcome.model_name,
        latency_ms=outcome.generation_latency_ms,
    )
    db.add(assistant_msg)
    db.flush()

    citation_models: list[MessageCitation] = []
    for item in outcome.citations:
        cit = MessageCitation(
            message_id=assistant_msg.id,
            document_id=item["document_id"],
            chunk_id=item["chunk_id"],
            citation_label=item["citation_label"],
            document_title=item["document_title"],
            page_number=item.get("page_number"),
            page_range=item.get("page_range"),
            section_heading=item.get("section_heading"),
            excerpt=item["excerpt"],
            similarity_score=item["similarity_score"],
            source_deleted=False,
        )
        db.add(cit)
        citation_models.append(cit)

    conv.updated_at = datetime.now(timezone.utc)
    topic_label = _resolve_scope_labels(db, effective_subject_id, effective_topic_id, effective_doc_ids)
    record_learning_interaction(
        db=db,
        student_id=student.id,
        subject_id=effective_subject_id,
        topic_id=effective_topic_id,
        conversation_id=conv.id,
        interaction_type=f"tutor_{payload.answer_mode}",
        answer_mode=payload.answer_mode,
        response_mode=payload.response_mode,
        difficulty_used=outcome.effective_difficulty,
        topic_label=topic_label,
    )

    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)
    for cit in citation_models:
        db.refresh(cit)

    citation_responses = [MessageCitationResponse.model_validate(c) for c in citation_models]
    assistant_resp = to_message_response(assistant_msg)
    assistant_resp.citations = citation_responses

    return TutorAskResponse(
        conversation_id=conv.id,
        conversation_title=conv.title,
        user_message=to_message_response(user_msg),
        assistant_message=assistant_resp,
        citations=citation_responses,
        answer_mode=payload.answer_mode,
        response_mode=payload.response_mode,
        effective_difficulty=outcome.effective_difficulty,
        generation_status=outcome.generation_status,
        insufficient_evidence=outcome.insufficient_evidence,
        general_ai_disclaimer=outcome.general_ai_disclaimer,
        fallback_note=outcome.fallback_note,
        retrieved_excerpts_count=len(outcome.retrieval_result.chunks),
        retrieval_latency_ms=outcome.retrieval_result.retrieval_latency_ms,
        generation_latency_ms=outcome.generation_latency_ms,
    )
