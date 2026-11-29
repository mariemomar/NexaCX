from dataclasses import dataclass
import re
from typing import Sequence

from src.nexacx.rag import ExtractedSection


@dataclass
class DocumentChunk:
    chunk_index: int
    text: str            # Clean text stored in payload & shown in citations
    embedded_text: str   # Context-enriched text sent to Cohere embed_documents
    section: str | None
    page_number: int | None
    char_count: int


def _split_paragraphs_with_overlap(
    text: str,
    *,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    blocks = [b.strip() for b in re.split(r"\n\n+", text) if b.strip()]
    chunks: list[str] = []
    current = ""

    for block in blocks:
        # If a single block exceeds max_chars, split on sentence boundaries
        if len(block) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            sentences = re.split(r"(?<=[.!?])\s+", block)
            sent_buf = ""
            for sent in sentences:
                if len(sent_buf) + len(sent) + 1 <= max_chars:
                    sent_buf = f"{sent_buf} {sent}".strip()
                else:
                    if sent_buf:
                        chunks.append(sent_buf.strip())
                    sent_buf = sent[:max_chars]
            if sent_buf:
                current = sent_buf.strip()
            continue

        candidate = f"{current}\n\n{block}".strip() if current else block
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current.strip())
            tail = current[-overlap_chars:].strip() if overlap_chars > 0 else ""
            # Snap overlap forward to a word boundary to avoid mid-word cuts
            if tail and " " in tail:
                tail = tail.split(" ", 1)[1]
            current = f"{tail}\n\n{block}".strip() if tail else block

    if current.strip():
        chunks.append(current.strip())

    return chunks


def chunk_extracted_sections(
    sections: Sequence[ExtractedSection],
    *,
    document_title: str,
    category: str = "general",
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    next_index = 0

    for sec in sections:
        parts = _split_paragraphs_with_overlap(
            sec.text,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        for part in parts:
            context_parts = [f"Document: {document_title}"]
            if category:
                context_parts.append(f"Category: {category}")
            if sec.section:
                context_parts.append(f"Section: {sec.section}")
            if sec.page_number is not None:
                context_parts.append(f"Page: {sec.page_number}")

            header = "[" + " | ".join(context_parts) + "]"
            embedded_text = f"{header}\n{part}"

            chunks.append(
                DocumentChunk(
                    chunk_index=next_index,
                    text=part,
                    embedded_text=embedded_text,
                    section=sec.section,
                    page_number=sec.page_number,
                    char_count=len(part),
                )
            )
            next_index += 1

    return chunks