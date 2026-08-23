"""
Pattern 6 - Evaluator-Optimizer, as a LangGraph StateGraph.

A generator node produces an attempt; an independent evaluator node - a
deliberately distinct system prompt, per the lecture's warning about
"evaluator collapse" when the same voice grades its own work - scores it
against explicit criteria and returns actionable feedback, which is fed back
into the generator. A conditional edge closes the loop.

All three loop-termination mechanisms from the lecture are implemented:
criteria met, score plateau (convergence), and a hard max-iteration stop.

    rag -> generate <-> evaluate -{criteria met | converged | max iters}-> final
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..llm import call_llm, get_bus, parse_json
from ..state import EvaluatorState
from .common import final_meta, rag_entry

MAX_ITERATIONS = 3
PASS_THRESHOLD = 8

EVAL_SYSTEM = (
    "You are an independent evaluator, separate from the generator. Score the "
    "answer against these explicit criteria: (1) factual accuracy, (2) "
    "completeness and clarity for a student audience, (3) appropriate depth "
    "for the request. Respond ONLY with valid JSON, no markdown fences, no "
    'preamble, in exactly this shape: {"score": <integer 0-10>, "pass": '
    '<true only if score >= 8>, "feedback": "specific, actionable feedback '
    'for revision"}.'
)

FIRST_PASS_SYSTEM = (
    "You are an academic content generator. Produce a clear, accurate, "
    "well-structured answer to the student's request."
)

REVISION_SYSTEM = (
    "You are an academic content generator revising a previous attempt based "
    "on evaluator feedback. Address every point in the feedback directly "
    "while keeping what already worked."
)


async def generate(state: EvaluatorState, config) -> dict:
    bus = get_bus(config)
    iteration = int(state.get("iteration") or 0) + 1
    node = f"generate_{iteration}"
    await bus.emit(node=node, status="active")

    previous = state.get("attempt")
    if not previous:
        system, prompt = FIRST_PASS_SYSTEM, state["task"]
    else:
        system = REVISION_SYSTEM
        prompt = (
            f"Original request: {state['task']}\n\n"
            f"Previous attempt:\n{previous}\n\n"
            f"Evaluator feedback:\n{state.get('feedback') or ''}\n\n"
            "Produce a revised, improved answer."
        )

    attempt, usage = await call_llm(config, system, prompt)
    await bus.emit(node=node, status="done", output=attempt, meta={"usage": usage})
    return {"attempt": attempt, "iteration": iteration}


async def evaluate(state: EvaluatorState, config) -> dict:
    bus = get_bus(config)
    iteration = int(state.get("iteration") or 1)
    node = f"evaluate_{iteration}"
    await bus.emit(node=node, status="active")

    raw, usage = await call_llm(
        config,
        EVAL_SYSTEM,
        f"Request: {state['task']}\n\nAnswer to evaluate:\n{state['attempt']}",
    )
    try:
        verdict = parse_json(raw)
        score = int(verdict.get("score", 0))
        passed = bool(verdict.get("pass", score >= PASS_THRESHOLD))
        feedback = verdict.get("feedback", "")
    except Exception:
        score, passed, feedback = 0, False, "Evaluator response could not be parsed as JSON."

    await bus.emit(
        node=node, status="done", output=feedback or "(no feedback)",
        meta={"score": score, "pass": passed, "iteration": iteration, "usage": usage},
    )
    return {"feedback": feedback, "scores": [score], "passed": passed}


async def finalize(state: EvaluatorState, config) -> dict:
    bus = get_bus(config)
    scores = list(state.get("scores") or [])
    await bus.emit(
        node="final", status="done", output=state.get("attempt") or "",
        meta=final_meta(
            state,
            {
                "iterations": state.get("iteration"),
                "scores": scores,
                "terminated": state.get("terminated") or "max iterations reached",
            },
        ),
    )
    return {"final": state.get("attempt") or ""}


async def check_termination(state: EvaluatorState, config) -> dict:
    """
    Records *why* the loop is about to stop (or continue). Kept separate from
    the routing function so the reason lands in state and can be reported.
    """
    scores = list(state.get("scores") or [])
    iteration = int(state.get("iteration") or 0)

    if state.get("passed"):
        return {"terminated": "criteria met"}
    if len(scores) >= 2 and scores[-1] == scores[-2]:
        return {"terminated": "converged (no further improvement)"}
    if iteration >= MAX_ITERATIONS:
        return {"terminated": "max iterations reached"}
    return {"terminated": ""}


def _loop_or_finish(state: EvaluatorState) -> str:
    return "finalize" if state.get("terminated") else "generate"


def build():
    graph = StateGraph(EvaluatorState)
    graph.add_node("rag", rag_entry)
    graph.add_node("generate", generate)
    graph.add_node("evaluate", evaluate)
    graph.add_node("check_termination", check_termination)
    graph.add_node("finalize", finalize)

    graph.add_edge(START, "rag")
    graph.add_edge("rag", "generate")
    graph.add_edge("generate", "evaluate")
    graph.add_edge("evaluate", "check_termination")
    graph.add_conditional_edges(
        "check_termination", _loop_or_finish, ["generate", "finalize"]
    )
    graph.add_edge("finalize", END)
    # The generate/evaluate cycle can run at most MAX_ITERATIONS times; the
    # recursion limit is a safety net in case a condition is ever mis-set.
    return graph.compile()


GRAPH = build()
