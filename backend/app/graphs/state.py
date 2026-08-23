"""
Typed state for the agentic RAG subgraph and the six pattern graphs.

Runtime dependencies (chat model, event bus, retrieval options) travel on the
RunnableConfig rather than in state, so the state stays plain data.

Each pattern gets its own state class rather than sharing one wide dict:
LangGraph reserves state keys, so a node may not share a name with a key, and
per-pattern state keeps each graph's fields visible in one place.
"""
from __future__ import annotations

import operator
from typing import Annotated, Any, Optional, TypedDict


class RagState(TypedDict, total=False):
    """State of the agentic RAG subgraph."""
    question: str            # the raw student prompt
    query: str               # the (possibly rewritten) retrieval query
    documents: list[dict]    # retrieved chunks, then graded down to relevant ones
    attempts: int            # how many rewrite/retrieve cycles have run
    mode: str                # "rag" | "general"
    task: str                # the grounded prompt handed to the pattern
    skipped: bool            # retrieval never ran (library empty / RAG off)


class BaseState(TypedDict, total=False):
    """
    What every pattern graph starts and ends with: the student's question, the
    grounded task produced by the RAG subgraph, which source mode was used,
    the citable passages, and the pattern's answer.
    """
    question: str
    task: str
    mode: str
    passages: list[dict]
    final: str


class ChainingState(BaseState, total=False):
    summary: str
    key_points: str
    practice_questions: str


class RoutingState(BaseState, total=False):
    category: str
    escalated: bool
    raw_classification: str


class SectioningState(BaseState, total=False):
    sections: list[str]
    # Fan-out branches run concurrently, so this needs a reducer to merge.
    section_summaries: Annotated[list[dict], operator.add]


class VotingState(BaseState, total=False):
    attempts_out: Annotated[list[dict], operator.add]


class OrchestratorState(BaseState, total=False):
    subtasks: list[dict]
    worker_results: Annotated[list[dict], operator.add]


class EvaluatorState(BaseState, total=False):
    attempt: str
    feedback: str
    scores: Annotated[list[int], operator.add]
    iteration: int
    passed: bool
    terminated: str


class RouterState(TypedDict, total=False):
    """State of the one-shot Auto-Route graph."""
    question: str
    decision: dict[str, Any]
    primary_pattern: str
    combo_pattern: Optional[str]
    task: str
    mode: str
    passages: list[dict]
    phase1_output: str
    final: str
