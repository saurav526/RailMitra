"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """RailMitra application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "RailMitra"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost:3000",
            "http://localhost",
        ]
    )

    # PostgreSQL
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "railmitra"
    POSTGRES_PASSWORD: str = "railmitra_dev_password"
    POSTGRES_DB: str = "railmitra"
    DATABASE_URL: str = (
        "postgresql+asyncpg://railmitra:railmitra_dev_password@postgres:5432/railmitra"
    )

    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_URL: str = "redis://redis:6379/0"
    CELERY_BROKER_URL: str = "redis://redis:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/2"

    # Live Data Provider
    LIVE_DATA_PROVIDER: Literal["mock", "thirdparty", "ntes"] = "mock"
    PROVIDER_CHAIN: str = "mock"
    LIVE_DATA_CACHE_TTL_SECONDS: int = 120
    LIVE_DATA_STALE_TTL_SECONDS: int = 1800
    SIMULATION_SPEED: float = 1.0
    SIMULATION_FORCE_OUTAGE: bool = False
    ADMIN_API_KEY: str = ""
    CIRCUIT_BREAKER_THRESHOLD: int = 3
    CIRCUIT_BREAKER_COOLDOWN_SECONDS: int = 60
    MAX_DELAY_RECOVERY_PER_SECTION: int = 10
    THIRDPARTY_API_BASE_URL: str = ""
    THIRDPARTY_API_KEY: str = ""

    # Optional Gemini LLM (disabled by default; no hardcoded default model in code)
    LLM_ENABLED: bool = False
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""
    LLM_MAX_REQUESTS_PER_MINUTE: int = 10
    LLM_TIMEOUT_SECONDS: float = 8.0
    LLM_CACHE_TTL_SECONDS: int = 300

    # NLU & Dialogue
    NLU_HIGH_CONFIDENCE: float = 0.72
    NLU_MEDIUM_CONFIDENCE: float = 0.45
    NLU_MIN_MACRO_F1: float = 0.85
    NLU_MODEL_DIR: str = ""
    DIALOGUE_STATE_TTL_SECONDS: int = 1800
    USE_DEVANAGARI_DIGITS: bool = False

    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Channels
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_MOCK_MODE: bool = True
    PHONE_HASH_SALT: str = "railmitra-dev-salt"
    PHONE_ENCRYPTION_KEY: str = ""
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""
    TELEGRAM_MODE: Literal["webhook", "polling"] = "webhook"
    TELEGRAM_MOCK_MODE: bool = True


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
