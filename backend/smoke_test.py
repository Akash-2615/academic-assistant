"""
Offline smoke test for the LangGraph agentic-RAG stack.

Runs the real graphs against a stub chat model and an isolated temporary
vector store, so it needs no API key and never touches the user's library.

What it asserts:
  1. ingest -> retrieve round-trips through Qdrant + FastEmbed, and the stored
     vectors are inspectable
  2. every pattern graph (including Grounded Q&A) runs to a `final` event
  3. the agentic-RAG retry path fires when the first retrieval grades as
     irrelevant, and the run then falls back to general knowledge
  4. RAG is skipped entirely when the library is empty
  5. Auto-Route runs decide -> rag -> pattern in one shot, including a combo

Usage:  python smoke_test.py
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

# Point the store at a throwaway directory before anything imports it.
TMP = Path(tempfile.mkdtemp(prefix="aa-smoke-"))

from app.agents import rag_store  # noqa: E402
from app.agents import rulebook  # noqa: E402

rag_store.DATA_DIR = TMP
rag_store.LIBRARY_DIR = TMP / "library"
rag_store.QDRANT_DIR = TMP / "qdrant"
rag_store.CATALOG_PATH = TMP / "catalog.json"
rag_store.get_client.cache_clear()
rag_store.get_vectorstore.cache_clear()

from app.agents.events import EventBus  # noqa: E402
from app.graphs import dispatch, router_graph  # noqa: E402

NOTES = (
    b"Backpropagation computes the gradient of the loss with respect to every "
    b"weight by applying the chain rule backwards through the network. "
    b"Gradient descent then nudges each weight in the direction that lowers "
    b"the loss.\n\n"
    b"The OSI model has seven layers. TCP sits at the transport layer and "
    b"provides reliable, ordered, error-checked delivery of a byte stream."
)

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"
failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  {PASS if ok else FAIL}  {label}{'  — ' + detail if detail else ''}")
    if not ok:
        failures.append(label)


class ScriptedModel(GenericFakeChatModel):
    """
    A chat model whose reply is chosen by matching the incoming system prompt,
    so each node in the graph gets a plausible answer without a real API call.
    """

    def _call_text(self, messages) -> str:
        system = str(messages[0].content) if messages else ""
        for needle, reply in self.script:
            if needle in system:
                return reply
        return self.default

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        from langchain_core.outputs import ChatGeneration, ChatResult

        message = AIMessage(
            content=self._call_text(messages),
            usage_metadata={"input_tokens": 11, "output_tokens": 7, "total_tokens": 18},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def make_model(*, grade_relevant: bool, script: list[tuple[str, str]] | None = None):
    base = [
        ("search query for a vector database", "backpropagation gradients"),
        ("DIFFERENT, broader search query", "neural network training"),
        (
            "strict relevance grader",
            json.dumps({"relevant": [1] if grade_relevant else []}),
        ),
        (
            "orchestrator planning subtasks",
            json.dumps(
                {
                    "subtasks": [
                        {"title": "Explain", "instruction": "Explain backprop."},
                        {"title": "Example", "instruction": "Give an example."},
                    ]
                }
            ),
        ),
        (
            "independent evaluator",
            json.dumps({"score": 9, "pass": True, "feedback": "Good."}),
        ),
        ("Classify the student's query", "AI"),
        (
            "systems-design assistant",
            json.dumps(
                {
                    "q1_predictable_structure": True,
                    "q1b_explicit_criteria": False,
                    "q2_categorically_distinct": False,
                    "q3_single_pass_sufficient": True,
                    "q3b_diverse_or_chunks": None,
                    "primary_pattern": "Prompt Chaining",
                    "combo_pattern": "Evaluator-Optimizer",
                    "combo_reasoning": "Draft then refine against criteria.",
                    "rules_fired": ["R6", "C2"],
                    "reasoning": "Predictable ordered task with stated criteria.",
                }
            ),
        ),
    ]
    model = ScriptedModel(messages=iter([]))
    object.__setattr__(model, "script", (script or []) + base)
    object.__setattr__(model, "default", "A clear academic answer about backpropagation.")
    return model


async def collect(coro_factory, bus: EventBus) -> list[dict]:
    """Runs a graph and drains its event bus into a list."""
    events: list[dict] = []

    async def drain():
        while True:
            event = await bus.queue.get()
            if event is None:
                break
            events.append(event)

    drainer = asyncio.create_task(drain())
    try:
        await coro_factory()
    finally:
        await bus.close()
    await drainer
    return events


def nodes_of(events: list[dict]) -> list[str]:
    return [e.get("node") for e in events]


def passes_of(events: list[dict], node: str) -> int:
    """How many times a node completed (nodes emit `active` then `done`)."""
    return sum(1 for e in events if e.get("node") == node and e.get("status") == "done")


async def main() -> int:
    print("\n1. Vector store round-trip")
    entry = rag_store.ingest_bytes("ml-notes.txt", NOTES, folder="Semester 5/AI")
    check("ingest produced chunks", entry["chunks"] > 0, f"{entry['chunks']} chunk(s)")
    hits = rag_store.retrieve("how does backpropagation compute gradients", top_k=3)
    check("retrieve returned passages", bool(hits), f"{len(hits)} hit(s)")
    check(
        "folder scoping works",
        bool(rag_store.retrieve("transport layer", top_k=3, folder="Semester 5")),
    )
    check("tree exposes the folder", "Semester 5" in rag_store.build_tree()["tree"]["children"])

    info = rag_store.collection_info()
    check(
        "collection reports its config",
        info.get("points", 0) > 0 and info.get("dimensions") == 384,
        f"{info.get('engine')} · {info.get('points')} pts · {info.get('dimensions')}d · {info.get('distance')}",
    )
    stored = rag_store.list_points(limit=10)
    check(
        "stored vectors are inspectable",
        bool(stored["points"]) and len(stored["points"][0]["vector_preview"]) > 0,
        f"{stored['count']} point(s)",
    )

    print("\n2. All pattern graphs reach a final answer")
    for pattern in dispatch.GRAPHS:
        bus = EventBus()
        config = dispatch.build_config(bus, make_model(grade_relevant=True), top_k=2)
        events = await collect(
            lambda: dispatch.run_pattern(
                pattern, {"question": "Explain backpropagation for my exam."}, config
            ),
            bus,
        )
        final = next(
            (e for e in events if e["node"] == "final" and e.get("status") == "done"), None
        )
        check(
            f"{pattern} produced a grounded final answer",
            final is not None and bool(final.get("output")),
            f"{len(events)} events, mode={(final or {}).get('meta', {}).get('mode')}",
        )

    print("\n3. Agentic RAG retry then general-knowledge fallback")
    bus = EventBus()
    config = dispatch.build_config(bus, make_model(grade_relevant=False), top_k=2)
    events = await collect(
        lambda: dispatch.run_pattern(
            "chaining", {"question": "Explain backpropagation."}, config
        ),
        bus,
    )
    names = nodes_of(events)
    check("first query was rewritten", "rag_rewrite" in names)
    check("retry rewrite fired after weak grading", "rag_rewrite_retry" in names)
    check(
        "retrieve ran twice",
        passes_of(events, "rag_retrieve") == 2,
        f"{passes_of(events, 'rag_retrieve')} pass(es)",
    )
    ground = next((e for e in events if e["node"] == "rag_ground"), None)
    check(
        "fell back to general knowledge",
        (ground or {}).get("meta", {}).get("mode") == "general",
    )

    print("\n4. Retrieval is skipped when RAG is switched off")
    bus = EventBus()
    config = dispatch.build_config(bus, make_model(grade_relevant=True), use_rag=False)
    events = await collect(
        lambda: dispatch.run_pattern("voting", {"question": "What is TCP?"}, config), bus
    )
    names = nodes_of(events)
    check("no retrieval happened", "rag_retrieve" not in names)
    check("decision node explained the skip", "rag_decide" in names)

    print("\n5. One-shot Auto-Route, including the combo hop")
    bus = EventBus()
    config = dispatch.build_config(bus, make_model(grade_relevant=True), top_k=2)
    events = await collect(
        lambda: router_graph.GRAPH.ainvoke(
            {"question": "Summarize my notes, then refine against the rubric."},
            config=config,
        ),
        bus,
    )
    names = nodes_of(events)
    decide = next((e for e in events if e["node"] == "decide" and e.get("status") == "done"), None)
    check("decide streamed a decision", decide is not None and "decision" in (decide.get("meta") or {}))
    check(
        "decided by the model, not the fallback",
        (decide or {}).get("meta", {}).get("decision", {}).get("decided_by") == "model",
    )
    check("phase 1 nodes are namespaced", any(n.startswith("p1_") for n in names))
    check("phase 2 combo ran", any(n.startswith("p2_") for n in names))
    combo_final = next((e for e in events if e["node"] == "combo_final"), None)
    check(
        "combo_final carried the answer",
        combo_final is not None and bool(combo_final.get("output")),
    )
    check(
        "retrieval ran once for the whole run",
        passes_of(events, "rag_retrieve") == 1,
        f"{passes_of(events, 'rag_retrieve')} pass(es)",
    )

    print("\n6. Deterministic rulebook routes prompts to the right pattern")
    routing_cases = [
        (
            "What is the critical precondition for Evaluator-Optimizer?",
            rulebook.GROUNDED_QA,
            "R0",
        ),
        ("Distinguish Sectioning from Voting.", rulebook.VOTING, "R4"),
        (
            "Help me review this research summary and turn it into flashcards.",
            rulebook.PROMPT_CHAINING,
            "R6",
        ),
    ]
    for prompt, expect_pat, expect_rule in routing_cases:
        routed = rulebook.deterministic_route(prompt)
        check(
            f"'{prompt[:42]}…' → {expect_rule} {expect_pat}",
            routed["primary_pattern"] == expect_pat and routed["rules_fired"][0] == expect_rule,
            f"got {routed['rules_fired'][0]} {routed['primary_pattern']}",
        )

    print("\n7. Auto-Route exam questions use Grounded Q&A, not Chaining")
    bus = EventBus()
    config = dispatch.build_config(bus, make_model(grade_relevant=True), top_k=2)
    events = await collect(
        lambda: router_graph.GRAPH.ainvoke(
            {
                "question": (
                    "What is the critical precondition for Evaluator-Optimizer, "
                    "and what happens without it?"
                )
            },
            config=config,
        ),
        bus,
    )
    names = nodes_of(events)
    decide = next((e for e in events if e["node"] == "decide" and e.get("status") == "done"), None)
    chosen = (decide or {}).get("meta", {}).get("decision", {})
    check(
        "exam question routed to Grounded Q&A",
        chosen.get("primary_pattern") == rulebook.GROUNDED_QA,
        chosen.get("primary_pattern"),
    )
    check(
        "deterministic rulebook overrode model Chaining drift",
        chosen.get("decided_by") == "rules" and chosen.get("rules_fired") == ["R0"],
        f"decided_by={chosen.get('decided_by')} rules={chosen.get('rules_fired')}",
    )
    check("phase 1 ran the answer node", "p1_answer" in names)
    check("phase 1 did not run chaining summarize", "p1_summarize" not in names)
    combo_final = next((e for e in events if e["node"] == "combo_final"), None)
    check(
        "combo_final carried a direct answer",
        combo_final is not None and bool(combo_final.get("output")),
    )

    print()
    if failures:
        print(f"\033[31m{len(failures)} check(s) failed:\033[0m")
        for name in failures:
            print(f"  - {name}")
        return 1
    print("\033[32mAll checks passed.\033[0m")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    finally:
        import shutil

        shutil.rmtree(TMP, ignore_errors=True)
