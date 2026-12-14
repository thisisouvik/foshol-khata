"""Typed application settings loaded from environment variables."""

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
    return Settings()
