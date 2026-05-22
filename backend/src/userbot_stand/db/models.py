import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from userbot_stand.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AccountEnvironment(str, enum.Enum):
    test = "test"
    prod = "prod"


class AccountStatus(str, enum.Enum):
    new = "new"
    auth_pending = "auth_pending"
    connected = "connected"
    paused = "paused"
    cooldown = "cooldown"
    error = "error"
    revoked = "revoked"


class ProxyType(str, enum.Enum):
    socks5 = "socks5"
    http = "http"
    mtproto = "mtproto"


class DraftStatus(str, enum.Enum):
    created = "created"
    generated = "generated"
    edited = "edited"
    approved = "approved"
    rejected = "rejected"
    expired = "expired"


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class PublishJobStatus(str, enum.Enum):
    queued = "queued"
    blocked = "blocked"
    blocked_config = "blocked_config"
    ready = "ready"
    sending = "sending"
    sent = "sent"
    failed = "failed"


class EventLevel(str, enum.Enum):
    info = "info"
    warning = "warning"
    error = "error"


class CooldownScope(str, enum.Enum):
    global_ = "global"
    send_message = "send_message"
    join = "join"
    comment = "comment"


class SystemEventType(str, enum.Enum):
    account_status_changed = "account_status_changed"
    auth_requested = "auth_requested"
    auth_completed = "auth_completed"
    auth_code_sent = "auth_code_sent"
    auth_password_required = "auth_password_required"
    post_detected = "post_detected"
    draft_generated = "draft_generated"
    draft_approved = "draft_approved"
    publish_requested = "publish_requested"
    publish_sent = "publish_sent"
    publish_reassigned = "publish_reassigned"
    flood_wait = "flood_wait"
    target_validated = "target_validated"
    listener_started = "listener_started"
    listener_stopped = "listener_stopped"
    system_error = "system_error"
    account_health_check = "account_health_check"
    account_revoked = "account_revoked"
    spambot_check = "spambot_check"
    memory_ingested = "memory_ingested"


class AuthStep(str, enum.Enum):
    idle = "idle"
    code_requested = "code_requested"
    password_required = "password_required"
    authorized = "authorized"
    failed = "failed"


class TargetValidationStatus(str, enum.Enum):
    unknown = "unknown"
    valid = "valid"
    invalid = "invalid"


class TargetType(str, enum.Enum):
    channel = "channel"
    discussion_group = "discussion_group"
    # Обычная супергруппа / тестовая группа без привязки к каналу: новые сообщения
    # от пользователей тоже считаются «постами» (в отличие от discussion_group).
    group_chat = "group_chat"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    label: Mapped[str] = mapped_column(String(120), unique=True)
    phone_number: Mapped[str] = mapped_column(String(32), unique=True)
    environment: Mapped[AccountEnvironment] = mapped_column(
        Enum(AccountEnvironment), default=AccountEnvironment.test
    )
    status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus), default=AccountStatus.new
    )
    is_canary: Mapped[bool] = mapped_column(Boolean, default=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    health_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    telegram_api_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    telegram_api_hash_enc: Mapped[bytes | None] = mapped_column(
        LargeBinary, nullable=True
    )
    tags: Mapped[list[str] | None] = mapped_column(JSON, default=list, nullable=True)
    activity_timezone: Mapped[str | None] = mapped_column(
        String(64), default="UTC", nullable=True
    )
    sleep_window_start: Mapped[str | None] = mapped_column(
        String(8), nullable=True
    )  # "HH:MM" local, optional night window to block proactive actions
    sleep_window_end: Mapped[str | None] = mapped_column(String(8), nullable=True)
    spam_restricted_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    telegram_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    session: Mapped["AccountSession | None"] = relationship(
        back_populates="account", cascade="all, delete-orphan", uselist=False
    )
    client_profile: Mapped["ClientProfile | None"] = relationship(
        back_populates="account", cascade="all, delete-orphan", uselist=False
    )
    proxy_binding: Mapped["AccountProxyBinding | None"] = relationship(
        back_populates="account", cascade="all, delete-orphan", uselist=False
    )
    cooldowns: Mapped[list["FloodCooldown"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )
    join_logs: Mapped[list["AccountJoinLog"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )


class AccountSession(Base):
    __tablename__ = "account_sessions"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), primary_key=True
    )
    session_blob: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    session_format: Mapped[str] = mapped_column(String(32), default="telethon_string")
    dc_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    server_address: Mapped[str | None] = mapped_column(String(128), nullable=True)
    port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    phone_code_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_step: Mapped[AuthStep] = mapped_column(Enum(AuthStep), default=AuthStep.idle)
    auth_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    auth_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    listener_running: Mapped[bool] = mapped_column(Boolean, default=False)
    listener_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    account: Mapped[Account] = relationship(back_populates="session")


class ClientProfile(Base):
    __tablename__ = "client_profiles"

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), primary_key=True
    )
    app_version: Mapped[str] = mapped_column(String(64))
    system_version: Mapped[str] = mapped_column(String(64))
    device_label: Mapped[str] = mapped_column(String(128))
    lang_code: Mapped[str] = mapped_column(String(10), default="en")
    system_lang_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    lang_pack: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    account: Mapped[Account] = relationship(back_populates="client_profile")


class OutboundProxy(Base):
    __tablename__ = "outbound_proxies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    type: Mapped[ProxyType] = mapped_column(Enum(ProxyType))
    host: Mapped[str] = mapped_column(String(255))
    port: Mapped[int] = mapped_column(Integer)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    password_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    bindings: Mapped[list["AccountProxyBinding"]] = relationship(back_populates="proxy")


class AccountProxyBinding(Base):
    __tablename__ = "account_proxy_bindings"
    __table_args__ = (
        UniqueConstraint("proxy_id", name="uq_account_proxy_bindings_proxy_id"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), primary_key=True
    )
    proxy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("outbound_proxies.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    account: Mapped[Account] = relationship(back_populates="proxy_binding")
    proxy: Mapped[OutboundProxy] = relationship(back_populates="bindings")


class TargetChannel(Base):
    __tablename__ = "target_channels"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(255))
    telegram_channel_id: Mapped[str] = mapped_column(String(64), unique=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    target_type: Mapped[TargetType] = mapped_column(
        Enum(TargetType), default=TargetType.channel, server_default=TargetType.channel.value
    )
    invite_link: Mapped[str | None] = mapped_column(String(255), nullable=True)
    validation_status: Mapped[TargetValidationStatus] = mapped_column(
        Enum(TargetValidationStatus), default=TargetValidationStatus.unknown
    )
    validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_validation_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    discussion_target: Mapped["DiscussionTarget | None"] = relationship(
        back_populates="target_channel", cascade="all, delete-orphan", uselist=False
    )


class DiscussionTarget(Base):
    __tablename__ = "discussion_targets"

    channel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("target_channels.id"), primary_key=True
    )
    telegram_chat_id: Mapped[str] = mapped_column(String(64))
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    target_channel: Mapped[TargetChannel] = relationship(
        back_populates="discussion_target"
    )


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), unique=True)
    prompt_template: Mapped[str] = mapped_column(Text)
    reaction_count: Mapped[int] = mapped_column(Integer, default=1)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True)
    publish_delay_seconds: Mapped[int] = mapped_column(Integer, default=60)
    allow_reassignment_on_block: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    channel_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    account_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    account_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class DetectedPost(Base):
    __tablename__ = "detected_posts"
    __table_args__ = (
        UniqueConstraint(
            "channel_id", "telegram_post_id", name="uq_detected_posts_channel_post"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    channel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("target_channels.id")
    )
    telegram_post_id: Mapped[str] = mapped_column(String(64))
    discussion_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class CommentDraft(Base):
    __tablename__ = "comment_drafts"
    __table_args__ = (
        UniqueConstraint(
            "scenario_id",
            "post_id",
            "account_id",
            name="uq_comment_drafts_scenario_post_account",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scenarios.id")
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("detected_posts.id")
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id")
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[DraftStatus] = mapped_column(
        Enum(DraftStatus), default=DraftStatus.created
    )
    generation_meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class ApprovalTask(Base):
    __tablename__ = "approval_tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    draft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("comment_drafts.id"), unique=True
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus), default=ApprovalStatus.pending
    )
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PublishJob(Base):
    __tablename__ = "publish_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    draft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("comment_drafts.id"), unique=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id")
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("detected_posts.id")
    )
    status: Mapped[PublishJobStatus] = mapped_column(
        Enum(PublishJobStatus), default=PublishJobStatus.queued
    )
    not_before: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    telegram_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class FloodCooldown(Base):
    __tablename__ = "flood_cooldowns"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id")
    )
    scope: Mapped[CooldownScope] = mapped_column(Enum(CooldownScope))
    wait_seconds: Mapped[int] = mapped_column(Integer)
    cooldown_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_error: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    account: Mapped[Account] = relationship(back_populates="cooldowns")


class AccountJoinLog(Base):
    __tablename__ = "account_join_logs"
    __table_args__ = (
        UniqueConstraint(
            "account_id", "telegram_chat_id", name="uq_account_join_logs_account_chat"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id")
    )
    telegram_chat_id: Mapped[str] = mapped_column(String(64))
    chat_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    join_type: Mapped[str] = mapped_column(String(32), default="public")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    account: Mapped[Account] = relationship(back_populates="join_logs")


class SemanticMemoryChunk(Base):
    """Long-term semantic memory row; embedding stored as JSON vector (portable across SQLite/PG)."""

    __tablename__ = "semantic_memory_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("accounts.id"), index=True
    )
    source: Mapped[str] = mapped_column(String(32), default="dialog")
    text: Mapped[str] = mapped_column(Text)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    embedding: Mapped[list[float]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class UserRole(str, enum.Enum):
    viewer = "viewer"
    operator = "operator"
    admin = "admin"


class AdminUser(Base):
    """Operator account for the dashboard. Replaces the single ADMIN_TOKEN over time."""

    __tablename__ = "admin_users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.viewer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RuleEngineRule(Base):
    """User-defined Trigger → Conditions → Actions rule, evaluated at runtime."""

    __tablename__ = "rule_engine_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    trigger: Mapped[dict] = mapped_column(JSON, default=dict)
    conditions: Mapped[list[dict]] = mapped_column(JSON, default=list)
    actions: Mapped[list[dict]] = mapped_column(JSON, default=list)
    account_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class SystemEvent(Base):
    __tablename__ = "system_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    event_type: Mapped[SystemEventType] = mapped_column(Enum(SystemEventType))
    level: Mapped[EventLevel] = mapped_column(Enum(EventLevel), default=EventLevel.info)
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
