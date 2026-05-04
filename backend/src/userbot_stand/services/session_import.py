"""Import Telethon sessions from SQLite .session files or string exports."""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.sessions import SQLiteSession, StringSession

from userbot_stand.db.models import (
    Account,
    AccountEnvironment,
    AccountSession,
    AccountStatus,
    AuthStep,
    ClientProfile,
    SystemEventType,
    utcnow,
)
from userbot_stand.services import control_plane
from userbot_stand.services.security import encrypt_bytes

logger = logging.getLogger(__name__)


async def import_string_session(
    session: AsyncSession,
    *,
    label: str,
    phone_number: str,
    session_str: str,
    environment: AccountEnvironment,
    telegram_api_id: int | None,
    telegram_api_hash: str | None,
    device_label: str,
    system_version: str,
    app_version: str,
    lang_code: str = "en",
) -> Account:
    """Create account from Telethon StringSession export."""
    acc = Account(
        label=label,
        phone_number=phone_number,
        environment=environment,
        status=AccountStatus.connected,
    )
    if telegram_api_id and telegram_api_hash:
        acc.telegram_api_id = telegram_api_id
        acc.telegram_api_hash_enc = encrypt_bytes(telegram_api_hash.encode("utf-8"))
    session.add(acc)
    await session.flush()
    session.add(
        AccountSession(
            account_id=acc.id,
            session_blob=encrypt_bytes(session_str.encode("utf-8")),
            session_format="telethon_string",
            auth_step=AuthStep.authorized,
        )
    )
    session.add(
        ClientProfile(
            account_id=acc.id,
            app_version=app_version,
            system_version=system_version,
            device_label=device_label,
            lang_code=lang_code,
            system_lang_code=lang_code,
        )
    )
    acc.last_seen_at = utcnow()
    await session.flush()
    await control_plane.log_event(
        session,
        event_type=SystemEventType.auth_completed,
        message=f"Imported string session for {label}",
        entity_type="account",
        entity_id=str(acc.id),
    )
    await session.commit()
    await session.refresh(acc)
    await control_plane.lock_client_profile(session, acc.id)
    return acc


async def import_sqlite_session_file(
    session: AsyncSession,
    *,
    file_path: str,
    label: str,
    environment: AccountEnvironment,
    telegram_api_id: int,
    telegram_api_hash: str,
    device_label: str,
    system_version: str,
    app_version: str,
    lang_code: str = "en",
) -> Account:
    """Read a Telethon .session SQLite file, verify auth, and persist StringSession."""
    client = TelegramClient(
        SQLiteSession(file_path), telegram_api_id, telegram_api_hash
    )
    await client.connect()
    try:
        if not await client.is_user_authorized():
            msg = "SQLite session is not authorized"
            raise ValueError(msg)
        me = await client.get_me()
        session_str = StringSession.save(client.session)
        phone = ""
        if me and me.phone:
            p = str(me.phone)
            phone = p if p.startswith("+") else f"+{p}"
    finally:
        await client.disconnect()
    if not phone:
        phone = "+unknown"
    return await import_string_session(
        session,
        label=label,
        phone_number=phone,
        session_str=session_str,
        environment=environment,
        telegram_api_id=telegram_api_id,
        telegram_api_hash=telegram_api_hash,
        device_label=device_label,
        system_version=system_version,
        app_version=app_version,
        lang_code=lang_code,
    )


def materialize_upload_to_temp(data: bytes, suffix: str) -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    Path(path).write_bytes(data)
    return path
