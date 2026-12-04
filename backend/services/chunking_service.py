"""Token-aware academic chunking bounded strictly under BGE's 512-token sequence limit."""

import re
from dataclasses import dataclass

from backend.config import get_settings
from backend.services.document_parser_service import ExtractedBlock
from backend.services.embedding_service import EmbeddingService, get_embedding_service

# Leave headroom for [CLS]/[SEP] special tokens inside 512 max_seq_length
HARD_MAX_CONTENT_TOKENS = 480
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'`])")


@dataclass
class ChunkSegment:
    """Prepared chunk text with page/section provenance and verified token count."""

    chunk_index: int
    chunk_text: str
    page_number: int | None
    page_range: str | None
    section_heading: str | None
    token_count: int


@dataclass
class _AtomicUnit:
    """Internal paragraph/sentence piece carrying provenance before merging into chunks."""

    text: str
    token_count: int
    page_number: int | None
    section_heading: str | None


def _split_oversized_text(
    text: str,
    max_tokens: int,
    overlap_tokens: int,
    embedding_service: EmbeddingService,
) -> list[str]:
    """Split a long paragraph by sentences, or by token window if a single sentence is huge."""
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if len(sentences) > 1:
        pieces: list[str] = []
        current_sents: list[str] = []
        current_tokens = 0
        for sent in sentences:
            sent_tokens = embedding_service.count_tokens(sent)
            if sent_tokens > max_tokens:
                if current_sents:
                    pieces.append(" ".join(current_sents))
                    current_sents = []
                    current_tokens = 0
                pieces.extend(
                    _split_by_token_window(sent, max_tokens, overlap_tokens, embedding_service)
                )
                continue
            if current_tokens + sent_tokens > max_tokens and current_sents:
                pieces.append(" ".join(current_sents))
                current_sents = [sent]
                current_tokens = sent_tokens
            else:
                current_sents.append(sent)
                current_tokens += sent_tokens
        if current_sents:
            pieces.append(" ".join(current_sents))
        return pieces

    return _split_by_token_window(text, max_tokens, overlap_tokens, embedding_service)


def _split_by_token_window(
    text: str,
    max_tokens: int,
    overlap_tokens: int,
    embedding_service: EmbeddingService,
) -> list[str]:
    """Fallback deterministic token-ID window splitter guaranteeing token_count <= max_tokens."""
    tokenizer = embedding_service.get_tokenizer()
    token_ids = tokenizer.encode(text, add_special_tokens=False, truncation=False)
    if len(token_ids) <= max_tokens:
        return [text.strip()]

    step = max(1, max_tokens - min(overlap_tokens, max_tokens // 3))
    windows: list[str] = []
    for start in range(0, len(token_ids), step):
        slice_ids = token_ids[start : start + max_tokens]
        decoded = tokenizer.decode(slice_ids, skip_special_tokens=True).strip()
        if decoded:
            windows.append(decoded)
        if start + max_tokens >= len(token_ids):
            break
    return windows


def _format_page_metadata(pages: list[int | None]) -> tuple[int | None, str | None]:
    """Compute primary page_number and human-readable page_range when a chunk spans pages."""
    valid_pages = sorted({p for p in pages if p is not None})
    if not valid_pages:
        return None, None
    if len(valid_pages) == 1:
        return valid_pages[0], str(valid_pages[0])
    return valid_pages[0], f"{valid_pages[0]}-{valid_pages[-1]}"


def chunk_extracted_blocks(
    blocks: list[ExtractedBlock],
    target_tokens: int | None = None,
    overlap_tokens: int | None = None,
    embedding_service: EmbeddingService | None = None,
) -> list[ChunkSegment]:
    """Convert extracted blocks into overlapping, token-bounded ChunkSegments."""
    settings = get_settings()
    target = min(target_tokens or settings.rag_chunk_size_tokens, HARD_MAX_CONTENT_TOKENS)
    overlap = min(overlap_tokens if overlap_tokens is not None else settings.rag_chunk_overlap_tokens, target // 2)
    embedder = embedding_service or get_embedding_service()

    # Step 1: break blocks into paragraphs <= target tokens
    atomic_units: list[_AtomicUnit] = []
    for block in blocks:
        paragraphs = [p.strip() for p in block.text.split("\n\n") if p.strip()]
        for para in paragraphs:
            tok_cnt = embedder.count_tokens(para)
            if tok_cnt <= target:
                atomic_units.append(
                    _AtomicUnit(
                        text=para,
                        token_count=tok_cnt,
                        page_number=block.page_number,
                        section_heading=block.section_heading,
                    )
                )
            else:
                for piece in _split_oversized_text(para, target, overlap, embedder):
                    piece_tok = embedder.count_tokens(piece)
                    if piece_tok > 0:
                        atomic_units.append(
                            _AtomicUnit(
                                text=piece,
                                token_count=piece_tok,
                                page_number=block.page_number,
                                section_heading=block.section_heading,
                            )
                        )

    if not atomic_units:
        return []

    # Step 2: greedily assemble chunks up to target_tokens with trailing unit overlap
    chunks: list[ChunkSegment] = []
    idx = 0
    chunk_counter = 0

    while idx < len(atomic_units):
        group: list[_AtomicUnit] = []
        group_tokens = 0
        j = idx
        while j < len(atomic_units):
            unit = atomic_units[j]
            if group and group_tokens + unit.token_count > target:
                break
            group.append(unit)
            group_tokens += unit.token_count
            j += 1

        chunk_text = "\n\n".join(u.text for u in group).strip()
        if chunk_text:
            verified_tokens = embedder.count_tokens(chunk_text)
            if verified_tokens > HARD_MAX_CONTENT_TOKENS:
                # Safety split if newline merging pushed slightly over hard ceiling
                for sub_text in _split_by_token_window(
                    chunk_text, HARD_MAX_CONTENT_TOKENS, overlap, embedder
                ):
                    sub_tok = embedder.count_tokens(sub_text)
                    page_num, page_rng = _format_page_metadata([u.page_number for u in group])
                    heading = next((u.section_heading for u in group if u.section_heading), None)
                    chunks.append(
                        ChunkSegment(
                            chunk_index=chunk_counter,
                            chunk_text=sub_text,
                            page_number=page_num,
                            page_range=page_rng,
                            section_heading=heading,
                            token_count=sub_tok,
                        )
                    )
                    chunk_counter += 1
            else:
                page_num, page_rng = _format_page_metadata([u.page_number for u in group])
                heading = next((u.section_heading for u in group if u.section_heading), None)
                chunks.append(
                    ChunkSegment(
                        chunk_index=chunk_counter,
                        chunk_text=chunk_text,
                        page_number=page_num,
                        page_range=page_rng,
                        section_heading=heading,
                        token_count=verified_tokens,
                    )
                )
                chunk_counter += 1

        if j >= len(atomic_units):
            break

        # Rewind overlap units from the tail of `group` while ensuring forward progress
        if overlap > 0 and len(group) > 1:
            overlap_accum = 0
            overlap_units = 0
            for back_unit in reversed(group[1:]):
                if overlap_accum + back_unit.token_count > overlap and overlap_units > 0:
                    break
                overlap_accum += back_unit.token_count
                overlap_units += 1
                if overlap_accum >= overlap:
                    break
            next_idx = j - overlap_units
            idx = max(idx + 1, next_idx)
        else:
            idx = j

    return chunks
