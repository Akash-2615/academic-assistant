"""
Central configuration, loaded entirely from environment variables (.env).
Nothing provider-specific is hardcoded in the application logic - API keys,
default models, and the model catalogs offered in the UI all come from here
and can be changed without touching any Python code.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _csv(env_name: str, fallback: str) -> list[str]:
    raw = os.getenv(env_name, fallback)
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings:
    # --- API keys (never hardcoded - read from the environment only) ---
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

    # --- Default model per provider ---
    OPENAI_DEFAULT_MODEL = os.getenv("OPENAI_DEFAULT_MODEL", "gpt-4o-mini")
    ANTHROPIC_DEFAULT_MODEL = os.getenv("ANTHROPIC_DEFAULT_MODEL", "claude-sonnet-4-6")
    GROQ_DEFAULT_MODEL = os.getenv("GROQ_DEFAULT_MODEL", "openai/gpt-oss-20b")

    # --- Model catalogs offered in the frontend dropdown ---
    OPENAI_MODELS = _csv("OPENAI_MODELS", "gpt-4o-mini,gpt-4o,gpt-4.1-mini,gpt-4.1")
    ANTHROPIC_MODELS = _csv(
        "ANTHROPIC_MODELS", "claude-sonnet-4-6,claude-opus-4-1,claude-haiku-4-5"
    )
    GROQ_MODELS = _csv(
        "GROQ_MODELS",
        "openai/gpt-oss-20b,openai/gpt-oss-120b,qwen/qwen3.6-27b,allam-2-7b",
    )

    CORS_ORIGINS = _csv("CORS_ORIGINS", "http://localhost:5173")
    MAX_TOKENS = int(os.getenv("MAX_TOKENS", "800"))


settings = Settings()
