"""
Pattern registry: name -> compiled LangGraph.

Both the six pattern endpoints and the Auto-Route graph resolve patterns
through this one map, so a combo run in Auto-Route executes exactly the same
graph the dedicated tab would.
"""
from __future__ import annotations

from typing import Optional

from ..agents.events import EventBus, PrefixedBus
from ..providers.base import ProviderError
from .patterns import chaining, evaluator, grounded_qa, orchestrator, routing, sectioning, voting

GRAPHS = {
    "grounded_qa": grounded_qa.GRAPH,
    "chaining": chaining.GRAPH,
    "routing": routing.GRAPH,
    "sectioning": sectioning.GRAPH,
    "voting": voting.GRAPH,
    "orchestrator": orchestrator.GRAPH,
    "evaluator": evaluator.GRAPH,
}

# The rulebook names patterns in prose; the API names them by short key. Both
# resolve to the same graph so the decision agent's output is directly runnable.
KEY_BY_RULEBOOK_NAME = {
    "Grounded Q&A": "grounded_qa",
    "Prompt Chaining": "chaining",
    "Routing": "routing",
    "Parallelization - Sectioning": "sectioning",
    "Parallelization - Voting": "voting",
    "Orchestrator-Workers": "orchestrator",
    "Evaluator-Optimizer": "evaluator",
}

LABELS = {
    "grounded_qa": "Grounded Q&A",
    "chaining": "Prompt Chaining",
    "routing": "Routing",
    "sectioning": "Parallelization - Sectioning",
    "voting": "Parallelization - Voting",
    "orchestrator": "Orchestrator-Workers",
    "evaluator": "Evaluator-Optimizer",
}


def resolve_key(pattern: str) -> str:
    if pattern in GRAPHS:
        return pattern
    key = KEY_BY_RULEBOOK_NAME.get(pattern)
    if key:
        return key
    raise ProviderError(
        f"Unknown pattern '{pattern}'. Choose one of: {list(GRAPHS)}"
    )


def get_graph(pattern: str):
    return GRAPHS[resolve_key(pattern)]


def build_config(
    bus,
    chat,
    use_rag: bool = True,
    top_k: int = 5,
    doc_ids: Optional[list[str]] = None,
    folder: Optional[str] = None,
    recursion_limit: int = 80,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> dict:
    """
    Packs the run's non-state dependencies onto the RunnableConfig. Every node
    reads them through the graphs/llm.py helpers, which keeps graph state plain
    data and lets one bus/model pair flow through nested subgraphs.
    """
    model_label = (
        getattr(chat, "model_name", None)
        or getattr(chat, "model", None)
        or (model or "").strip()
        or None
    )
    return {
        "configurable": {
            "bus": bus,
            "chat": chat,
            "provider": provider,
            "model": model_label,
            "rag": {
                "use_rag": use_rag,
                "top_k": top_k,
                "doc_ids": doc_ids,
                "folder": folder,
            },
        },
        "recursion_limit": recursion_limit,
    }


def with_bus(config: dict, bus) -> dict:
    """Same run config, different event bus (used for namespaced phases)."""
    swapped = dict(config)
    configurable = dict(config.get("configurable") or {})
    configurable["bus"] = bus
    swapped["configurable"] = configurable
    return swapped


async def run_pattern(pattern: str, initial: dict, config: dict) -> dict:
    """Runs one pattern graph to completion and returns its final state."""
    return await get_graph(pattern).ainvoke(initial, config=config)


async def run_pattern_phase(
    pattern: str,
    initial: dict,
    config: dict,
    bus: EventBus,
    prefix: str,
    phase_label: str,
) -> str:
    """
    Runs a pattern with its node ids namespaced, for multi-phase combo runs.
    Returns the pattern's final answer.
    """
    sub_bus = PrefixedBus(bus, prefix, phase_label)
    result = await get_graph(pattern).ainvoke(initial, config=with_bus(config, sub_bus))
    return sub_bus.final_output or result.get("final") or ""
