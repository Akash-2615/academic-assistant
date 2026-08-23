"""
Pattern 1 - Prompt Chaining, as a LangGraph StateGraph.

A fixed linear graph: each node's output is the next node's input, with
programmatic gate nodes acting as quality checkpoints between LLM calls.

    rag -> summarize -> gate1 -> keypoints -> gate2 -> questions -> final
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..llm import call_llm, get_bus
from ..state import ChainingState
from .common import final_meta, rag_entry


async def summarize(state: ChainingState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="summarize", status="active")
    summary, usage = await call_llm(
        config,
        "You are an academic assistant. Summarize the given academic text in "
        "3-4 concise sentences suitable for a student reviewing before an exam. "
        "Respond with only the summary, no preamble.",
        state["task"],
    )
    await bus.emit(node="summarize", status="done", output=summary, meta={"usage": usage})
    return {"summary": summary}


async def gate1(state: ChainingState, config) -> dict:
    bus = get_bus(config)
    ok = len((state.get("summary") or "").strip()) > 20
    await bus.emit(
        node="gate1", status="done",
        output="length check passed" if ok else "warning: unusually short output",
    )
    return {}


async def keypoints(state: ChainingState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="keypoints", status="active")
    points, usage = await call_llm(
        config,
        "From the following summary, extract the 4-6 most important key points "
        "as a bullet list, one per line starting with '- '. Respond with only "
        "the bullet list, no preamble.",
        state["summary"],
    )
    await bus.emit(node="keypoints", status="done", output=points, meta={"usage": usage})
    return {"key_points": points}


async def gate2(state: ChainingState, config) -> dict:
    bus = get_bus(config)
    ok = bool((state.get("key_points") or "").strip())
    await bus.emit(
        node="gate2", status="done",
        output="non-empty check passed" if ok else "warning: empty output",
    )
    return {}


async def questions(state: ChainingState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="questions", status="active")
    text, usage = await call_llm(
        config,
        "Based on these key points, write 3 exam-style practice questions a "
        "student could use to self-test. Respond with only a numbered list, "
        "no preamble.",
        state["key_points"],
    )
    await bus.emit(node="questions", status="done", output=text, meta={"usage": usage})
    await bus.emit(node="final", status="done", output=text, meta=final_meta(state))
    return {"practice_questions": text, "final": text}


def build():
    graph = StateGraph(ChainingState)
    graph.add_node("rag", rag_entry)
    graph.add_node("summarize", summarize)
    graph.add_node("gate1", gate1)
    graph.add_node("keypoints", keypoints)
    graph.add_node("gate2", gate2)
    graph.add_node("questions", questions)

    graph.add_edge(START, "rag")
    graph.add_edge("rag", "summarize")
    graph.add_edge("summarize", "gate1")
    graph.add_edge("gate1", "keypoints")
    graph.add_edge("keypoints", "gate2")
    graph.add_edge("gate2", "questions")
    graph.add_edge("questions", END)
    return graph.compile()


GRAPH = build()
