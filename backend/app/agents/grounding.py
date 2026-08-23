"""
Grounding wrapper for RAG (and empty-library fallback).

When retrieved chunks are present, the patterns must answer from those passages
and cite the source filenames. When the library is empty / retrieval returns
nothing, they fall back to general academic knowledge.

The returned `mode` is what the UI reports as the answer's provenance, so a
grounded answer and a general-knowledge one are never confused.
"""
from __future__ import annotations

from typing import Optional


def compose_rag_task(prompt: str, chunks: Optional[list[dict]] = None) -> tuple[str, str]:
    """
    Returns (task_string, mode) where mode is "rag" or "general".
    Each chunk dict: {text, filename, folder, score, doc_id, chunk_index}.
    """
    user = (prompt or "").strip()
    hits = [c for c in (chunks or []) if (c.get("text") or "").strip()]

    if not hits:
        task = (
            "SOURCE MODE: general knowledge.\n"
            "No relevant passages were retrieved from the document library "
            "(it may be empty, or nothing matched the query).\n"
            "Answer using general academic knowledge.\n"
            "If you are unsure, say so rather than inventing specifics.\n\n"
            f"STUDENT REQUEST:\n{user}"
        )
        return task, "general"

    passages = []
    for i, c in enumerate(hits, start=1):
        loc = c.get("folder") or ""
        name = c.get("filename") or "document"
        path = f"{loc}/{name}" if loc else name
        score = c.get("score")
        score_bit = f" · similarity {score:.2f}" if isinstance(score, (int, float)) else ""
        passages.append(
            f"[Passage {i} · {path}{score_bit}]\n{(c.get('text') or '').strip()}"
        )

    joined = "\n\n".join(passages)
    task = (
        "SOURCE MODE: RAG (retrieved passages from the vector library).\n"
        "Relevant passages were retrieved from the student's uploaded documents "
        "via vector similarity search.\n"
        "You MUST answer using these passages as the primary source.\n"
        "Do NOT invent facts that are not supported by the passages.\n"
        "Cite the source filename(s) when you use a passage.\n"
        "If the passages do not cover part of the request, say what is missing "
        "instead of guessing.\n"
        "Light general knowledge is allowed only to explain terms that appear "
        "in the passages, and must be marked clearly.\n\n"
        f"STUDENT REQUEST:\n{user}\n\n"
        f"RETRIEVED PASSAGES:\n{joined}"
    )
    return task, "rag"
