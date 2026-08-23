"""
Pattern 2 - Routing, as a LangGraph StateGraph.

A classifier node writes the category into state, and a conditional edge sends
the run down exactly one specialist branch. An unrecognised classification
escalates to General rather than being forced into a possibly-wrong bucket,
and the raw classifier response is surfaced separately from the assigned
category - the lecture's mitigation for "confident misrouting" is to log every
routing decision and evaluate it independently of handler quality.

    rag -> classifier -{conditional}-> route_Programming | route_Networking
                                       | route_AI | route_General -> final
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..llm import call_llm, get_bus
from ..state import RoutingState
from .common import final_meta, rag_entry

ROUTES = {
    "Programming": (
        "You are a programming tutor. Answer precisely, with a short code "
        "example if it helps illustrate the fix or concept."
    ),
    "Networking": (
        "You are a computer networks tutor specializing in protocols, the "
        "OSI/TCP-IP model, routing, and network troubleshooting."
    ),
    "AI": (
        "You are an AI/ML tutor specializing in machine learning, deep "
        "learning, and NLP concepts. Explain with intuition first, then "
        "precision."
    ),
    "General": (
        "You are a general academic advisor helping with study skills, "
        "course planning, and questions outside a specific technical domain."
    ),
}


async def classifier(state: RoutingState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="classifier", status="active")
    raw, usage = await call_llm(
        config,
        "Classify the student's query into exactly one category: "
        "Programming, Networking, AI, or General. Respond with only the "
        "single category word, nothing else.",
        state["task"],
    )
    cleaned = "".join(ch for ch in raw if ch.isalpha())
    matched = next((k for k in ROUTES if k.lower() == cleaned.lower()), None)
    category = matched or "General"
    escalated = matched is None

    await bus.emit(
        node="classifier", status="done",
        output=f"Classified as: {category}"
        + (" (escalated - low confidence)" if escalated else ""),
        meta={
            "category": category,
            "escalated": escalated,
            "raw_response": (raw or "").strip(),
            "usage": usage,
        },
    )
    return {"category": category, "escalated": escalated, "raw_classification": raw}


def _make_specialist(category: str):
    async def specialist(state: RoutingState, config) -> dict:
        bus = get_bus(config)
        node = f"route_{category}"
        await bus.emit(node=node, status="active")
        answer, usage = await call_llm(config, ROUTES[category], state["task"])
        await bus.emit(node=node, status="done", output=answer, meta={"usage": usage})
        await bus.emit(
            node="final", status="done", output=answer,
            meta=final_meta(state, {"category": category}),
        )
        return {"final": answer}

    return specialist


def _pick_route(state: RoutingState) -> str:
    return f"route_{state.get('category') or 'General'}"


def build():
    graph = StateGraph(RoutingState)
    graph.add_node("rag", rag_entry)
    graph.add_node("classifier", classifier)
    for category in ROUTES:
        graph.add_node(f"route_{category}", _make_specialist(category))

    graph.add_edge(START, "rag")
    graph.add_edge("rag", "classifier")
    graph.add_conditional_edges(
        "classifier", _pick_route, [f"route_{c}" for c in ROUTES]
    )
    for category in ROUTES:
        graph.add_edge(f"route_{category}", END)
    return graph.compile()


GRAPH = build()
