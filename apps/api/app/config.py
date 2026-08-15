from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_base_url: str = "http://localhost:5173"
    api_base_url: str = "http://localhost:8000"
    database_url: str = "sqlite:///./data/na-real.db"
    data_dir: Path = Path("data")

    llm_provider: str = "gemini"
    llm_model: str = "gemini-2.5-flash"
    gemini_api_key: str = ""

    admin_password: str = "admin-local"
    session_secret: str = "na-real-development-session-secret-change-me"

    tse_election_year: int = 2026
    tse_scope: str = "BR"
    request_timeout_seconds: float = Field(default=300.0, ge=5.0, le=600.0)
    extraction_pages_per_batch: int = Field(default=6, ge=1, le=12)
    extraction_context_pages: int = Field(default=1, ge=0, le=2)
    extraction_concurrency: int = Field(default=2, ge=1, le=4)

    @field_validator("admin_password", "session_secret", mode="before")
    @classmethod
    def use_development_default_when_blank(cls, value: object, info: ValidationInfo) -> object:
        if value != "":
            return value
        if info.field_name == "admin_password":
            return "admin-local"
        return "na-real-development-session-secret-change-me"

    @model_validator(mode="after")
    def reject_development_secrets_in_production(self) -> Settings:
        if self.app_env == "production" and (
            self.admin_password == "admin-local"
            or self.session_secret == "na-real-development-session-secret-change-me"
        ):
            raise ValueError("ADMIN_PASSWORD e SESSION_SECRET fortes são obrigatórios em produção")
        return self

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"


@lru_cache
def get_settings() -> Settings:
    return Settings()
