"""
Pattern 3 - Parallelization / Sectioning, as a LangGraph StateGraph.

The work is split into non-overlapping sections that are summarized
concurrently (LangGraph `Send` fans out to one node instance per section),
then a dedicated aggregation node merges them.

When RAG retrieved passages, those passages *are* the sections - each is an
independent slice of source material, which is exactly what this pattern
wants. Without retrieval, the pasted document is split on blank lines.

    rag -> document -{Send fan-out}-> summarize_section xN -> merge -> final
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ..llm import call_llm, get_bus
from ..state import SectioningState
from .common import final_meta, rag_entry

MAX_SECTIONS = 8


async def document(state: SectioningState, config) -> dict:
    """Decide the section boundaries and announce how many there will be."""
    bus = get_bus(config)
    passages = state.get("passages") or []

    if passages:
        sections = [
            f"[from {p.get('filename') or 'document'}]\n{(p.get('text') or '').strip()}"
            for p in passages
            if (p.get("text") or "").strip()
        ]
        origin = "retrieved passages"
    else:
        raw = state.get("question") or ""
        sections = [s.strip() for s in raw.split("\n\n") if s.strip()] or [raw.strip()]
        origin = "document paragraphs"

    sections = sections[:MAX_SECTIONS]
    await bus.emit(
        node="document", status="done",
        output=f"Split into {len(sections)} section(s) from {origin}.",
        meta={"sections": len(sections), "origin": origin},
    )
    return {"sections": sections}


async def summarize_section(payload: dict, config) -> dict:
    """One fan-out branch. `payload` arrives from Send, not from parent state."""
    bus = get_bus(config)
    index = payload["index"]
    node = f"section_{index}"
    await bus.emit(node=node, status="active")
    summary, usage = await call_llm(
        config,
        "Summarize this section of a document in exactly 2 sentences, "
        "preserving key terminology. Respond with only the summary.",
        payload["text"],
    )
    await bus.emit(node=node, status="done", output=summary, meta={"usage": usage})
    return {"section_summaries": [{"index": index, "summary": summary}]}


def fan_out(state: SectioningState):
    """Genuine concurrency: LangGraph runs every Send in the same superstep."""
    return [
        Send("summarize_section", {"index": i, "text": text})
        for i, text in enumerate(state.get("sections") or [])
    ]


async def merge(state: SectioningState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="merge", status="active")
    ordered = sorted(state.get("section_summaries") or [], key=lambda s: s["index"])
    combined = "\n".join(
        f"Section {s['index'] + 1}: {s['summary']}" for s in ordered
    )
    merged, usage = await call_llm(
        config,
        "You are merging independently produced section summaries into one "
        "coherent overview of the full document. Resolve redundancy, keep "
        "terminology consistent, and write a single flowing summary. "
        "Respond with only the merged summary.",
        combined,
    )
    await bus.emit(node="merge", status="done", output=merged, meta={"usage": usage})
    await bus.emit(node="final", status="done", output=merged, meta=final_meta(state))
    return {"final": merged}


def build():
    graph = StateGraph(SectioningState)
    graph.add_node("rag", rag_entry)
    graph.add_node("document", document)
    graph.add_node("summarize_section", summarize_section)
    graph.add_node("merge", merge)

    graph.add_edge(START, "rag")
    graph.add_edge("rag", "document")
    graph.add_conditional_edges("document", fan_out, ["summarize_section"])
    graph.add_edge("summarize_section", "merge")
    graph.add_edge("merge", END)
    return graph.compile()


GRAPH = build()
