import base64
import hashlib

from cryptography.fernet import Fernet
from fastapi import Depends, Header, HTTPException, status

from userbot_stand.config import Settings, get_settings


def _derive_fernet_key(raw_key: str) -> bytes:
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet(settings: Settings | None = None) -> Fernet:
    active_settings = settings or get_settings()
    return Fernet(_derive_fernet_key(active_settings.session_encryption_key))


def encrypt_bytes(payload: bytes) -> bytes:
    return get_fernet().encrypt(payload)


def decrypt_bytes(payload: bytes) -> bytes:
    return get_fernet().decrypt(payload)


async def require_admin_token(
    x_admin_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin token")

