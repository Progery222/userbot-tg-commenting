from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from telethon import TelegramClient
from telethon.sessions import StringSession

from userbot_stand.config import get_settings
from userbot_stand.db.models import (
    Account,
    AccountEnvironment,
    ClientProfile,
    OutboundProxy,
    ProxyType,
)
from userbot_stand.services.security import decrypt_bytes

logger = logging.getLogger(__name__)


class ProxyAdapter:
    """Adapts OutboundProxy to Telethon-compatible proxy tuples.

    Supports both PySocks and python-socks[asyncio] formats.
    """

    @staticmethod
    def to_telethon_tuple(
        proxy: OutboundProxy | None, *, use_python_socks: bool = False
    ) -> tuple[Any, ...] | None:
        if proxy is None:
            return None
        if use_python_socks:
            try:
                from python_socks import ProxyType as PSProxyType

                ps_type = (
                    PSProxyType.SOCKS5
                    if proxy.type == ProxyType.socks5
                    else PSProxyType.HTTP
                )
                return (
                    ps_type,
                    proxy.host,
                    proxy.port,
                    True,
                    proxy.username,
                    proxy.password_ref,
                )
            except ImportError:
                logger.warning(
                    "python-socks not installed, falling back to PySocks format"
                )
                use_python_socks = False
        if not use_python_socks:
            import socks

            proxy_type = socks.SOCKS5 if proxy.type == ProxyType.socks5 else socks.HTTP
            return (
                proxy_type,
                proxy.host,
                proxy.port,
                True,
                proxy.username,
                proxy.password_ref,
            )
        return None


class StickySessionManager:
    """Maintains persistent TelegramClient instances per account with strict proxy affinity.

    Guarantees that reconnections after TCP drops reuse the same proxy,
    preventing IP rotation mid-session and avoiding Telegram security triggers.
    """

    def __init__(self, *, use_python_socks: bool = True) -> None:
        self.settings = get_settings()
        self.use_python_socks = use_python_socks
        self._clients: dict[UUID, TelegramClient] = {}
        self._proxy_map: dict[UUID, OutboundProxy | None] = {}
        self._lock = asyncio.Lock()

    def _session_string_from_blob(self, session_blob: bytes | None) -> str:
        return decrypt_bytes(session_blob).decode("utf-8") if session_blob else ""

    def _get_api_credentials(self, environment: AccountEnvironment) -> tuple[int, str]:
        if environment == AccountEnvironment.test:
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

    def _build_client(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
    ) -> TelegramClient:
        api_id, api_hash = self._get_api_credentials(account.environment)
        session_string = self._session_string_from_blob(session_blob)
        proxy_tuple = ProxyAdapter.to_telethon_tuple(
            proxy, use_python_socks=self.use_python_socks
        )
        client = TelegramClient(
            StringSession(session_string),
            api_id=api_id,
            api_hash=api_hash,
            device_model=profile.device_label,
            system_version=profile.system_version,
            app_version=profile.app_version,
            lang_code=profile.lang_code,
            system_lang_code=profile.system_lang_code or profile.lang_code,
            proxy=proxy_tuple,
            connection_retries=3,
            retry_delay=2,
            timeout=30,
        )
        if account.environment == AccountEnvironment.test and not session_string:
            client.session.set_dc(
                self.settings.telegram_test_dc_id,
                self.settings.telegram_test_dc_ip,
                self.settings.telegram_test_dc_port,
            )
        return client

    async def get_or_create_client(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
        proxy: OutboundProxy | None,
    ) -> TelegramClient:
        async with self._lock:
            existing = self._clients.get(account.id)
            if existing is not None and existing.is_connected():
                stored_proxy = self._proxy_map.get(account.id)
                if stored_proxy == proxy:
                    return existing
                logger.warning(
                    "Proxy mismatch for account %s, discarding stale client", account.id
                )
                await existing.disconnect()
                self._clients.pop(account.id, None)

            client = self._build_client(
                account=account,
                profile=profile,
                session_blob=session_blob,
                proxy=proxy,
            )
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                raise RuntimeError("Stored session is not authorized")

            # StringSession не сохраняет entity-кэш между процессами. Прогрев первой
            # сотней диалогов даёт client'у access_hash для всех каналов/групп, иначе
            # send_message по int-id `-100…` падает с "Cannot find any entity".
            try:
                async for _ in client.iter_dialogs(limit=200):
                    pass
            except Exception:
                logger.exception(
                    "Failed to warm up dialog cache for account %s", account.id
                )

            self._clients[account.id] = client
            self._proxy_map[account.id] = proxy
            logger.info(
                "Sticky client created for account %s via proxy %s",
                account.id,
                proxy.host if proxy else "direct",
            )
            return client

    async def reconnect_client(
        self,
        *,
        account: Account,
        profile: ClientProfile,
        session_blob: bytes | None,
    ) -> TelegramClient:
        """Reconnect strictly through the previously bound proxy (sticky session)."""
        async with self._lock:
            proxy = self._proxy_map.get(account.id)
            old_client = self._clients.pop(account.id, None)
            if old_client is not None:
                try:
                    await old_client.disconnect()
                except Exception:
                    logger.exception(
                        "Error disconnecting old client for account %s", account.id
                    )
            return await self.get_or_create_client(
                account=account,
                profile=profile,
                session_blob=session_blob,
                proxy=proxy,
            )

    async def disconnect(self, account_id: UUID) -> None:
        async with self._lock:
            client = self._clients.pop(account_id, None)
            self._proxy_map.pop(account_id, None)
            if client is not None:
                try:
                    await client.disconnect()
                except Exception:
                    logger.exception(
                        "Error disconnecting client for account %s", account_id
                    )

    async def disconnect_all(self) -> None:
        account_ids = list(self._clients.keys())
        for account_id in account_ids:
            await self.disconnect(account_id)

    async def export_session(self, account_id: UUID) -> str | None:
        client = self._clients.get(account_id)
        if client is None:
            return None
        return StringSession.save(client.session)
