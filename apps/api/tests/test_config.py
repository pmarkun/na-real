import pytest
from pydantic import ValidationError

from app.config import Settings


def test_blank_local_secrets_use_development_defaults() -> None:
    settings = Settings(admin_password="", session_secret="")
    assert settings.admin_password == "admin-local"
    assert settings.session_secret.startswith("na-real-development")


def test_production_rejects_development_secrets() -> None:
    with pytest.raises(ValidationError, match="obrigatórios em produção"):
        Settings(app_env="production", admin_password="", session_secret="")
