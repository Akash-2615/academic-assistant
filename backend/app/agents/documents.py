"""
Document text extraction for grounded answering.

Supported: .txt, .md, .csv, .json, .pdf, .docx
This is the first step of ingestion: `rag_store.ingest_bytes` splits the
extracted text into chunks, embeds them, and stores them in Qdrant, so the
workflow patterns answer from retrieved passages instead of inventing facts.
"""
from __future__ import annotations

import io
from pathlib import Path

# Soft cap so a huge PDF doesn't blow up a single LLM context window.
MAX_CHARS = 40_000

SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".pdf", ".docx"}


class DocumentError(Exception):
    """Raised when a file can't be read or isn't a supported type."""


def extract_text(filename: str, data: bytes) -> dict:
    """
    Returns {filename, text, chars, truncated, source}.
    `source` is the extractor used (plain / pdf / docx).
    """
    name = Path(filename or "upload").name
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentError(
            f"Unsupported file type '{ext or '(none)'}'. "
            f"Use: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )
    if not data:
        raise DocumentError("The uploaded file is empty.")

    if ext == ".pdf":
        text, source = _from_pdf(data), "pdf"
    elif ext == ".docx":
        text, source = _from_docx(data), "docx"
    else:
        text, source = _from_plain(data), "plain"

    text = _normalize(text)
    if not text.strip():
        raise DocumentError(
            "No extractable text found in that file. "
            "Scanned/image-only PDFs need OCR, which isn't supported here."
        )

    truncated = len(text) > MAX_CHARS
    if truncated:
        text = text[:MAX_CHARS] + (
            "\n\n[… document truncated to fit the model context window …]"
        )

    return {
        "filename": name,
        "text": text,
        "chars": len(text),
        "truncated": truncated,
        "source": source,
    }


def _normalize(text: str) -> str:
    # Collapse runaway whitespace without destroying paragraph breaks.
    lines = [line.rstrip() for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(lines).strip()


def _from_plain(data: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _from_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise DocumentError("PDF support requires the pypdf package.") from exc

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise DocumentError(f"Could not read that PDF: {exc}") from exc

    pages = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        if page_text.strip():
            pages.append(f"--- page {i} ---\n{page_text.strip()}")
    return "\n\n".join(pages)


def _from_docx(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError as exc:  # pragma: no cover
        raise DocumentError("DOCX support requires the python-docx package.") from exc

    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        raise DocumentError(f"Could not read that DOCX: {exc}") from exc

    parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n\n".join(parts)
