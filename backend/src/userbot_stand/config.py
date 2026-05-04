from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(default="sqlite+aiosqlite:///./userbot_stand.db", alias="DATABASE_URL")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    admin_token: str = Field(default="change-me", alias="ADMIN_TOKEN")
    session_encryption_key: str = Field(default="change-me-32-bytes-minimum", alias="SESSION_ENCRYPTION_KEY")
    production_actions_enabled: bool = Field(default=False, alias="PRODUCTION_ACTIONS_ENABLED")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")

    telegram_api_id: int | None = Field(default=None, alias="TELEGRAM_API_ID")
    telegram_api_hash: str | None = Field(default=None, alias="TELEGRAM_API_HASH")
    telegram_test_api_id: int | None = Field(default=None, alias="TELEGRAM_TEST_API_ID")
    telegram_test_api_hash: str | None = Field(default=None, alias="TELEGRAM_TEST_API_HASH")
    telegram_test_dc_id: int = Field(default=2, alias="TELEGRAM_TEST_DC_ID")
    telegram_test_dc_ip: str = Field(default="149.154.167.40", alias="TELEGRAM_TEST_DC_IP")
    telegram_test_dc_port: int = Field(default=443, alias="TELEGRAM_TEST_DC_PORT")

    environment_name: Literal["dev", "prod"] = Field(default="dev", alias="ENVIRONMENT_NAME")

    account_health_interval_seconds: int = Field(
        default=1800, ge=60, alias="ACCOUNT_HEALTH_INTERVAL_SECONDS"
    )
    flood_reassign_threshold_seconds: int = Field(
        default=120, ge=30, alias="FLOOD_REASSIGN_THRESHOLD_SECONDS"
    )
    dialog_memory_max_messages: int = Field(
        default=20, ge=5, le=200, alias="DIALOG_MEMORY_MAX_MESSAGES"
    )
    metrics_token: str | None = Field(
        default=None,
        alias="METRICS_TOKEN",
        description="If set, /metrics requires Authorization: Bearer <token>",
    )
    # Comma-separated; browser fetches API from a different port than the Vite dev server.
    cors_allow_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ALLOW_ORIGINS",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

