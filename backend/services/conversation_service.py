"""Persistent AI Tutor conversation and message management strictly scoped per student."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from backend.models.conversation import ChatConversation, ChatMessage, MessageCitation
from backend.models.document import Document
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.schemas.conversation import (
    ChatMessageResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummaryResponse,
    ConversationUpdateRequest,
    MessageCitationResponse,
)


def _derive_conversation_title(question_or_title: str | None) -> str:
    if not question_or_title or not question_or_title.strip():
        return "New Study Session"
    cleaned = " ".join(question_or_title.strip().split())
    return cleaned[:90] + ("..." if len(cleaned) > 90 else "")


def _validate_scope_refs(
    db: Session,
    student: Student,
    subject_id: int | None,
    topic_id: int | None,
    document_id: int | None,
) -> None:
    if subject_id is not None:
        if db.query(Subject.id).filter(Subject.id == subject_id).first() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Subject {subject_id} not found.",
            )
    if topic_id is not None:
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if topic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Topic {topic_id} not found.",
            )
        if subject_id is not None and topic.subject_id != subject_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to the selected subject.",
            )
    if document_id is not None:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document {document_id} not found.",
            )
        if doc.student_id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to attach this document.",
            )


def get_owned_conversation(
    db: Session,
    student: Student,
    conversation_id: int,
    with_messages: bool = False,
) -> ChatConversation:
    """Load a conversation verified to belong to the authenticated student."""
    query = db.query(ChatConversation)
    if with_messages:
        query = query.options(
            selectinload(ChatConversation.messages).selectinload(ChatMessage.citations)
        )
    conv = query.filter(ChatConversation.id == conversation_id).first()
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    if conv.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this conversation.",
        )
    return conv


def to_message_response(msg: ChatMessage) -> ChatMessageResponse:
    """Serialize a ChatMessage and its validated citations."""
    return ChatMessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        answer_mode=msg.answer_mode,
        response_mode=msg.response_mode,
        difficulty_level=msg.difficulty_level,
        generation_status=msg.generation_status,
        model_name=msg.model_name,
        latency_ms=msg.latency_ms,
        citations=[MessageCitationResponse.model_validate(c) for c in (msg.citations or [])],
        created_at=msg.created_at,
    )


def _to_summary_response(
    conv: ChatConversation,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
    messages: list[ChatMessage] | None = None,
) -> ConversationSummaryResponse:
    msgs = messages if messages is not None else (conv.messages or [])
    last_preview = None
    if msgs:
        last_txt = " ".join((msgs[-1].content or "").split())
        last_preview = last_txt[:120] + ("..." if len(last_txt) > 120 else "")
    return ConversationSummaryResponse(
        id=conv.id,
        student_id=conv.student_id,
        subject_id=conv.subject_id,
        subject_name=subject_map.get(conv.subject_id) if conv.subject_id else None,
        topic_id=conv.topic_id,
        topic_name=topic_map.get(conv.topic_id) if conv.topic_id else None,
        document_id=conv.document_id,
        title=conv.title,
        default_answer_mode=conv.default_answer_mode,
        default_response_mode=conv.default_response_mode,
        default_difficulty=conv.default_difficulty,
        message_count=len(msgs),
        last_message_preview=last_preview,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def create_conversation(
    db: Session,
    student: Student,
    payload: ConversationCreateRequest,
) -> ConversationDetailResponse:
    """Create a new persistent conversation owned by the student."""
    _validate_scope_refs(db, student, payload.subject_id, payload.topic_id, payload.document_id)
    conv = ChatConversation(
        student_id=student.id,
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        document_id=payload.document_id,
        title=_derive_conversation_title(payload.title),
        default_answer_mode=payload.default_answer_mode,
        default_response_mode=payload.default_response_mode,
        default_difficulty=payload.default_difficulty,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    summary = _to_summary_response(conv, subject_map, topic_map, messages=[])
    return ConversationDetailResponse(**summary.model_dump(), messages=[])


def list_student_conversations(
    db: Session,
    student: Student,
) -> ConversationListResponse:
    """List conversations belonging strictly to the authenticated student."""
    convs = (
        db.query(ChatConversation)
        .options(selectinload(ChatConversation.messages))
        .filter(ChatConversation.student_id == student.id)
        .order_by(ChatConversation.updated_at.desc(), ChatConversation.id.desc())
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    summaries = [_to_summary_response(c, subject_map, topic_map) for c in convs]
    return ConversationListResponse(conversations=summaries, total_count=len(summaries))


def get_conversation_detail(
    db: Session,
    student: Student,
    conversation_id: int,
) -> ConversationDetailResponse:
    """Return a conversation with ordered messages and validated citations."""
    conv = get_owned_conversation(db, student, conversation_id, with_messages=True)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    summary = _to_summary_response(conv, subject_map, topic_map)
    return ConversationDetailResponse(
        **summary.model_dump(),
        messages=[to_message_response(m) for m in conv.messages],
    )


def update_conversation(
    db: Session,
    student: Student,
    conversation_id: int,
    payload: ConversationUpdateRequest,
) -> ConversationSummaryResponse:
    """Rename or update defaults on a student's conversation."""
    conv = get_owned_conversation(db, student, conversation_id, with_messages=True)
    new_subj = payload.subject_id if "subject_id" in payload.model_fields_set else conv.subject_id
    new_topic = payload.topic_id if "topic_id" in payload.model_fields_set else conv.topic_id
    new_doc = payload.document_id if "document_id" in payload.model_fields_set else conv.document_id
    _validate_scope_refs(db, student, new_subj, new_topic, new_doc)

    if payload.title is not None:
        conv.title = payload.title
    conv.subject_id = new_subj
    conv.topic_id = new_topic
    conv.document_id = new_doc
    if payload.default_answer_mode is not None:
        conv.default_answer_mode = payload.default_answer_mode
    if payload.default_response_mode is not None:
        conv.default_response_mode = payload.default_response_mode
    if payload.default_difficulty is not None:
        conv.default_difficulty = payload.default_difficulty

    db.commit()
    db.refresh(conv)
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    return _to_summary_response(conv, subject_map, topic_map)


def delete_conversation(
    db: Session,
    student: Student,
    conversation_id: int,
) -> dict[str, str | int]:
    """Delete an owned conversation and cascade messages/citations/feedback."""
    conv = get_owned_conversation(db, student, conversation_id)
    title = conv.title
    from backend.services.resource_service import scrub_deleted_conversation_from_phase4

    scrub_deleted_conversation_from_phase4(db, student.id, conv.id)
    db.delete(conv)
    db.commit()
    return {"message": f"Deleted conversation '{title}'.", "conversation_id": conversation_id}


def list_conversation_messages(
    db: Session,
    student: Student,
    conversation_id: int,
) -> list[ChatMessageResponse]:
    """Return ordered messages and citations for a student-owned conversation."""
    conv = get_owned_conversation(db, student, conversation_id, with_messages=True)
    return [to_message_response(m) for m in conv.messages]
