"""
Grounded Q&A — a direct single-call answer after RAG.

Used by Auto-Route when the student asks a question (What/Why/How/Explain…)
rather than requesting a multi-step transformation (flashcards, summarize →
key points → questions, etc.). Prompt Chaining is the wrong fit for exam-style
questions: it would generate more questions instead of answering the one asked.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..llm import call_llm, get_bus
from ..state import BaseState
from .common import final_meta, rag_entry

ANSWER_SYSTEM = (
    "You are an academic assistant. Answer the student's question clearly, "
    "accurately, and in complete sentences suitable for exam revision.\n\n"
    "The message includes retrieved passages from the student's document library "
    "when available. Ground your answer in those passages when they are relevant. "
    "If they do not cover the question, say so briefly and answer from general "
    "knowledge.\n\n"
    "Respond with a direct answer only. Do NOT generate new practice questions, "
    "flashcards, or bullet-list key points unless the student explicitly asked for them."
)


async def answer(state: BaseState, config) -> dict:
    bus = get_bus(config)
    await bus.emit(node="answer", status="active")
    prompt = f"Question:\n{state['question']}\n\nMaterial to use:\n{state['task']}"
    text, usage = await call_llm(config, ANSWER_SYSTEM, prompt)
    await bus.emit(node="answer", status="done", output=text, meta={"usage": usage})
    await bus.emit(node="final", status="done", output=text, meta=final_meta(state))
    return {"final": text}


def build():
    graph = StateGraph(BaseState)
    graph.add_node("rag", rag_entry)
    graph.add_node("answer", answer)
    graph.add_edge(START, "rag")
    graph.add_edge("rag", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


GRAPH = build()
