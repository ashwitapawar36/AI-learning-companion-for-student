"""Document text extraction and academic text normalization for PDF, DOCX, and TXT files."""

import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import docx
from pypdf import PdfReader


class DocumentParseError(Exception):
    """Raised cleanly when an uploaded study material cannot be extracted safely."""


@dataclass
class ExtractedBlock:
    """Structured extracted text unit preserving provenance for citation accuracy."""

    text: str
    page_number: int | None = None
    section_heading: str | None = None


@dataclass
class ParsedDocumentResult:
    """Extracted document blocks plus document-level counts and cleaning notes."""

    blocks: list[ExtractedBlock]
    page_count: int | None
    extracted_char_count: int


_HYPHEN_WRAP_RE = re.compile(r"([a-z]{2,})-\n([a-z]{2,})")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_NUMBERED_HEADING_RE = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+[A-Z][^\n]{2,90}|#{1,4}\s+.+)$")


def clean_academic_text(text: str) -> str:
    """Normalize whitespace, de-hyphenate line wraps, and preserve paragraph boundaries."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # Remove invisible soft hyphens / zero-width chars
    normalized = normalized.replace("\u00ad", "").replace("\u200b", "")
    normalized = _HYPHEN_WRAP_RE.sub(r"\1\2", normalized)
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in normalized.split("\n")]
    joined = "\n".join(lines)
    joined = _MULTI_NEWLINE_RE.sub("\n\n", joined)
    return joined.strip()


def _detect_heading_from_line(line: str) -> str | None:
    """Detect simple Markdown or numbered section headings inside plain text."""
    stripped = line.strip()
    if not stripped or len(stripped) > 100:
        return None
    if stripped.startswith("#"):
        return stripped.lstrip("#").strip()[:200] or None
    if _NUMBERED_HEADING_RE.match(stripped) and not stripped.endswith((".", "?", "!")):
        return stripped[:200]
    if stripped.isupper() and 4 <= len(stripped) <= 80 and any(ch.isalpha() for ch in stripped):
        return stripped.title()[:200]
    return None


def _strip_repeated_headers_footers(page_texts: list[str]) -> list[str]:
    """Remove identical short header/footer lines repeating across >= 3 PDF pages."""
    if len(page_texts) < 3:
        return page_texts
    first_lines: Counter[str] = Counter()
    last_lines: Counter[str] = Counter()
    split_pages: list[list[str]] = []
    for raw in page_texts:
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        split_pages.append(lines)
        if lines:
            if len(lines[0]) <= 80:
                first_lines[lines[0]] += 1
            if len(lines[-1]) <= 80:
                last_lines[lines[-1]] += 1

    threshold = max(3, len(page_texts) // 2)
    repeated_headers = {line for line, cnt in first_lines.items() if cnt >= threshold}
    repeated_footers = {line for line, cnt in last_lines.items() if cnt >= threshold}

    cleaned_pages: list[str] = []
    for lines in split_pages:
        filtered = list(lines)
        if filtered and filtered[0] in repeated_headers:
            filtered = filtered[1:]
        if filtered and filtered[-1] in repeated_footers:
            filtered = filtered[:-1]
        cleaned_pages.append("\n".join(filtered))
    return cleaned_pages


def _parse_pdf(file_path: Path) -> ParsedDocumentResult:
    """Extract text page-by-page from a PDF using pypdf, flagging encrypted/scanned files."""
    try:
        reader = PdfReader(str(file_path))
    except Exception as exc:
        raise DocumentParseError(f"Unable to open PDF file: {exc}") from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
        except Exception as exc:
            raise DocumentParseError(
                "This PDF is password-protected or encrypted and cannot be read."
            ) from exc
        if decrypt_result == 0:
            raise DocumentParseError(
                "This PDF is password-protected. Please upload an unencrypted PDF."
            )

    page_count = len(reader.pages)
    if page_count == 0:
        raise DocumentParseError("The uploaded PDF contains zero pages.")

    raw_pages: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise DocumentParseError(f"Failed extracting text from PDF page {idx}: {exc}") from exc
        raw_pages.append(text)

    normalized_pages = _strip_repeated_headers_footers(raw_pages)
    blocks: list[ExtractedBlock] = []
    total_chars = 0

    for idx, page_text in enumerate(normalized_pages, start=1):
        cleaned = clean_academic_text(page_text)
        if not cleaned:
            continue
        total_chars += len(cleaned)
        first_line = cleaned.splitlines()[0] if cleaned.splitlines() else ""
        heading = _detect_heading_from_line(first_line)
        blocks.append(
            ExtractedBlock(
                text=cleaned,
                page_number=idx,
                section_heading=heading,
            )
        )

    if total_chars < 30:
        raise DocumentParseError(
            "No extractable text was found in this PDF. It appears to be a scanned image PDF; "
            "OCR is not enabled in this phase, so please upload a text-based PDF, DOCX, or TXT file."
        )

    return ParsedDocumentResult(
        blocks=blocks,
        page_count=page_count,
        extracted_char_count=total_chars,
    )


def _parse_docx(file_path: Path) -> ParsedDocumentResult:
    """Extract paragraphs, section headings, and tables from a DOCX file."""
    # Safety check: reject symlinks or invalid OOXML
    if os.path.islink(file_path):
        raise DocumentParseError("Symbolic link study files are not permitted.")
    try:
        document = docx.Document(str(file_path))
    except Exception as exc:
        raise DocumentParseError(f"Unable to parse DOCX document: {exc}") from exc

    blocks: list[ExtractedBlock] = []
    current_heading: str | None = None
    buffer_lines: list[str] = []
    total_chars = 0

    def _flush_buffer() -> None:
        nonlocal total_chars
        if not buffer_lines:
            return
        joined = clean_academic_text("\n\n".join(buffer_lines))
        buffer_lines.clear()
        if joined:
            total_chars += len(joined)
            blocks.append(
                ExtractedBlock(
                    text=joined,
                    page_number=None,
                    section_heading=current_heading,
                )
            )

    for para in document.paragraphs:
        text = clean_academic_text(para.text)
        if not text:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.lower().startswith("heading"):
            _flush_buffer()
            current_heading = text[:200]
            buffer_lines.append(text)
        else:
            buffer_lines.append(text)

    for table in document.tables:
        row_texts: list[str] = []
        for row in table.rows:
            cells = [clean_academic_text(cell.text) for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                row_texts.append(" | ".join(non_empty))
        if row_texts:
            buffer_lines.append("\n".join(row_texts))

    _flush_buffer()

    if total_chars < 15:
        raise DocumentParseError("The uploaded DOCX file contains no readable text content.")

    return ParsedDocumentResult(
        blocks=blocks,
        page_count=None,
        extracted_char_count=total_chars,
    )


def _parse_txt(file_path: Path) -> ParsedDocumentResult:
    """Decode plain text study notes and segment gently by detected headings."""
    raw_bytes = file_path.read_bytes()
    decoded: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        raise DocumentParseError("Could not decode text file using supported character encodings.")

    cleaned = clean_academic_text(decoded)
    if len(cleaned) < 10:
        raise DocumentParseError("The uploaded text file is too short or contains no readable notes.")

    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    blocks: list[ExtractedBlock] = []
    current_heading: str | None = None
    current_group: list[str] = []

    for para in paragraphs:
        first_line = para.splitlines()[0] if para.splitlines() else ""
        detected = _detect_heading_from_line(first_line)
        if detected and current_group:
            blocks.append(
                ExtractedBlock(
                    text="\n\n".join(current_group),
                    page_number=None,
                    section_heading=current_heading,
                )
            )
            current_group = [para]
            current_heading = detected
        else:
            if detected and current_heading is None:
                current_heading = detected
            current_group.append(para)

    if current_group:
        blocks.append(
            ExtractedBlock(
                text="\n\n".join(current_group),
                page_number=None,
                section_heading=current_heading,
            )
        )

    total_chars = sum(len(block.text) for block in blocks)
    return ParsedDocumentResult(
        blocks=blocks,
        page_count=None,
        extracted_char_count=total_chars,
    )


def parse_document_file(file_path: Path, file_type: str) -> ParsedDocumentResult:
    """Parse PDF, DOCX, or TXT into cleaned academic blocks with provenance."""
    kind = file_type.lower().strip()
    if kind == "pdf":
        return _parse_pdf(file_path)
    if kind == "docx":
        return _parse_docx(file_path)
    if kind == "txt":
        return _parse_txt(file_path)
    raise DocumentParseError(f"Unsupported file type '{file_type}'.")
