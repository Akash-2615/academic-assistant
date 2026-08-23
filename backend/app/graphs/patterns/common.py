"""
The RAG entry node shared by all six pattern graphs.

Every pattern graph begins here, so agentic retrieval is fused into the whole
system rather than bolted onto one tab: the pattern's first LLM call always
receives a grounded task when the library has relevant material, and a
plainly-labelled general-knowledge task when it doesn't.
"""
from __future__ import annotations

from ..rag import run_rag
from ..state import BaseState


async def rag_entry(state: BaseState, config) -> dict:
    # An outer graph (Auto-Route, or a combo's second phase) may have already
    # grounded the task; retrieving again would duplicate work and events.
    if state.get("task"):
        return {}

    result = await run_rag(state["question"], config)
    return {
        "task": result["task"],
        "mode": result["mode"],
        "passages": result["passages"],
    }


def final_meta(state: BaseState, extra: dict | None = None) -> dict:
    """Meta attached to a pattern's `final` event: source mode plus citations."""
    meta = {
        "mode": state.get("mode") or "general",
        "passages": len(state.get("passages") or []),
        "hits": state.get("passages") or [],
    }
    if extra:
        meta.update(extra)
    return meta
