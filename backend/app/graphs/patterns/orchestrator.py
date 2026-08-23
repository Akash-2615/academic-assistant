"""
Pattern 5 - Orchestrator-Workers, as a LangGraph StateGraph.

What separates this from Sectioning is that the *number and shape of the
subtasks are decided at runtime* by the orchestrator, not fixed by the graph.
The plan is capped at 5 subtasks as a guard against orchestrator over-planning,
and the fan-out is built with `Send` once the plan exists.

    rag -> orchestrator -{Send fan-out}-> worker xN -> synthesis -> final
                        \\-> plan unparseable -> final (error)
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ..llm import call_llm, get_bus, parse_json
from ..state import OrchestratorState
from .common import final_meta, rag_entry

MAX_SUBTASKS = 5


PLAN_SYSTEM = (
    "You are an orchestrator planning subtasks for an academic assistant. "
    "Given the student's complex request, decompose it into 2-5 concrete, "
    "independent worker subtasks. Respond ONLY with valid JSON, no "
    "markdown fences, no preamble, in exactly this shape: "
    '{"subtasks":[{"title":"short title","instruction":"detailed '
    'instruction for a worker LLM to complete this subtask"}]}'
)


async def orchestrator(state: OrchestratorState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="orchestrator", status="active")
    usage = None
    subtasks = []

    for attempt in range(2):
        system = PLAN_SYSTEM
        if attempt:
            system += (
                " Your previous answer was not valid JSON. "
                "Do NOT call any tools. Output ONLY the JSON object."
            )
        raw, usage = await call_llm(config, system, state["task"])
        try:
            plan = parse_json(raw)
            subtasks = [s for s in list(plan.get("subtasks") or []) if s.get("instruction")]
            subtasks = subtasks[:MAX_SUBTASKS]
            if subtasks:
                break
        except Exception:
            subtasks = []

    if not subtasks:
        await bus.emit(
            node="orchestrator", status="error",
            output="Could not parse a subtask plan from the model's response.",
            meta={"usage": usage},
        )
        return {"subtasks": []}

    await bus.emit(
        node="orchestrator", status="done",
        output=f"Planned {len(subtasks)} subtasks at runtime",
        meta={"subtasks": subtasks, "usage": usage},
    )
    return {"subtasks": subtasks}


async def worker(payload: dict, config) -> dict:
    bus = get_bus(config)
    index = payload["index"]
    title = payload["title"]
    node = f"worker_{index}"
    await bus.emit(node=node, status="active", meta={"title": title})
    result, usage = await call_llm(
        config,
        "You are a specialized worker completing exactly one subtask for "
        "an academic assistant. Be thorough but concise.",
        payload["instruction"],
    )
    await bus.emit(
        node=node, status="done", output=result, meta={"title": title, "usage": usage}
    )
    return {"worker_results": [{"index": index, "title": title, "text": result}]}


async def plan_failed(state: OrchestratorState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="final", status="error", output="Orchestration failed.")
    return {"final": ""}


async def synthesis(state: OrchestratorState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="synthesis", status="active")
    ordered = sorted(state.get("worker_results") or [], key=lambda w: w["index"])
    combined = "\n\n".join(f"## {w['title']}\n{w['text']}" for w in ordered)
    text, usage = await call_llm(
        config,
        "You are the orchestrator synthesizing the workers' completed results "
        "into one cohesive final response for the student, organized with "
        "clear headings matching each subtask.",
        combined,
    )
    await bus.emit(node="synthesis", status="done", output=text, meta={"usage": usage})
    await bus.emit(node="final", status="done", output=text, meta=final_meta(state))
    return {"final": text}


def dispatch_workers(state: OrchestratorState):
    subtasks = state.get("subtasks") or []
    if not subtasks:
        return "plan_failed"
    return [
        Send(
            "worker",
            {
                "index": i,
                "title": s.get("title") or f"Subtask {i + 1}",
                "instruction": s.get("instruction") or "",
            },
        )
        for i, s in enumerate(subtasks)
    ]


def build():
    graph = StateGraph(OrchestratorState)
    graph.add_node("rag", rag_entry)
    graph.add_node("orchestrator", orchestrator)
    graph.add_node("worker", worker)
    graph.add_node("synthesis", synthesis)
    graph.add_node("plan_failed", plan_failed)

    graph.add_edge(START, "rag")
    graph.add_edge("rag", "orchestrator")
    graph.add_conditional_edges(
        "orchestrator", dispatch_workers, ["worker", "plan_failed"]
    )
    graph.add_edge("worker", "synthesis")
    graph.add_edge("synthesis", END)
    graph.add_edge("plan_failed", END)
    return graph.compile()


GRAPH = build()
