"""
Pattern 4 - Parallelization / Voting, as a LangGraph StateGraph.

The same question is answered independently by three *structurally diverse*
prompts - not three copies of one prompt, which would only sample the same
failure mode three times - then aggregated into one higher-confidence answer.
The three attempt nodes have no edges between them, so LangGraph runs them in
a single parallel superstep.

    rag -> attempt_formal | attempt_analogy | attempt_compare -> aggregate -> final
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..llm import call_llm, get_bus
from ..state import VotingState
from .common import final_meta, rag_entry

PERSONAS = [
    ("formal", "Answer the student's question precisely and formally, like a "
               "textbook definition. Keep it to 3-4 sentences."),
    ("analogy", "Answer the student's question by starting with an intuitive "
                "real-world analogy, then briefly connect it to the technical "
                "detail. Keep it to 3-4 sentences."),
    ("compare", "Answer the student's question using a point-by-point "
                "compare/contrast structure. Keep it to 3-4 sentences."),
]


def _make_attempt(key: str, system: str):
    async def attempt(state: VotingState, config) -> dict:
        bus = get_bus(config)
        node = f"attempt_{key}"
        await bus.emit(node=node, status="active")
        text, usage = await call_llm(config, system, state["task"])
        await bus.emit(node=node, status="done", output=text, meta={"usage": usage})
        return {"attempts_out": [{"key": key, "text": text}]}

    return attempt


async def aggregate(state: VotingState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="aggregate", status="active")

    order = [k for k, _ in PERSONAS]
    results = sorted(
        state.get("attempts_out") or [], key=lambda a: order.index(a["key"])
    )
    combined = "\n\n".join(f"Attempt ({a['key']}): {a['text']}" for a in results)
    final, usage = await call_llm(
        config,
        "You are aggregating three independently generated answers to the "
        "same academic question. Note where they agree, flag any "
        "discrepancy, and synthesize one accurate final answer. End with a "
        "one-line note on what you kept or changed and why.",
        f"Question: {state.get('question') or state['task']}\n\n{combined}",
    )
    await bus.emit(node="aggregate", status="done", output=final, meta={"usage": usage})
    await bus.emit(node="final", status="done", output=final, meta=final_meta(state))
    return {"final": final}


def build():
    graph = StateGraph(VotingState)
    graph.add_node("rag", rag_entry)
    for key, system in PERSONAS:
        graph.add_node(f"attempt_{key}", _make_attempt(key, system))
    graph.add_node("aggregate", aggregate)

    graph.add_edge(START, "rag")
    for key, _ in PERSONAS:
        graph.add_edge("rag", f"attempt_{key}")
        graph.add_edge(f"attempt_{key}", "aggregate")
    graph.add_edge("aggregate", END)
    return graph.compile()


GRAPH = build()
