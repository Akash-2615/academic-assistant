"""
Agentic RAG subgraph.

Unlike plain RAG (embed the question, stuff the top-k chunks in), this graph
lets the agent make decisions about its own retrieval:

    decide_retrieval -> rewrite_query -> retrieve -> grade_documents
                                             ^            |
                                             |            v
                                        (one retry)   relevant?
                                                       /     \\
                                            build_context   fallback_general

- decide_retrieval  skips retrieval when the library is empty or RAG is off
- rewrite_query     turns conversational phrasing into a retrieval query
- retrieve          vector search, optionally scoped to files/folders
- grade_documents   an LLM judges each chunk's relevance and drops the noise
- one bounded retry re-writes the query if nothing survived grading
- build_context     grounds the answer in the surviving passages
- fallback_general  answers from general knowledge, explicitly saying so

Every node emits `rag_*` events so the UI can watch the loop.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..agents import rag_store
from ..agents.grounding import compose_rag_task
from .llm import call_llm, ctx, get_bus, parse_json
from .state import RagState

MAX_ATTEMPTS = 2  # initial pass + one rewrite retry

REWRITE_SYSTEM = (
    "You turn a student's request into a short search query for a vector "
    "database of their course documents. Strip conversational filler and "
    "instructions about formatting; keep the topic words, key terms, and "
    "named entities that would appear in the source material. Respond with "
    "ONLY the query text, no quotes and no preamble."
)

RETRY_REWRITE_SYSTEM = (
    "A vector search using your previous query returned nothing relevant. "
    "Write a DIFFERENT, broader search query for the same underlying request - "
    "drop narrow qualifiers, use more general topic terms and likely synonyms. "
    "Respond with ONLY the query text, no quotes and no preamble."
)

GRADE_SYSTEM = (
    "You are a strict relevance grader for a retrieval system. For each "
    "numbered passage, decide whether it contains information that helps "
    "answer the student's request. Judge only relevance, not writing quality. "
    'Respond ONLY with valid JSON in exactly this shape: {"relevant": [1, 3]} '
    "listing the numbers of the passages that are relevant. Use an empty list "
    "if none of them are."
)


def _rag_options(config) -> dict:
    options = ctx(config).get("rag") or {}
    return {
        "use_rag": bool(options.get("use_rag", True)),
        "top_k": max(1, min(int(options.get("top_k") or 5), 12)),
        "doc_ids": options.get("doc_ids") or None,
        "folder": options.get("folder") or None,
    }


async def decide_retrieval(state: RagState, config) -> dict:
    """Is retrieval worth doing at all?"""
    bus = get_bus(config)
    options = _rag_options(config)
    library_empty = rag_store.is_empty()

    if not options["use_rag"] or library_empty:
        reason = (
            "RAG disabled for this run — answering from general knowledge."
            if not options["use_rag"]
            else "Document library is empty — answering from general knowledge."
        )
        await bus.emit(
            node="rag_decide", status="done", output=reason, phase="rag",
            meta={"retrieve": False, "library_empty": library_empty},
        )
        return {"skipped": True, "documents": [], "attempts": 0}

    await bus.emit(
        node="rag_decide", status="done",
        output="Library has documents — retrieving relevant passages.",
        phase="rag", meta={"retrieve": True},
    )
    return {"skipped": False, "documents": [], "attempts": 0}


async def rewrite_query(state: RagState, config) -> dict:
    """Turn the request into a search query; broaden it on the retry pass."""
    bus = get_bus(config)
    attempts = int(state.get("attempts") or 0)
    is_retry = attempts > 0
    node = "rag_rewrite_retry" if is_retry else "rag_rewrite"

    await bus.emit(node=node, status="active", phase="rag")
    user = state["question"] if not is_retry else (
        f"Original request:\n{state['question']}\n\n"
        f"Previous query that failed:\n{state.get('query', '')}"
    )
    query, usage = await call_llm(
        config, RETRY_REWRITE_SYSTEM if is_retry else REWRITE_SYSTEM, user
    )
    query = (query or "").strip().strip('"') or state["question"]
    await bus.emit(
        node=node, status="done", output=query, phase="rag",
        meta={"usage": usage, "retry": is_retry},
    )
    return {"query": query, "attempts": attempts + 1}


async def retrieve(state: RagState, config) -> dict:
    bus = get_bus(config)
    options = _rag_options(config)
    await bus.emit(node="rag_retrieve", status="active", phase="rag")

    docs = rag_store.retrieve(
        state.get("query") or state["question"],
        top_k=options["top_k"],
        doc_ids=options["doc_ids"],
        folder=options["folder"],
    )
    await bus.emit(
        node="rag_retrieve", status="done",
        output=f"Retrieved {len(docs)} candidate passage(s) from Qdrant.",
        phase="rag", meta={"candidates": len(docs), "hits": docs},
    )
    return {"documents": docs}


async def grade_documents(state: RagState, config) -> dict:
    """Drop retrieved chunks that don't actually help answer the question."""
    bus = get_bus(config)
    docs = list(state.get("documents") or [])
    if not docs:
        await bus.emit(
            node="rag_grade", status="done", output="Nothing retrieved to grade.",
            phase="rag", meta={"kept": 0, "graded": 0},
        )
        return {"documents": []}

    await bus.emit(node="rag_grade", status="active", phase="rag")
    listing = "\n\n".join(
        f"Passage {i + 1} (from {d.get('filename')}):\n{(d.get('text') or '')[:1200]}"
        for i, d in enumerate(docs)
    )
    raw, usage = await call_llm(
        config, GRADE_SYSTEM, f"Student request:\n{state['question']}\n\n{listing}"
    )

    try:
        verdict = parse_json(raw)
        wanted = {int(n) for n in (verdict.get("relevant") or [])}
        kept = [d for i, d in enumerate(docs, start=1) if i in wanted]
    except Exception:
        # An unparseable grader shouldn't throw away good retrieval - keep the
        # vector store's own ranking rather than falling back to no context.
        kept = docs
        await bus.emit(
            node="rag_grade", status="done",
            output=f"Grader response unparseable — keeping all {len(docs)} passage(s) by vector rank.",
            phase="rag", meta={"kept": len(kept), "graded": len(docs), "usage": usage},
        )
        return {"documents": kept}

    await bus.emit(
        node="rag_grade", status="done",
        output=f"Kept {len(kept)} of {len(docs)} passage(s) as relevant.",
        phase="rag", meta={"kept": len(kept), "graded": len(docs), "usage": usage},
    )
    return {"documents": kept}


async def build_context(state: RagState, config) -> dict:
    bus = get_bus(config)
    docs = list(state.get("documents") or [])
    task, mode = compose_rag_task(state["question"], docs)
    await bus.emit(
        node="rag_ground", status="done",
        output=f"Grounded on {len(docs)} passage(s) from the library.",
        phase="rag", meta={"mode": mode, "passages": len(docs), "hits": docs},
    )
    return {"task": task, "mode": mode}


async def fallback_general(state: RagState, config) -> dict:
    bus = get_bus(config)
    task, mode = compose_rag_task(state["question"], [])
    reason = (
        "Retrieval skipped — answering from general knowledge."
        if state.get("skipped")
        else "No relevant passages survived grading — answering from general knowledge."
    )
    await bus.emit(
        node="rag_ground", status="done", output=reason, phase="rag",
        meta={"mode": mode, "passages": 0},
    )
    return {"task": task, "mode": mode}


def _after_decide(state: RagState) -> str:
    return "fallback_general" if state.get("skipped") else "rewrite_query"


def _after_grade(state: RagState) -> str:
    """Relevant docs -> ground. Nothing left -> one bounded retry, else fall back."""
    if state.get("documents"):
        return "build_context"
    if int(state.get("attempts") or 0) < MAX_ATTEMPTS:
        return "rewrite_query"
    return "fallback_general"


def build_rag_graph():
    graph = StateGraph(RagState)
    graph.add_node("decide_retrieval", decide_retrieval)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("retrieve", retrieve)
    graph.add_node("grade_documents", grade_documents)
    graph.add_node("build_context", build_context)
    graph.add_node("fallback_general", fallback_general)

    graph.add_edge(START, "decide_retrieval")
    graph.add_conditional_edges(
        "decide_retrieval", _after_decide, ["rewrite_query", "fallback_general"]
    )
    graph.add_edge("rewrite_query", "retrieve")
    graph.add_edge("retrieve", "grade_documents")
    graph.add_conditional_edges(
        "grade_documents", _after_grade,
        ["rewrite_query", "build_context", "fallback_general"],
    )
    graph.add_edge("build_context", END)
    graph.add_edge("fallback_general", END)
    return graph.compile()


RAG_GRAPH = build_rag_graph()


async def run_rag(question: str, config) -> dict:
    """
    Convenience wrapper used by every pattern graph: returns
    {task, mode, passages} for a question.
    """
    result = await RAG_GRAPH.ainvoke({"question": question}, config=config)
    return {
        "task": result.get("task") or question,
        "mode": result.get("mode") or "general",
        "passages": list(result.get("documents") or []),
    }
