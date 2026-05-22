from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from userbot_stand.db.models import (
    AccountEnvironment,
    AccountStatus,
    ApprovalStatus,
    AuthStep,
    CooldownScope,
    DraftStatus,
    EventLevel,
    ProxyType,
    PublishJobStatus,
    TargetType,
    TargetValidationStatus,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AccountCreate(BaseModel):
    label: str
    phone_number: str
    environment: AccountEnvironment = AccountEnvironment.test
    is_canary: bool = False
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None


class AccountRead(ORMModel):
    id: UUID
    label: str
    phone_number: str
    environment: AccountEnvironment
    status: AccountStatus
    is_canary: bool
    last_seen_at: datetime | None
    telegram_api_id: int | None = None
    health_checked_at: datetime | None = None
    tags: list[str] | None = None
    activity_timezone: str | None = None
    sleep_window_start: str | None = None
    sleep_window_end: str | None = None
    spam_restricted_until: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AccountStatusAction(BaseModel):
    action: Literal["pause", "resume", "mark_error", "reconnect", "relogin"]


class AccountSessionRead(ORMModel):
    account_id: UUID
    session_format: str
    dc_id: int | None
    server_address: str | None
    port: int | None
    auth_step: AuthStep
    auth_requested_at: datetime | None
    auth_expires_at: datetime | None
    last_error: str | None
    listener_running: bool
    listener_started_at: datetime | None
    updated_at: datetime


class ClientProfileCreate(BaseModel):
    app_version: str
    system_version: str
    device_label: str
    lang_code: str = "en"
    system_lang_code: str | None = None
    lang_pack: str | None = None


class ClientProfileRead(ORMModel):
    account_id: UUID
    app_version: str
    system_version: str
    device_label: str
    lang_code: str
    system_lang_code: str | None
    lang_pack: str | None = None
    created_at: datetime
    locked_at: datetime | None


class OutboundProxyCreate(BaseModel):
    type: ProxyType
    host: str
    port: int
    username: str | None = None
    password_ref: str | None = None
    enabled: bool = True
    notes: str | None = None


class OutboundProxyRead(ORMModel):
    id: UUID
    type: ProxyType
    host: str
    port: int
    username: str | None
    password_ref: str | None
    enabled: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime


class TargetChannelCreate(BaseModel):
    title: str
    telegram_channel_id: str
    username: str | None = None
    discussion_chat_id: str | None = None
    discussion_title: str | None = None


class TargetChannelRead(ORMModel):
    id: UUID
    title: str
    telegram_channel_id: str
    username: str | None
    is_active: bool
    target_type: TargetType = TargetType.channel
    invite_link: str | None = None
    validation_status: TargetValidationStatus
    validated_at: datetime | None
    last_validation_error: str | None
    created_at: datetime


class TargetChannelUpdate(BaseModel):
    """Partial update for admin corrections (e.g. switch plain group vs channel discussion)."""

    target_type: TargetType | None = None


class QuickAddDiscussionRequest(BaseModel):
    """Add a discussion-group target by ID/username; auto-queues join for accounts."""

    group_id: str = Field(
        ...,
        min_length=1,
        description="Discussion group identifier: numeric ID '-100…', '@username' or t.me link",
    )
    title: str | None = Field(default=None, max_length=255)
    invite_link: str | None = Field(
        default=None,
        description="Required only for private groups (https://t.me/+hash)",
    )
    scenario_id: UUID | None = Field(
        default=None,
        description="If provided, target is appended to this scenario's channel_ids",
    )
    account_ids: list[UUID] = Field(
        default_factory=list,
        description="Accounts to enqueue join for. If empty and scenario_id is set, "
        "uses scenario.account_ids. If both empty, no joins are queued.",
    )
    plain_group: bool = Field(
        default=False,
        description="If true, target is an ordinary supergroup: react to all new messages. "
        "If false (default), target is a channel-linked discussion: only channel-synced roots.",
    )


class QuickAddDiscussionResponse(BaseModel):
    target_id: UUID
    telegram_chat_id: str
    target_type: TargetType
    joins_queued: int
    scenario_updated: bool


class ScenarioCreate(BaseModel):
    name: str
    prompt_template: str
    reaction_count: int = Field(default=1, ge=1)
    approval_required: bool = True
    publish_delay_seconds: int = Field(default=60, ge=0)
    allow_reassignment_on_block: bool = False
    channel_ids: list[UUID] = Field(default_factory=list)
    account_ids: list[UUID] = Field(default_factory=list)
    account_tags: list[str] = Field(default_factory=list)


class ScenarioUpdate(BaseModel):
    name: str
    prompt_template: str
    reaction_count: int = Field(default=1, ge=1)
    approval_required: bool = True
    publish_delay_seconds: int = Field(default=60, ge=0)
    allow_reassignment_on_block: bool = False
    is_active: bool = True
    channel_ids: list[UUID] = Field(default_factory=list)
    account_ids: list[UUID] = Field(default_factory=list)
    account_tags: list[str] = Field(default_factory=list)


class ScenarioRead(ORMModel):
    id: UUID
    name: str
    prompt_template: str
    reaction_count: int
    approval_required: bool
    publish_delay_seconds: int
    allow_reassignment_on_block: bool
    is_active: bool
    channel_ids: list[str]
    account_ids: list[str]
    account_tags: list[str]
    created_at: datetime
    updated_at: datetime


class DetectedPostCreate(BaseModel):
    channel_id: UUID
    telegram_post_id: str
    discussion_message_id: str | None = None
    message_text: str | None = None
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class DetectedPostRead(ORMModel):
    id: UUID
    channel_id: UUID
    telegram_post_id: str
    discussion_message_id: str | None
    message_text: str | None
    raw_payload: dict[str, Any]
    created_at: datetime


class CommentDraftRead(ORMModel):
    id: UUID
    scenario_id: UUID
    post_id: UUID
    account_id: UUID
    content: str | None
    status: DraftStatus
    generation_meta: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class CommentDraftUpdate(BaseModel):
    content: str


class ApprovalTaskRead(ORMModel):
    id: UUID
    draft_id: UUID
    status: ApprovalStatus
    reviewer_note: str | None
    created_at: datetime
    resolved_at: datetime | None


class PublishJobRead(ORMModel):
    id: UUID
    draft_id: UUID
    account_id: UUID
    post_id: UUID
    status: PublishJobStatus
    not_before: datetime
    attempt_count: int
    locked_at: datetime | None
    worker_id: str | None
    last_error: str | None
    telegram_message_id: str | None
    created_at: datetime
    updated_at: datetime


class FloodCooldownRead(ORMModel):
    id: UUID
    account_id: UUID
    scope: CooldownScope
    wait_seconds: int
    cooldown_until: datetime
    source_error: str
    created_at: datetime


class AccountJoinLogRead(ORMModel):
    id: UUID
    account_id: UUID
    telegram_chat_id: str
    chat_title: str | None
    join_type: str
    joined_at: datetime


class SystemEventRead(ORMModel):
    id: UUID
    event_type: str
    level: EventLevel
    entity_type: str | None
    entity_id: str | None
    message: str
    payload: dict[str, Any]
    created_at: datetime


class LoginStartRequest(BaseModel):
    account_id: UUID


class LoginCodeComplete(BaseModel):
    code: str | None = None
    password: str | None = None


class AuthStartResponse(BaseModel):
    account_id: UUID
    auth_step: AuthStep
    requested_at: datetime | None
    expires_at: datetime | None
    masked_phone: str


class AuthCompleteResponse(BaseModel):
    account_id: UUID
    auth_step: AuthStep
    status: AccountStatus
    requires_password: bool = False
    error: str | None = None


class ProxyBindRequest(BaseModel):
    proxy_id: UUID


class TargetValidationRequest(BaseModel):
    account_id: UUID


class DryRunPostCreate(BaseModel):
    channel_id: UUID
    telegram_post_id: str
    message_text: str


class WorkerHealth(BaseModel):
    connected_accounts: int
    running_listeners: int
    tracked_channels: int
    queued_publish_jobs: int
    pending_approval_tasks: int
    revoked_accounts: int = 0
    accounts_in_cooldown: int = 0


class AccountTagsUpdate(BaseModel):
    tags: list[str] = Field(default_factory=list)


class AccountScheduleUpdate(BaseModel):
    activity_timezone: str | None = None
    sleep_window_start: str | None = None
    sleep_window_end: str | None = None


class SessionStringImportRequest(BaseModel):
    label: str
    phone_number: str
    session_string: str
    environment: AccountEnvironment = AccountEnvironment.test
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    device_label: str = "Imported"
    system_version: str = "Android 14"
    app_version: str = "10.14.5"
    lang_code: str = "en"


class ProxyBulkCreateRequest(BaseModel):
    lines: str = Field(
        ...,
        description=(
            "One proxy per line. SOCKS5/HTTP: host:port[:user:pass]. "
            "MTProto: mtproto host:port:secret_hex (prefix `mtproto`)."
        ),
    )


class MemoryIngestRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    source: str = Field(default="dialog", max_length=32)


class JoinRequest(BaseModel):
    target: str = Field(
        ...,
        min_length=1,
        description="Channel/group username (e.g. '@channel') for public join, or invite link for private",
    )
    join_type: Literal["public", "private"] = Field(default="public")


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    is_active: bool = True
    priority: int = 100
    trigger: dict[str, Any] = Field(
        default_factory=dict,
        description='Examples: {"type":"OnNewPost"}, {"type":"OnNewPrivateMessage"}, {"type":"OnMention"}',
    )
    conditions: list[dict[str, Any]] = Field(
        default_factory=list,
        description='Each: {"type":"regex","field":"text","pattern":"..."} or {"type":"time_window","start":"08:00","end":"22:00"}',
    )
    actions: list[dict[str, Any]] = Field(
        default_factory=list,
        description='Each: {"type":"LLMReply","prompt_template":"...","max_parts":3} or {"type":"JoinChat","target":"@..."} or {"type":"Ignore"}',
    )
    account_tags: list[str] = Field(default_factory=list)


class RuleRead(RuleCreate):
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
