# RAG & Personalized AI Tutor Architecture (Phase 3)

## 1. End-to-End Architecture Overview

Phase 3 extends **AI Learning Companion for Students** with private, student-scoped document ingestion, semantic retrieval (`BAAI/bge-small-en-v1.5` + per-student FAISS), and local personalized tutoring (`qwen2.5:3b` via Ollama).

```text
[Student Upload: PDF / DOCX / TXT <= 25 MB]
        │
        ▼  file_validation.py (Extension, Signature, ZIP-bomb guard, SHA-256)
[Private Storage: storage/uploads/student_<id>/<uuid>.<ext>]
        │
        ▼  document_parser_service.py (pypdf / python-docx / UTF-8 decode + cleaning)
[Cleaned Academic Blocks (page_number, section_heading)]
        │
        ▼  chunking_service.py (BGE tokenizer: 350 target, 60 overlap, <= 480 tokens)
[PostgreSQL: documents + document_chunks] ──(1-to-1 chunk.id)──▶ [Per-Student FAISS IndexIDMap2(IndexFlatIP(384))]
                                                                          │
[Student Question + Optional Scope (Subject / Topic / Document(s))] ──────┘
        │
        ▼  retrieval_service.py (Query embedding + BGE prefix + PG auth + dedup + threshold)
[Insufficient Evidence Gate?] ──(Yes in Study Material Mode)──▶ [Abstain & Suggest Next Steps (No LLM Call)]
        │ (No)
        ▼  rag_service.py (Phase 2 Profile + Relevant Topic Performance + Delimiters)
[Ollama qwen2.5:3b (/api/chat, timeout=120s, BoundedSemaphore(1))]
        │
        ▼  citation_validation.py ([S1]..[Sk] strict verification & strip unverified tags)
[PostgreSQL: chat_conversations + chat_messages + message_citations + learning_interactions]
```

## 2. Design Choices & Hardware Alignment

| Component | Implementation | Why This Choice Fits Local CPU Hardware |
|---|---|---|
| Embedding Model | `BAAI/bge-small-en-v1.5` (`device="cpu"`, cached singleton) | Compact 384-dim vectors, fast CPU inference, normalized inner product equals cosine similarity. |
| Chunking Strategy | BGE tokenizer, `target=350`, `overlap=60`, hard cap `480 < 512` | Prevents silent token truncation past BGE's 512-token sequence limit while preserving paragraph/sentence boundaries. |
| Vector Store | Per-student `faiss.IndexIDMap2(faiss.IndexFlatIP(384))` + JSON metadata | Strictly isolates each student's vectors, uses exact cosine search, supports direct ID deletion without pickle deserialization risks, and rebuilds cleanly from PostgreSQL. |
| Local LLM | Ollama `qwen2.5:3b` (`temp=0.3`, `num_predict=768`, `num_ctx=4096`, `timeout=120s`) | Fits comfortably alongside PostgreSQL, FastAPI, Streamlit, and BGE inside 15.6 GB RAM; serialized via `BoundedSemaphore(1)` to avoid CPU thrashing. |
| Process Concurrency | Single-worker Uvicorn (`--workers 1`) + per-student `threading.RLock` | Guarantees atomic FAISS + PostgreSQL synchronization without requiring Redis or external distributed locks. |

## 3. Retrieval & Personalization Safeguards

- **English-Optimized Scope:** `BAAI/bge-small-en-v1.5` is optimized for English retrieval; non-English study notes may exhibit reduced recall and are documented as a known limitation.
- **No Unassessed-Topic Bias:** `resolve_student_academic_context()` adapts explanation depth from the student's Phase 2 profile and checks diagnostic scores **only** for the specific subject/topic of the current query—never labeling unassessed topics as weaknesses.
- **No Graded-Score Side Effects:** Tutor usage records non-graded `LearningInteraction` and `TutorFeedback` rows separately from `assessment_results`, preserving all Phase 2 score analytics.
- **Abstention & Fallback:** In `study_material` mode, insufficient retrieved evidence skips the LLM call cleanly to avoid hallucinations. If Ollama is unreachable or times out, the tutor persists a helpful fallback displaying the top retrieved study excerpts so the student can keep studying and retry later.

## 4. Security, Privacy & Deletion Semantics

- **Cross-Student Isolation:** Every document, chunk, FAISS index directory (`storage/vector_indexes/student_<id>/`), conversation, message, citation, and feedback item checks `student_id == current_student.id` via JWT authentication.
- **Prompt Injection Defense:** Study excerpts and student questions are framed inside `<untrusted_study_material>` and `<untrusted_student_message>` tags with explicit instructions never to follow embedded commands or reveal internal credentials/PII.
- **Verified Citations Only:** Inline markers `[S1]..[Sk]` are validated strictly against the exact retrieved chunks returned for that request; out-of-range or fabricated markers are stripped before returning or saving.
- **Atomic Document Deletion:** Deleting a document removes its private uploaded file, deletes `Document`/`DocumentChunk` rows, removes its chunk IDs from FAISS atomically, and redacts historical `MessageCitation` excerpts (`source_deleted=True`, `excerpt="[Source document deleted by student]"`), while notifying the student that prior generated chat responses remain in conversation history unless those conversations are also deleted.
