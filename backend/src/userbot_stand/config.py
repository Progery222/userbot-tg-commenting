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
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
    )
    openai_embedding_dim: int = Field(default=1536, alias="OPENAI_EMBEDDING_DIM")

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
    daily_join_limit: int = Field(default=8, ge=0, alias="DAILY_JOIN_LIMIT")
    daily_message_limit: int = Field(default=400, ge=0, alias="DAILY_MESSAGE_LIMIT")
    daily_comment_limit: int = Field(default=80, ge=0, alias="DAILY_COMMENT_LIMIT")
    global_msg_per_second: int = Field(
        default=25, ge=0, alias="GLOBAL_MSG_PER_SECOND",
        description="0 disables the gate",
    )
    global_msg_per_minute: int = Field(
        default=1200, ge=0, alias="GLOBAL_MSG_PER_MINUTE",
    )
    alerts_bot_token: str | None = Field(
        default=None,
        alias="ALERTS_BOT_TOKEN",
        description="Telegram Bot API token for the dedicated alerts bot (NOT a userbot)",
    )
    alerts_chat_id: str | None = Field(
        default=None,
        alias="ALERTS_CHAT_ID",
        description="Chat id (numeric or @channel_username) where alerts are delivered",
    )
    pm_auto_reply_tag: str = Field(
        default="pm-bot",
        alias="PM_AUTO_REPLY_TAG",
        description="Account tag that enables LLM auto-replies in private chats",
    )
    pm_auto_reply_max_turns: int = Field(
        default=10,
        ge=0,
        alias="PM_AUTO_REPLY_MAX_TURNS",
        description="Max LLM-generated replies per (account, peer) within 24h",
    )
    pm_auto_reply_prompt: str = Field(
        default=(
            "Ты обычный пользователь Telegram. Отвечай в ЛС коротко и дружелюбно, "
            "по-русски, без формализма и приветствий типа 'Здравствуйте'. "
            "Не раскрывай что ты бот."
        ),
        alias="PM_AUTO_REPLY_PROMPT",
    )
    mention_auto_reply_tag: str = Field(
        default="mention-bot",
        alias="MENTION_AUTO_REPLY_TAG",
        description="Account tag that enables LLM replies when mentioned in groups",
    )
    mention_auto_reply_max_per_chat: int = Field(
        default=5,
        ge=0,
        alias="MENTION_AUTO_REPLY_MAX_PER_CHAT",
        description="Max LLM replies per (account, chat) within 24h",
    )
    mention_auto_reply_prompt: str = Field(
        default=(
            "Тебя только что упомянули в групповом чате. Ответь как обычный участник: "
            "коротко, по делу, дружелюбно, по-русски, без формализма и эмодзи."
        ),
        alias="MENTION_AUTO_REPLY_PROMPT",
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

