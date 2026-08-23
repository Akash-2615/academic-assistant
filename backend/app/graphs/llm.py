"""
Shared helpers every graph node uses to talk to the LLM and to reach the
runtime context (chat model, event bus, RAG options) that the API layer
attaches to the RunnableConfig.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from ..providers.base import ProviderError


def ctx(config: Optional[dict]) -> dict:
    """Runtime context injected by the API layer via config["configurable"]."""
    return (config or {}).get("configurable", {}) or {}


def get_bus(config: Optional[dict]):
    bus = ctx(config).get("bus")
    if bus is None:
        raise ProviderError("Internal error: no event bus attached to this run.")
    return bus


def get_chat(config: Optional[dict]):
    chat = ctx(config).get("chat")
    if chat is None:
        raise ProviderError("Internal error: no chat model attached to this run.")
    return chat


def _usage_of(message: AIMessage) -> Optional[dict]:
    """
    Normalises LangChain's usage metadata into the {input_tokens, output_tokens}
    shape the frontend token badges already expect.
    """
    usage = getattr(message, "usage_metadata", None)
    if usage:
        return {
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
        }
    meta = getattr(message, "response_metadata", None) or {}
    raw = meta.get("token_usage") or meta.get("usage") or {}
    if raw:
        return {
            "input_tokens": raw.get("prompt_tokens") or raw.get("input_tokens"),
            "output_tokens": raw.get("completion_tokens") or raw.get("output_tokens"),
        }
    return None


def _text_of(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content.strip()
    # Anthropic can return a list of content blocks.
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


async def call_llm(config: Optional[dict], system: str, user: str) -> tuple[str, Optional[dict]]:
    """Runs one LLM call through the configured chat model."""
    chat = get_chat(config)
    model_label = (
        getattr(chat, "model_name", None)
        or getattr(chat, "model", None)
        or "unknown model"
    )
    try:
        message = await chat.ainvoke([SystemMessage(content=system), HumanMessage(content=user)])
    except Exception as exc:
        raise ProviderError(f"Model request failed ({model_label}): {exc}") from exc

    text = _text_of(message)
    tool_calls = getattr(message, "tool_calls", None) or []
    if not text and tool_calls:
        names = ", ".join(tc.get("name", "?") for tc in tool_calls if isinstance(tc, dict))
        raise ProviderError(
            f"Model returned a tool call ({names or 'unknown'}) instead of text. "
            "Try a different model — Groq Compound models are not supported."
        )
    return text, _usage_of(message)


def strip_fence(text: str) -> str:
    return re.sub(r"```json|```", "", text or "").strip()


def parse_json(text: str) -> Any:
    """Best-effort JSON parse that tolerates fences and surrounding prose."""
    cleaned = strip_fence(text)
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    # Fall back to the outermost {...} or [...] block.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except Exception:
                continue
    raise ValueError("no parseable JSON in model response")
