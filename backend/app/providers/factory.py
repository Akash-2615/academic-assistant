"""
Provider registry, now backed by LangChain chat models.

The graph/agent layer never imports a vendor SDK directly - it asks for "the
chat model named X" and gets back a `BaseChatModel`, so every LangGraph node
is provider-agnostic. Adding a fourth provider means one entry here plus its
env vars in config.py.
"""
from typing import Optional

from langchain_core.language_models import BaseChatModel

from ..config import settings
from .base import ProviderError

_API_KEYS = {
    "openai": lambda: settings.OPENAI_API_KEY,
    "anthropic": lambda: settings.ANTHROPIC_API_KEY,
    "groq": lambda: settings.GROQ_API_KEY,
}

_DEFAULT_MODELS = {
    "openai": lambda: settings.OPENAI_DEFAULT_MODEL,
    "anthropic": lambda: settings.ANTHROPIC_DEFAULT_MODEL,
    "groq": lambda: settings.GROQ_DEFAULT_MODEL,
}

_ENV_NAMES = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "groq": "GROQ_API_KEY",
}


def default_model_for(provider: str) -> str:
    getter = _DEFAULT_MODELS.get(provider)
    if not getter:
        raise ProviderError(f"Unknown provider '{provider}'. Choose one of: {list(_API_KEYS)}")
    return getter()


def get_chat_model(
    provider: str,
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: Optional[int] = None,
) -> BaseChatModel:
    """
    Returns a LangChain chat model for the named provider.

    Raises ProviderError (not a vendor exception) when the provider is unknown
    or its API key isn't configured, so the SSE layer can surface one
    consistent message to the UI.
    """
    if provider not in _API_KEYS:
        raise ProviderError(f"Unknown provider '{provider}'. Choose one of: {list(_API_KEYS)}")

    api_key = _API_KEYS[provider]()
    if not api_key:
        raise ProviderError(f"{_ENV_NAMES[provider]} is not configured on the server.")

    requested = (model or "").strip()
    resolved_model = requested or default_model_for(provider)
    tokens = max_tokens or settings.MAX_TOKENS

    try:
        if provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                api_key=api_key,
                model=resolved_model,
                temperature=temperature,
                max_tokens=tokens,
            )
        if provider == "anthropic":
            from langchain_anthropic import ChatAnthropic

            # Anthropic requires an explicit max_tokens on every request.
            return ChatAnthropic(
                api_key=api_key,
                model=resolved_model,
                temperature=temperature,
                max_tokens=tokens,
            )
        from langchain_groq import ChatGroq

        # Compound Groq models ship with server-side tools (repo_browser, web search,
        # etc.) and often emit tool calls even when none were requested, which makes
        # Groq return 400 "Tool choice is none, but model called a tool". Plain chat
        # models do not have this problem.
        if resolved_model.startswith("groq/compound"):
            raise ProviderError(
                f"The model '{resolved_model}' is a Groq Compound agent with built-in "
                "tools and is not supported here. Choose a chat model such as "
                "openai/gpt-oss-20b or allam-2-7b."
            )

        return ChatGroq(
            api_key=api_key,
            model=resolved_model,
            temperature=temperature,
            max_tokens=tokens,
            model_kwargs={"tool_choice": "none"},
        )
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(f"Could not initialise {provider} chat model: {exc}") from exc


def provider_status() -> dict:
    """Used by GET /api/meta/providers to populate the frontend selector."""
    return {
        "openai": {
            "available": bool(settings.OPENAI_API_KEY),
            "models": settings.OPENAI_MODELS,
            "default": settings.OPENAI_DEFAULT_MODEL,
        },
        "anthropic": {
            "available": bool(settings.ANTHROPIC_API_KEY),
            "models": settings.ANTHROPIC_MODELS,
            "default": settings.ANTHROPIC_DEFAULT_MODEL,
        },
        "groq": {
            "available": bool(settings.GROQ_API_KEY),
            "models": settings.GROQ_MODELS,
            "default": settings.GROQ_DEFAULT_MODEL,
        },
    }
