import pytest

from app.config import Settings
from app.providers.registry import get_provider


def test_unknown_provider_fails_closed() -> None:
    settings = Settings(llm_provider="desconhecido", gemini_api_key="fake")
    with pytest.raises(ValueError, match="não implementado"):
        get_provider(settings)


def test_gemini_requires_key() -> None:
    settings = Settings(llm_provider="gemini", gemini_api_key="")
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        get_provider(settings)
