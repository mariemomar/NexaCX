from dataclasses import dataclass
from io import BytesIO
import re

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ExtractedSection:
    text: str
    section: str | None = None
    page_number: int | None = None


def _normalize_text(raw: str) -> str:
    # Fix hyphenated line breaks across wrapped lines and collapse excessive blank lines
    cleaned = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", raw)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_pdf(file_bytes: bytes, fallback_title: str = "Document") -> list[ExtractedSection]:
    if not file_bytes:
        raise ValueError("PDF file content is empty.")

    reader = PdfReader(BytesIO(file_bytes))
    sections: list[ExtractedSection] = []

    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        normalized = _normalize_text(raw_text)
        if normalized:
            sections.append(
                ExtractedSection(
                    text=normalized,
                    section=f"Page {idx}",
                    page_number=idx,
                )
            )

    if not sections:
        raise ValueError(f"No extractable text found in PDF '{fallback_title}'.")
    return sections


def _table_to_markdown(table) -> str:
    rows: list[str] = []
    for row in table.rows:
        cells = [_normalize_text(cell.text).replace("\n", " ") for cell in row.cells]
        if any(cells):
            rows.append("| " + " | ".join(cells) + " |")
    if len(rows) >= 2:
        col_count = len(table.rows[0].cells)
        separator = "| " + " | ".join(["---"] * col_count) + " |"
        rows.insert(1, separator)
    return "\n".join(rows)


def extract_docx(file_bytes: bytes, fallback_title: str = "Document") -> list[ExtractedSection]:
    if not file_bytes:
        raise ValueError("DOCX file content is empty.")

    doc = DocxDocument(BytesIO(file_bytes))
    current_heading: str | None = None
    current_lines: list[str] = []
    sections: list[ExtractedSection] = []

    def flush_section() -> None:
        combined = _normalize_text("\n\n".join(current_lines))
        if combined:
            sections.append(
                ExtractedSection(
                    text=combined,
                    section=current_heading or "General",
                    page_number=None,
                )
            )
        current_lines.clear()

    # Walk top-level block elements in document order (paragraphs + tables)
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = _normalize_text(para.text)
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading"):
                flush_section()
                current_heading = text
            else:
                current_lines.append(text)
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            table_md = _table_to_markdown(tbl)
            if table_md:
                current_lines.append(table_md)

    flush_section()

    if not sections:
        raise ValueError(f"No extractable text found in DOCX '{fallback_title}'.")
    return sections


def extract_document_sections(
    *,
    file_bytes: bytes,
    source_type: str,
    title: str = "Document",
) -> list[ExtractedSection]:
    normalized_type = source_type.lower().lstrip(".")
    if normalized_type == "pdf":
        return extract_pdf(file_bytes, fallback_title=title)
    if normalized_type == "docx":
        return extract_docx(file_bytes, fallback_title=title)
    raise ValueError(f"Unsupported document type: '{source_type}'. Expected 'pdf' or 'docx'.")