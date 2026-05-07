import base64
import hashlib
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Depends, Header, HTTPException, status

from userbot_stand.config import Settings, get_settings

# Blob version markers — prepended to every new ciphertext for forward-safe rotation.
_VERSION_FERNET = b"\x01"
_VERSION_GCM = b"\x02"
_GCM_NONCE_SIZE = 12


def _derive_fernet_key(raw_key: str) -> bytes:
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _derive_aes_key(raw_key: str) -> bytes:
    return hashlib.sha256(raw_key.encode("utf-8")).digest()


def get_fernet(settings: Settings | None = None) -> Fernet:
    active_settings = settings or get_settings()
    return Fernet(_derive_fernet_key(active_settings.session_encryption_key))


def get_aesgcm(settings: Settings | None = None) -> AESGCM:
    active_settings = settings or get_settings()
    return AESGCM(_derive_aes_key(active_settings.session_encryption_key))


def encrypt_bytes(payload: bytes) -> bytes:
    """Encrypt with AES-256-GCM and prefix a version byte."""
    aes = get_aesgcm()
    nonce = os.urandom(_GCM_NONCE_SIZE)
    ct = aes.encrypt(nonce, payload, associated_data=None)
    return _VERSION_GCM + nonce + ct


def decrypt_bytes(payload: bytes) -> bytes:
    """Decrypt blob, transparently handling legacy Fernet and current AES-GCM formats."""
    if not payload:
        return b""
    head = payload[:1]
    if head == _VERSION_GCM:
        nonce = payload[1 : 1 + _GCM_NONCE_SIZE]
        ct = payload[1 + _GCM_NONCE_SIZE :]
        return get_aesgcm().decrypt(nonce, ct, associated_data=None)
    if head == _VERSION_FERNET:
        return get_fernet().decrypt(payload[1:])
    return get_fernet().decrypt(payload)


async def require_admin_token(
    x_admin_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin token")

