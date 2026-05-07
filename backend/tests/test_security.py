import base64
import hashlib

import pytest
from cryptography.fernet import Fernet

from userbot_stand.services.security import (
    _VERSION_FERNET,
    _VERSION_GCM,
    decrypt_bytes,
    encrypt_bytes,
)


@pytest.mark.asyncio
async def test_encrypt_uses_gcm_version_byte() -> None:
    blob = encrypt_bytes(b"payload")
    assert blob[:1] == _VERSION_GCM
    assert decrypt_bytes(blob) == b"payload"


@pytest.mark.asyncio
async def test_decrypt_legacy_fernet_with_version_marker() -> None:
    """Blob written by an older release: \\x01 + raw fernet token must still decrypt."""
    from userbot_stand.config import get_settings

    raw_key = get_settings().session_encryption_key
    fkey = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode()).digest())
    token = Fernet(fkey).encrypt(b"legacy-payload")
    legacy_blob = _VERSION_FERNET + token
    assert decrypt_bytes(legacy_blob) == b"legacy-payload"


@pytest.mark.asyncio
async def test_decrypt_legacy_fernet_without_marker() -> None:
    """Pure fernet token (no version byte) — earliest format must still work."""
    from userbot_stand.config import get_settings

    raw_key = get_settings().session_encryption_key
    fkey = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode()).digest())
    token = Fernet(fkey).encrypt(b"oldest-payload")
    assert decrypt_bytes(token) == b"oldest-payload"


@pytest.mark.asyncio
async def test_decrypt_empty_returns_empty() -> None:
    assert decrypt_bytes(b"") == b""


@pytest.mark.asyncio
async def test_encrypt_uses_unique_nonce() -> None:
    a = encrypt_bytes(b"same-payload")
    b = encrypt_bytes(b"same-payload")
    assert a != b
    assert decrypt_bytes(a) == decrypt_bytes(b) == b"same-payload"
