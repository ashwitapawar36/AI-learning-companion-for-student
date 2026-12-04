"""Validation and sanitization of [S#] citations returned by the AI Tutor."""

import re
from dataclasses import dataclass
from typing import Any

_CITATION_TAG_RE = re.compile(r"\[S(\d+)\]")


@dataclass
class CitationValidationResult:
    """Result of validating model-emitted [S#] tags against retrieved chunks."""

    cleaned_text: str
    cited_items: list[dict[str, Any]]
    valid_labels: list[str]
    invalid_labels_stripped: list[str]


def validate_and_extract_citations(
    response_text: str,
    retrieved_chunks: list[dict[str, Any]],
) -> CitationValidationResult:
    """Verify [S#] tags strictly match retrieved chunks; strip invalid/fabricated labels."""
    by_label: dict[str, dict[str, Any]] = {
        chunk["citation_label"]: chunk for chunk in retrieved_chunks
    }
    seen_valid: list[str] = []
    invalid_stripped: list[str] = []

    def _replace_match(match: re.Match[str]) -> str:
        label = f"S{match.group(1)}"
        if label in by_label:
            if label not in seen_valid:
                seen_valid.append(label)
            return f"[{label}]"
        if label not in invalid_stripped:
            invalid_stripped.append(label)
        return ""

    cleaned = _CITATION_TAG_RE.sub(_replace_match, response_text or "")
    # Clean up extra spaces left if an invalid citation tag was removed before punctuation
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" +([.,;:!?])", r"\1", cleaned).strip()

    cited_items = [by_label[label] for label in seen_valid]
    return CitationValidationResult(
        cleaned_text=cleaned,
        cited_items=cited_items,
        valid_labels=seen_valid,
        invalid_labels_stripped=invalid_stripped,
    )
