"""
Suggested starter questions derived from whatever is in the library.

Given the uploaded documents (optionally scoped to selected files or a folder),
this proposes questions worth asking and attaches, for each one, the passage the
retriever actually returns for it. So a suggestion is never a guess about what
the corpus contains - it is a question the library demonstrably can answer.

No LLM call is involved, which matters for two reasons: suggestions appear
instantly, and they work with no API key configured at all.

Candidates are drawn in descending order of quality:
  1. Questions written in the document itself (a "Q:" line, or any sentence
     ending in a question mark). These are by far the best, since they are
     phrased by the author.
  2. Section headings, turned into questions using the document's own title as
     the subject - "Failure modes" in a document titled "Prompt Chaining"
     becomes "What are the failure modes of Prompt Chaining?".
  3. Recurring capitalised terms, as a last resort for documents with neither.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Optional

from . import documents as documents_agent
from . import rag_store
from . import pattern_prompts

MIN_LEN = 12
MAX_LEN = 180

# Headings that describe a document's own scaffolding rather than its subject,
# so they make poor question subjects.
_SKIP_HEADINGS = {
    "contents", "overview", "introduction", "summary", "index", "notes",
    "references", "further reading", "exam-style questions", "questions",
    "exam questions", "practice questions", "table of contents",
}

# Section headings that map to a natural question about the document's subject.
_HEADING_TEMPLATES = {
    "definition": "What is {topic}?",
    "core distinction": "What is the core distinction in {topic}?",
    "when to use it": "When should I use {topic}?",
    "when to use them": "When should I use {topic}?",
    "when not to use it": "When should I avoid {topic}?",
    "mechanics": "How does {topic} work?",
    "mechanics and implementation": "How is {topic} implemented?",
    "failure modes": "What are the failure modes of {topic}?",
    "trade-offs summary": "What are the trade-offs of {topic}?",
    "cost analysis": "What does {topic} cost?",
    "worked academic example": "Give me a worked example of {topic}.",
    "common misconceptions": "What are the common misconceptions about {topic}?",
}

_STOPWORDS = {
    "the", "this", "that", "these", "those", "with", "from", "into", "which",
    "what", "when", "where", "there", "their", "have", "has", "been", "being",
    "and", "for", "not", "but", "are", "was", "were", "its", "it's", "can",
    "will", "would", "should", "could", "than", "then", "them", "they", "such",
    "each", "also", "because", "however", "therefore", "about", "more", "most",
    "only", "very", "much", "many", "some", "any", "both", "same", "other",
}


def _clean(text: str) -> str:
    """Strips markdown emphasis and collapses whitespace."""
    text = re.sub(r"[*_`]+", "", text or "")
    return re.sub(r"\s+", " ", text).strip()


def _doc_title(text: str, filename: str) -> str:
    """
    The document's subject, used to give heading-derived questions context.
    Prefers the first level-one heading, falling back to the filename.
    """
    match = re.search(r"^#\s+(.+)$", text, flags=re.MULTILINE)
    title = _clean(match.group(1)) if match else Path(filename).stem.replace("-", " ")
    # Drop enumeration prefixes such as "Pattern 1 — " so the topic reads
    # naturally inside a question.
    title = re.sub(r"^(pattern|chapter|unit|section|module)\s+\d+\s*[-—:]\s*", "", title, flags=re.I)
    return title.strip()


def _resolve_deictics(question: str, topic: str) -> str:
    """
    Replaces back-references with the document's subject. A question reading
    "what is the precondition for this pattern?" is meaningless once lifted out
    of its document, so "this pattern" becomes the topic name.
    """
    if not topic:
        return question
    return re.sub(
        r"\b(?:this|the)\s+(?:pattern|technique|strategy|approach|method)\b",
        topic,
        question,
        flags=re.I,
    )


def _explicit_questions(text: str) -> list[str]:
    """Questions the author already wrote, which are the best candidates."""
    found: list[str] = []
    for raw in text.split("\n"):
        line = _clean(raw)
        if not line:
            continue
        # "Q: ..." or "**Q:** ..." style prompts.
        q = re.sub(r"^Q[:.]\s*", "", line, flags=re.I) if re.match(r"^Q[:.]", line, flags=re.I) else None
        if q is None and line.endswith("?") and not line.startswith(("#", ">", "|", "-")):
            q = line
        if not q:
            continue
        q = q.strip()
        if MIN_LEN <= len(q) <= MAX_LEN and q.endswith("?"):
            found.append(q)
    return found


def _heading_questions(text: str, topic: str) -> list[str]:
    """Section headings converted into questions about the document's subject."""
    out: list[str] = []
    for raw in re.findall(r"^#{2,6}\s+(.+)$", text, flags=re.MULTILINE):
        heading = _clean(raw)
        key = heading.lower().rstrip(":?.")
        if not heading or key in _SKIP_HEADINGS:
            continue
        template = _HEADING_TEMPLATES.get(key)
        if template:
            out.append(template.format(topic=topic))
        elif re.match(r"^(what|why|how|when|which|where|who)\b", heading, flags=re.I):
            out.append(heading if heading.endswith("?") else heading + "?")
        else:
            out.append(f"Explain {heading[0].lower() + heading[1:]} in {topic}.")
    return out


def _term_questions(text: str, topic: str) -> list[str]:
    """
    Last resort for documents with no questions and no headings: ask about the
    terms that recur most, which are the ones the document is actually about.
    """
    phrases = Counter()
    for match in re.findall(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,}){0,3})\b", text):
        phrase = match.strip()
        if phrase.lower() in _STOPWORDS or phrase.lower() == topic.lower():
            continue
        phrases[phrase] += 1

    if not phrases:
        words = Counter(
            w for w in re.findall(r"\b[a-z]{6,}\b", text.lower()) if w not in _STOPWORDS
        )
        return [f"What do my notes say about {w}?" for w, _ in words.most_common(3)]

    return [
        f"What do my notes say about {phrase}?"
        for phrase, count in phrases.most_common(4)
        if count > 1
    ]


def _candidates_for(doc: dict) -> list[str]:
    """Ordered candidate questions for one catalogued document."""
    source = rag_store.DATA_DIR / (doc.get("path") or "")
    if not source.is_file():
        return []
    try:
        text = documents_agent.extract_text(doc["name"], source.read_bytes())["text"]
    except Exception:
        return []

    topic = _doc_title(text, doc["name"])
    ordered = [_resolve_deictics(q, topic) for q in _explicit_questions(text)]
    ordered += _heading_questions(text, topic)
    if len(ordered) < 2:
        ordered += _term_questions(text, topic)

    seen, unique = set(), []
    for q in ordered:
        key = re.sub(r"[^a-z0-9]", "", q.lower())
        if key and key not in seen:
            seen.add(key)
            unique.append(q)
    return unique


def build_suggestions(
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
    limit: int = 6,
) -> dict:
    """
    Returns {suggestions: [...], scope, documents}. Each suggestion carries the
    question plus the passage retrieval actually returns for it, so the UI can
    show the grounding alongside the prompt it offers.
    """
    limit = max(1, min(int(limit or 6), 12))
    docs = rag_store.list_docs()

    if doc_ids:
        wanted = set(doc_ids)
        docs = [d for d in docs if d["id"] in wanted]
        scope = f"{len(docs)} selected file(s)"
    elif folder:
        folder_path = folder.strip("/")
        docs = [
            d
            for d in docs
            if (d.get("folder") or "") == folder_path
            or (d.get("folder") or "").startswith(folder_path + "/")
        ]
        scope = f"folder {folder_path}"
    else:
        scope = "whole library"

    if not docs:
        return {"suggestions": [], "scope": scope, "documents": 0}

    # Round-robin across documents so a large file cannot crowd out the rest.
    per_doc = [(doc, _candidates_for(doc)) for doc in docs]
    picked: list[tuple[dict, str]] = []
    depth = 0
    while len(picked) < limit:
        added = False
        for doc, candidates in per_doc:
            if depth < len(candidates):
                picked.append((doc, candidates[depth]))
                added = True
                if len(picked) >= limit:
                    break
        if not added:
            break
        depth += 1

    suggestions = []
    for doc, question in picked:
        hits = rag_store.retrieve(question, top_k=1, doc_ids=[doc["id"]])
        top = hits[0] if hits else None
        suggestions.append(
            {
                "question": question,
                "doc_id": doc["id"],
                "filename": doc["name"],
                "folder": doc.get("folder") or "",
                "passage": (top or {}).get("text", ""),
                "score": (top or {}).get("score"),
                "chunk_index": (top or {}).get("chunk_index"),
            }
        )

    return {"suggestions": suggestions, "scope": scope, "documents": len(docs)}


def _scoped_docs(
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
) -> tuple[list[dict], str]:
    docs = rag_store.list_docs()

    if doc_ids:
        wanted = set(doc_ids)
        docs = [d for d in docs if d["id"] in wanted]
        scope = f"{len(docs)} selected file(s)"
    elif folder:
        folder_path = folder.strip("/")
        docs = [
            d
            for d in docs
            if (d.get("folder") or "") == folder_path
            or (d.get("folder") or "").startswith(folder_path + "/")
        ]
        scope = f"folder {folder_path}"
    else:
        scope = "whole library"

    return docs, scope


def _attach_passage(
    question: str,
    docs: list[dict],
    seed: str,
) -> dict:
    ids = [d["id"] for d in docs]
    hits = rag_store.retrieve(question, top_k=3, doc_ids=ids)
    if not hits and seed:
        hits = rag_store.retrieve(seed, top_k=3, doc_ids=ids)
    top = hits[0] if hits else None
    if not top and ids:
        stored = rag_store.list_points(limit=1, doc_ids=ids)
        pt = (stored.get("points") or [None])[0]
        if pt:
            top = {
                "text": pt.get("text") or "",
                "doc_id": pt.get("doc_id"),
                "filename": pt.get("filename"),
                "folder": pt.get("folder") or "",
                "chunk_index": pt.get("chunk_index"),
                "score": None,
            }
    doc = next((d for d in docs if d["id"] == (top or {}).get("doc_id")), docs[0] if docs else None)
    return {
        "question": question,
        "doc_id": (top or {}).get("doc_id") or (doc or {}).get("id"),
        "filename": (top or {}).get("filename") or (doc or {}).get("name", ""),
        "folder": (top or {}).get("folder") or (doc or {}).get("folder") or "",
        "passage": (top or {}).get("text", ""),
        "score": (top or {}).get("score"),
        "chunk_index": (top or {}).get("chunk_index"),
    }


def build_pattern_suggestions(
    pattern: str,
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
    limit: int = 5,
) -> dict:
    """
    Returns five general prompts for the given workflow pattern, each paired
    with a passage retrieved from the scoped library files.
    """
    key = pattern_prompts.normalize_pattern(pattern)
    limit = max(1, min(int(limit or 5), 5))
    docs, scope = _scoped_docs(doc_ids=doc_ids, folder=folder)

    if not docs:
        return {
            "suggestions": [],
            "scope": scope,
            "documents": 0,
            "pattern": key,
            "pattern_label": pattern_prompts.PATTERN_LABELS.get(key, key),
        }

    seed = pattern_prompts.RETRIEVAL_SEEDS.get(key, "")
    questions = pattern_prompts.PATTERN_PROMPTS[key][:limit]
    suggestions = [_attach_passage(q, docs, seed) for q in questions]

    return {
        "suggestions": suggestions,
        "scope": scope,
        "documents": len(docs),
        "pattern": key,
        "pattern_label": pattern_prompts.PATTERN_LABELS.get(key, key),
    }
