"""Typed application settings loaded from environment variables."""

import os
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration matching Appendix D of the documentation."""

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    geniffy_api_key: SecretStr = SecretStr("")
    identity_hash_secret: SecretStr = SecretStr("")
    telegram_bot_token: SecretStr = SecretStr("")
    gemini_api_key: str = ""
    groq_api_key: str = ""
    data_gov_in_api_key: SecretStr = SecretStr("")
    groq_advice_model: str = "openai/gpt-oss-20b"
    openrouter_api_key: str = ""

    admin_token: str = ""
    demo_mode: bool = False
    demo_farmer_ids: list[str] = []

    database_url: str = "sqlite:///./foshol.db"
    asr_backend: str = "groq"
    tts_backend: str = "piper"
    log_level: str = "INFO"

    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    settings = Settings()
    if os.getenv("FOSHOL_HOSTED") == "1":
        # A session-scoped worker lock requires a direct connection.
        settings.database_url = os.getenv("DATABASE_URL_UNPOOLED") or settings.database_url
        if not settings.database_url.startswith(
            ("postgresql://", "postgres://", "postgresql+psycopg://")
        ):
            raise RuntimeError("Hosted services require a persistent PostgreSQL URL")
        if "-pooler." in settings.database_url:
            raise RuntimeError("Set DATABASE_URL_UNPOOLED to a direct PostgreSQL connection")
    return settings
