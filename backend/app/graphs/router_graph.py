"""
The one-shot Auto-Route graph.

This is the landing experience: one prompt, one button, and the graph does the
rest - decide which pattern the task needs, ground it with agentic RAG, run
that pattern, and run a second pattern on the first one's output when a combo
rule fires.

    decide -> rag -> phase1 -{combo rule fired?}-> phase2 -> finish
                                                \\------------> finish

`decide` applies the written rulebook (agents/rulebook.py) twice over: injected
into the classifier's system prompt, and re-executed in pure Python as the
fallback if the model's JSON is unusable. Retrieval happens once here and the
grounded task is handed down, so the pattern graphs don't retrieve again.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..agents import decision
from . import dispatch
from .llm import get_bus
from .rag import run_rag
from .state import RouterState


async def decide(state: RouterState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="decide", status="active", phase="decision")

    result = await decision.classify(state["question"], config)
    primary = result.get("primary_pattern")
    combo = result.get("combo_pattern")

    fired = ", ".join(result.get("rules_fired") or []) or "none"
    summary = (
        f"{primary}"
        + (f" -> {combo}" if combo else "")
        + f"  ·  rules fired: {fired}"
        + f"  ·  decided by: {result.get('decided_by')}"
    )
    await bus.emit(
        node="decide", status="done", output=summary, phase="decision",
        meta={"decision": result, "usage": result.get("usage")},
    )
    return {
        "decision": result,
        "primary_pattern": primary,
        "combo_pattern": combo,
    }


async def rag(state: RouterState, config) -> dict:
    """Retrieval runs once, at the router, and is shared by both phases."""
    result = await run_rag(state["question"], config)
    return {
        "task": result["task"],
        "mode": result["mode"],
        "passages": result["passages"],
    }


async def phase1(state: RouterState, config) -> dict:
    bus = get_bus(config)
    pattern = state["primary_pattern"]
    output = await dispatch.run_pattern_phase(
        pattern,
        {
            "question": state["question"],
            "task": state["task"],
            "mode": state.get("mode"),
            "passages": state.get("passages") or [],
        },
        config,
        bus,
        "p1_",
        pattern,
    )
    return {"phase1_output": output}


async def phase2(state: RouterState, config) -> dict:
    """
    The combo hop. The second pattern's input is the first pattern's answer,
    already grounded, so it re-uses the same passages rather than retrieving.
    """
    bus = get_bus(config)
    pattern = state["combo_pattern"]
    output = await dispatch.run_pattern_phase(
        pattern,
        {
            "question": state["question"],
            "task": state["phase1_output"],
            "mode": state.get("mode"),
            "passages": state.get("passages") or [],
        },
        config,
        bus,
        "p2_",
        pattern,
    )
    return {"final": output}


async def finish(state: RouterState, config) -> dict:
    bus = get_bus(config)
    final = state.get("final") or state.get("phase1_output") or ""
    await bus.emit(
        node="combo_final", status="done", output=final, phase="result",
        meta={
            "mode": state.get("mode") or "general",
            "passages": len(state.get("passages") or []),
            "hits": state.get("passages") or [],
            "primary_pattern": state.get("primary_pattern"),
            "combo_pattern": state.get("combo_pattern"),
        },
    )
    return {"final": final}


def _needs_combo(state: RouterState) -> str:
    if state.get("combo_pattern") and state.get("phase1_output"):
        return "phase2"
    return "finish"


def _needs_decision(state: RouterState) -> str:
    """A caller-supplied pattern override skips the classifier call entirely."""
    return "rag" if state.get("primary_pattern") else "decide"


def build():
    graph = StateGraph(RouterState)
    graph.add_node("decide", decide)
    graph.add_node("rag", rag)
    graph.add_node("phase1", phase1)
    graph.add_node("phase2", phase2)
    graph.add_node("finish", finish)

    graph.add_conditional_edges(START, _needs_decision, ["decide", "rag"])
    graph.add_edge("decide", "rag")
    graph.add_edge("rag", "phase1")
    graph.add_conditional_edges("phase1", _needs_combo, ["phase2", "finish"])
    graph.add_edge("phase2", "finish")
    graph.add_edge("finish", END)
    return graph.compile()


GRAPH = build()
