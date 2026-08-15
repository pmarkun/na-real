from __future__ import annotations

from app.config import Settings
from app.providers.base import LlmProvider
from app.providers.gemini import GeminiProvider


def get_provider(settings: Settings) -> LlmProvider:
    if settings.llm_provider == "gemini":
        return GeminiProvider(settings)
    raise ValueError(
        f"LLM_PROVIDER={settings.llm_provider!r} não implementado. "
        "Adaptadores devem cumprir LlmProvider."
    )
