from __future__ import annotations

import inspect
import logging
from dataclasses import dataclass

import socks
from telethon import TelegramClient
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)
from telethon.sessions import StringSession
from telethon.tl.functions.channels import GetFullChannelRequest

from userbot_stand.config import get_settings
from userbot_stand.db.models import (
    Account,
    AccountEnvironment,
    ClientProfile,
    OutboundProxy,
)
from userbot_stand.services.security import decrypt_bytes
from userbot_stand.telegram.humanization import humanized_send_message

logger = logging.getLogger(__name__)


@dataclass
class TelegramPublishResult:
    telegram_message_id: str


@dataclass
class TelegramAuthCodeResult:
    phone_code_hash: str
    session_string: str
    dc_id: int | None
    server_address: str | None
    port: int | None
    expires_in_seconds: int | None = None


@dataclass
class TelegramAuthCompleteResult:
    authorized: bool
    requires_password: bool
    session_string: str | None
    dc_id: int | None
    server_address: str | None
    port: int | None
    error: str | None = None


@dataclass
class TelegramTargetValidationResult:
    channel_id: str
    channel_title: str | None
    discussion_chat_id: str
    discussion_title: str | None


@dataclass
class TelegramPingResult:
    user_id: int | None
    is_premium: bool
    username: str | None = None


class TelegramGateway:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _get_api_credentials(self, account: Account) -> tuple[int, str]:
        if account.telegram_api_id and account.telegram_api_hash_enc:
            api_hash = decrypt_bytes(account.telegram_api_hash_enc).decode("utf-8")
            return account.telegram_api_id, api_hash
        if account.environment == AccountEnvironment.test:
            api_id = self.settings.telegram_test_api_id or self.settings.telegram_api_id
            api_hash = (
                self.settings.telegram_test_api_hash or self.settings.telegram_api_hash
            )
        else:
            api_id = self.settings.telegram_api_id
            api_hash = self.settings.telegram_api_hash
        if not api_id or not api_hash:
            raise RuntimeError("Telegram API credentials are not configured")
        return api_id, api_hash

    def _build_proxy(self, proxy: OutboundProxy | None) -> tuple | None:
        if proxy is None:
            return None
        if proxy.type.value == "mtproto":
            # Telethon expects a 3-tuple `(host, port, secret_hex)` together with the
            # MTProxy `connection_class`. Caller must wire the connection on the client.
            return (proxy.host, proxy.port, getattr(proxy, "secret", None) or "")
        proxy_type = socks.SOCKS5 if proxy.type.value == "socks5" else socks.HTTP
        return (
            proxy_type,
            proxy.host,
            proxy.port,
            True,
            proxy.username,
            proxy.password_ref,
        )

    def _session_string_from_blob(self, session_blob: bytes | None) -> str:
        return decrypt_bytes(session_blob).decode("utf-8") if session_blob else ""

    def _export_session(self, client: TelegramClient) -> str:
        return StringSession.save(client.session)

    def build_client(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
    ) -> TelegramClient:
        api_id, api_hash = self._get_api_credentials(account)
        session_string = self._session_string_from_blob(session_blob)
        client_kw: dict = dict(
            session=StringSession(session_string),
            api_id=api_id,
            api_hash=api_hash,
            device_model=profile.device_label,
            system_version=profile.system_version,
            app_version=profile.app_version,
            lang_code=profile.lang_code,
            system_lang_code=profile.system_lang_code or profile.lang_code,
            proxy=self._build_proxy(proxy),
        )
        if proxy is not None and proxy.type.value == "mtproto":
            try:
                from telethon.network.connection.tcpmtproxy import (
                    ConnectionTcpMTProxyRandomizedIntermediate,
                )

                client_kw["connection"] = ConnectionTcpMTProxyRandomizedIntermediate
            except ImportError:
                logger.warning(
                    "Telethon MTProxy connection class missing; falling back"
                )
        sig = inspect.signature(TelegramClient.__init__)
        if (
            "lang_pack" in sig.parameters
            and profile.lang_pack
            and str(profile.lang_pack).strip()
        ):
            client_kw["lang_pack"] = profile.lang_pack
        client = TelegramClient(**client_kw)
        if account.environment == AccountEnvironment.test and not session_string:
            client.session.set_dc(
                self.settings.telegram_test_dc_id,
                self.settings.telegram_test_dc_ip,
                self.settings.telegram_test_dc_port,
            )
        return client

    async def send_login_code(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        proxy: OutboundProxy | None,
        session_blob: bytes | None,
    ) -> TelegramAuthCodeResult:
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        await client.connect()
        try:
            result = await client.send_code_request(account.phone_number)
            session_string = self._export_session(client)
            dc = client.session.dc_id
            server_address = getattr(client.session, "server_address", None)
            port = getattr(client.session, "port", None)
            return TelegramAuthCodeResult(
                phone_code_hash=result.phone_code_hash,
                session_string=session_string,
                dc_id=dc,
                server_address=server_address,
                port=port,
            )
        finally:
            await client.disconnect()

    async def complete_login(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        proxy: OutboundProxy | None,
        session_blob: bytes | None,
        phone_code_hash: str | None,
        code: str | None,
        password: str | None,
    ) -> TelegramAuthCompleteResult:
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        await client.connect()
        try:
            if password:
                try:
                    await client.sign_in(password=password)
                except PasswordHashInvalidError as exc:
                    return TelegramAuthCompleteResult(
                        authorized=False,
                        requires_password=True,
                        session_string=None,
                        dc_id=None,
                        server_address=None,
                        port=None,
                        error=str(exc),
                    )
            else:
                if not phone_code_hash or not code:
                    return TelegramAuthCompleteResult(
                        authorized=False,
                        requires_password=False,
                        session_string=None,
                        dc_id=None,
                        server_address=None,
                        port=None,
                        error="Phone code hash and code are required",
                    )
                try:
                    await client.sign_in(
                        phone=account.phone_number,
                        code=code,
                        phone_code_hash=phone_code_hash,
                    )
                except SessionPasswordNeededError:
                    return TelegramAuthCompleteResult(
                        authorized=False,
                        requires_password=True,
                        session_string=None,
                        dc_id=None,
                        server_address=None,
                        port=None,
                    )
                except (PhoneCodeInvalidError, PhoneCodeExpiredError) as exc:
                    return TelegramAuthCompleteResult(
                        authorized=False,
                        requires_password=False,
                        session_string=None,
                        dc_id=None,
                        server_address=None,
                        port=None,
                        error=str(exc),
                    )

            if not await client.is_user_authorized():
                return TelegramAuthCompleteResult(
                    authorized=False,
                    requires_password=False,
                    session_string=None,
                    dc_id=None,
                    server_address=None,
                    port=None,
                    error="Authorization did not complete",
                )

            return TelegramAuthCompleteResult(
                authorized=True,
                requires_password=False,
                session_string=self._export_session(client),
                dc_id=client.session.dc_id,
                server_address=getattr(client.session, "server_address", None),
                port=getattr(client.session, "port", None),
            )
        finally:
            await client.disconnect()

    async def publish_comment(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
        discussion_entity: str,
        message: str,
        comment_to: int | None,
        reply_to: int | None = None,
    ) -> TelegramPublishResult:
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        async with client:
            result = await humanized_send_message(
                client,
                entity=discussion_entity,
                text=message,
                comment_to=comment_to,
                reply_to=reply_to,
            )
        return TelegramPublishResult(telegram_message_id=str(result.id))

    async def validate_target(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
        channel_entity: str,
    ) -> TelegramTargetValidationResult:
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        async with client:
            entity = await client.get_entity(channel_entity)
            full = await client(GetFullChannelRequest(channel=entity))
            linked_chat_id = getattr(full.full_chat, "linked_chat_id", None)
            if linked_chat_id is None:
                raise RuntimeError("Channel does not have a linked discussion chat")
            linked_entity = await client.get_entity(linked_chat_id)
            return TelegramTargetValidationResult(
                channel_id=str(getattr(entity, "id", channel_entity)),
                channel_title=getattr(entity, "title", None),
                discussion_chat_id=str(linked_chat_id),
                discussion_title=getattr(linked_entity, "title", None),
            )

    async def ping_account(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
    ) -> TelegramPingResult:
        """Lightweight session check via get_me(). Returns id, premium flag, username."""
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        await client.connect()
        try:
            me = await client.get_me()
            return TelegramPingResult(
                user_id=getattr(me, "id", None),
                is_premium=bool(getattr(me, "premium", False)),
                username=getattr(me, "username", None),
            )
        finally:
            await client.disconnect()

    async def fetch_spambot_hint(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
    ) -> str | None:
        """Send /start to @SpamBot and return the latest reply text (best-effort)."""
        client = self.build_client(
            account=account, profile=profile, session_blob=session_blob, proxy=proxy
        )
        await client.connect()
        try:
            await client.send_message("SpamBot", "/start")
            messages = await client.get_messages("SpamBot", limit=1)
            if not messages:
                return None
            return (messages[0].message or "").strip() or None
        except Exception as exc:  # noqa: BLE001
            logger.warning("SpamBot check failed: %s", exc)
            return None
        finally:
            await client.disconnect()
