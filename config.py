"""
config.py — Application Configuration & Secrets Management

Loads all API keys from environment variables using python-dotenv.
Exposes a Settings singleton via Pydantic BaseSettings for type-safe
configuration access throughout the application.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables / .env file.

    Attributes:
        OPENROUTER_API_KEY: API key for OpenRouter (LLM provider).
        ALPHA_VANTAGE_KEY: API key for Alpha Vantage (market data fallback).
        OPENROUTER_BASE_URL: Base URL for OpenRouter API.
        OPENROUTER_MODEL: Model identifier to use via OpenRouter.
        APP_NAME: Application name used in logs and API docs.
        DEBUG: Enable debug mode for verbose logging.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Required API Keys ──────────────────────────────────────────────
    OPENROUTER_API_KEY: str = ""
    ALPHA_VANTAGE_KEY: str = ""
    GROQ_API_KEY: str = ""
    NEWS_API_KEY: str = ""
    MONGODB_URL: str = "mongodb://localhost:27017"
    REDIS_URL: str = ""

    # ── OpenRouter Configuration ───────────────────────────────────────
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "openai/gpt-oss-120b"

    # ── Application Settings ──────────────────────────────────────────
    APP_NAME: str = "FinAgent"
    DEBUG: bool = False

    # ── News API (Tier 2) ─────────────────────────────────────────────
    NEWS_API_KEY: str | None = None

    # ── Database (Tier 5) ─────────────────────────────────────────────
    DATABASE_URL: str | None = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Returns a cached singleton instance of Settings.

    Uses lru_cache to ensure the .env file is read only once
    and the same Settings object is reused across the application.
    """
    return Settings()
