"""RAG orchestration combining retrieval, Phase 2 adaptation, token budgets, and Ollama."""

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.conversation import ChatMessage
from backend.models.student import Student
from backend.services.embedding_service import EmbeddingService, get_embedding_service
from backend.services.ollama_service import OllamaGenerationResult, generate_chat_completion
from backend.services.performance_service import compute_student_performance
from backend.services.retrieval_service import RetrievalResult, retrieve_relevant_chunks
from backend.services.vector_store_service import StudentVectorStore, get_vector_store
from backend.utils.citation_validation import CitationValidationResult, validate_and_extract_citations
from backend.utils.prompt_templates import (
    build_tutor_system_prompt,
    build_tutor_user_message,
)

GENERAL_AI_DISCLAIMER = (
    "General AI Tutor Mode: May include broader academic knowledge beyond your uploaded study materials."
)


@dataclass
class RagExecutionOutcome:
    """Complete outcome of the RAG and LLM pipeline ready for persistence and response."""

    answer_text: str
    generation_status: str  # completed | insufficient_evidence | ollama_unavailable | timeout | error
    model_name: str | None
    citations: list[dict[str, Any]]
    insufficient_evidence: bool
    retrieval_result: RetrievalResult
    effective_difficulty: str
    general_ai_disclaimer: str | None
    fallback_note: str | None
    generation_latency_ms: int


def resolve_student_academic_context(
    db: Session,
    student: Student,
    subject_id: int | None = None,
    topic_id: int | None = None,
    difficulty_override: str | None = None,
) -> dict[str, Any]:
    """Assemble strictly non-PII learning preferences and relevant assessment context."""
    profile = student.profile
    raw_diff = (profile.preferred_explanation_difficulty if profile else "intermediate") or "intermediate"
    preferred_difficulty = raw_diff.strip().title()
    if preferred_difficulty not in ("Beginner", "Intermediate", "Advanced"):
        preferred_difficulty = "Intermediate"
    learning_style = (profile.preferred_learning_style if profile else "Step-by-Step") or "Step-by-Step"
    raw_pace = (profile.preferred_learning_pace if profile else "moderate") or "moderate"
    learning_pace = raw_pace.strip().title()
    academic_level = student.academic_level or "Undergraduate"

    topic_note: str | None = None
    recommended_difficulty = preferred_difficulty or "Intermediate"

    try:
        perf = compute_student_performance(db, student)
        if topic_id is not None:
            for tp in perf.get("topic_performance", []):
                if tp.get("topic_id") == topic_id and tp.get("questions_attempted", 0) > 0:
                    acc = tp.get("accuracy_percentage", 0.0)
                    status_label = tp.get("status", "Needs Revision")
                    ev_strength = tp.get("evidence_strength", "Provisional")
                    topic_note = (
                        f"Student has attempted {tp['questions_attempted']} diagnostic question(s) on "
                        f"'{tp['topic_name']}' with {acc:.1f}% accuracy ({status_label}, {ev_strength} evidence)."
                    )
                    if acc < 60.0:
                        recommended_difficulty = "Beginner"
                    elif acc >= 85.0 and ev_strength == "Established":
                        recommended_difficulty = "Advanced"
                    break
        elif subject_id is not None:
            for sp in perf.get("subject_performance", []):
                if sp.get("subject_id") == subject_id and sp.get("assessments_completed", 0) > 0:
                    avg = sp.get("average_score_percentage", 0.0)
                    topic_note = (
                        f"Student has completed {sp['assessments_completed']} assessment(s) in subject "
                        f"'{sp['subject_name']}' (average {avg:.1f}%)."
                    )
                    break
    except Exception:
        # Never block tutoring if performance analytics are unavailable or unseeded in an isolated test
        topic_note = None

    effective_difficulty = difficulty_override or recommended_difficulty or "Intermediate"
    return {
        "academic_level": academic_level,
        "learning_style": learning_style,
        "learning_pace": learning_pace,
        "effective_difficulty": effective_difficulty,
        "topic_assessment_note": topic_note,
    }


def _build_bounded_history_turns(
    prior_messages: list[ChatMessage],
    max_messages: int,
    max_history_chars: int = 3600,
) -> list[dict[str, str]]:
    """Convert recent persistent chat turns into bounded Ollama chat messages."""
    if not prior_messages or max_messages <= 0:
        return []
    recent = prior_messages[-max_messages:]
    selected_reversed: list[dict[str, str]] = []
    char_budget = max_history_chars

    for msg in reversed(recent):
        text = (msg.content or "").strip()
        if not text:
            continue
        clipped = text[:1200]
        if char_budget - len(clipped) < 0 and selected_reversed:
            break
        selected_reversed.append({"role": msg.role, "content": clipped})
        char_budget -= len(clipped)

    return list(reversed(selected_reversed))


def _build_insufficient_evidence_answer(retrieval: RetrievalResult) -> str:
    reason = retrieval.scope_message or "No matching study material passages were found."
    return (
        "I could not find enough supporting information in your uploaded study materials to answer "
        f"that accurately.\n\n**Reason:** {reason}\n\n"
        "**What you can try next:**\n"
        "- Upload relevant PDF, DOCX, or TXT notes on the **My Study Materials** page.\n"
        "- Broaden your scope filter (e.g., search across **All Documents** instead of a single document/topic).\n"
        "- Or switch to **General AI Tutor Mode** if you would like a broader academic explanation beyond your uploaded files."
    )


def _build_ollama_fallback_answer(
    ollama_res: OllamaGenerationResult,
    retrieved_chunks: list[dict[str, Any]],
) -> str:
    header = (
        f"The local AI model (`{ollama_res.model_name}`) could not complete generation right now "
        f"({ollama_res.error_detail or ollama_res.status}). You can safely retry in a moment."
    )
    if not retrieved_chunks:
        return header
    excerpt_lines = [header, "", "**Relevant excerpts retrieved from your study materials:**"]
    for item in retrieved_chunks[:3]:
        loc = (
            f"Page {item['page_range'] or item['page_number']}"
            if (item.get("page_range") or item.get("page_number"))
            else "Notes"
        )
        snippet = " ".join(item["chunk_text"].split())[:260]
        excerpt_lines.append(
            f"- **[{item['citation_label']}] {item['document_title']} ({loc})**: \"{snippet}...\""
        )
    return "\n".join(excerpt_lines)


def execute_rag_pipeline(
    db: Session,
    student: Student,
    question: str,
    answer_mode: str,
    response_mode: str,
    difficulty_override: str | None = None,
    subject_id: int | None = None,
    topic_id: int | None = None,
    document_ids: list[int] | None = None,
    top_k: int | None = None,
    prior_messages: list[ChatMessage] | None = None,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
    llm_generator=None,
) -> RagExecutionOutcome:
    """Execute full RAG pipeline: retrieval, evidence gate, prompt construction, Ollama call, citation validation."""
    settings = get_settings()
    embedder = embedding_service or get_embedding_service()
    store = vector_store or get_vector_store()
    generator = llm_generator or generate_chat_completion

    academic_ctx = resolve_student_academic_context(
        db=db,
        student=student,
        subject_id=subject_id,
        topic_id=topic_id,
        difficulty_override=difficulty_override,
    )
    effective_difficulty = academic_ctx["effective_difficulty"]

    prior_user_texts = [m.content for m in (prior_messages or []) if m.role == "user"]
    retrieval = retrieve_relevant_chunks(
        db=db,
        student=student,
        question=question,
        subject_id=subject_id,
        topic_id=topic_id,
        document_ids=document_ids,
        recent_user_messages=prior_user_texts,
        top_k=top_k,
        embedding_service=embedder,
        vector_store=store,
    )

    disclaimer = GENERAL_AI_DISCLAIMER if answer_mode == "general_ai" else None

    # Strict Study Material Mode abstains immediately when retrieved evidence is insufficient.
    if answer_mode == "study_material" and retrieval.insufficient_evidence:
        return RagExecutionOutcome(
            answer_text=_build_insufficient_evidence_answer(retrieval),
            generation_status="insufficient_evidence",
            model_name=settings.ollama_model,
            citations=[],
            insufficient_evidence=True,
            retrieval_result=retrieval,
            effective_difficulty=effective_difficulty,
            general_ai_disclaimer=None,
            fallback_note=retrieval.scope_message,
            generation_latency_ms=0,
        )

    system_prompt = build_tutor_system_prompt(
        answer_mode=answer_mode,
        response_mode=response_mode,
        effective_difficulty=effective_difficulty,
        academic_context=academic_ctx,
    )
    history_turns = _build_bounded_history_turns(
        prior_messages=prior_messages or [],
        max_messages=settings.max_chat_history_messages,
    )
    user_turn = build_tutor_user_message(
        question=question,
        retrieved_chunks=retrieval.chunks,
    )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        *history_turns,
        {"role": "user", "content": user_turn},
    ]

    llm_res: OllamaGenerationResult = generator(messages=messages)
    if llm_res.status != "completed":
        fallback_answer = _build_ollama_fallback_answer(llm_res, retrieval.chunks)
        return RagExecutionOutcome(
            answer_text=fallback_answer,
            generation_status=llm_res.status,
            model_name=llm_res.model_name,
            citations=retrieval.chunks[:3],
            insufficient_evidence=retrieval.insufficient_evidence,
            retrieval_result=retrieval,
            effective_difficulty=effective_difficulty,
            general_ai_disclaimer=disclaimer,
            fallback_note=llm_res.error_detail,
            generation_latency_ms=llm_res.latency_ms,
        )

    validation: CitationValidationResult = validate_and_extract_citations(
        response_text=llm_res.content,
        retrieved_chunks=retrieval.chunks,
    )

    final_answer = validation.cleaned_text or llm_res.content
    fallback_note = None
    if validation.invalid_labels_stripped:
        fallback_note = (
            "Removed unverified citation tag(s): "
            + ", ".join(f"[{lbl}]" for lbl in validation.invalid_labels_stripped)
        )

    cited_items = validation.cited_items
    # In Study Material Mode, if retrieved chunks existed but the model omitted explicit [S#] markers,
    # still surface top retrieved supporting passages transparently without fabricating inline [S#] text.
    if answer_mode == "study_material" and not cited_items and retrieval.chunks:
        cited_items = retrieval.chunks[:2]
        if fallback_note is None:
            fallback_note = "Supporting retrieved excerpts are listed below the response."

    return RagExecutionOutcome(
        answer_text=final_answer,
        generation_status="completed",
        model_name=llm_res.model_name,
        citations=cited_items,
        insufficient_evidence=retrieval.insufficient_evidence,
        retrieval_result=retrieval,
        effective_difficulty=effective_difficulty,
        general_ai_disclaimer=disclaimer,
        fallback_note=fallback_note,
        generation_latency_ms=llm_res.latency_ms,
    )
