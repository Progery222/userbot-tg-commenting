"""JWT-based RBAC.

Roles (ascending privilege): `viewer` < `operator` < `admin`. The legacy
`X-Admin-Token` header is accepted as a synthetic admin user so existing
integrations keep working until everyone migrates to JWT.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from userbot_stand.api.deps import DBSessionDep
from userbot_stand.config import Settings, get_settings
from userbot_stand.db.models import AdminUser, UserRole

_ph = PasswordHasher()
_JWT_ALG = "HS256"
_DEFAULT_TTL = timedelta(hours=12)
_ROLE_PRIORITY = {UserRole.viewer: 0, UserRole.operator: 1, UserRole.admin: 2}


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


@dataclass(frozen=True)
class CurrentUser:
    id: UUID | None
    username: str
    role: UserRole

    def at_least(self, required: UserRole) -> bool:
        return _ROLE_PRIORITY[self.role] >= _ROLE_PRIORITY[required]


def _jwt_secret(settings: Settings) -> str:
    return settings.session_encryption_key  # reuse existing secret material


def issue_token(user: AdminUser, ttl: timedelta = _DEFAULT_TTL) -> str:
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role.value,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int((datetime.now(timezone.utc) + ttl).timestamp()),
    }
    return jwt.encode(payload, _jwt_secret(get_settings()), algorithm=_JWT_ALG)


def decode_token(token: str) -> dict:
    return jwt.decode(token, _jwt_secret(get_settings()), algorithms=[_JWT_ALG])


async def authenticate(
    session: AsyncSession, username: str, password: str
) -> AdminUser | None:
    res = await session.execute(
        select(AdminUser).where(AdminUser.username == username, AdminUser.is_active.is_(True))
    )
    user = res.scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


async def get_current_user(
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = DBSessionDep,
) -> CurrentUser:
    # Legacy escape-hatch: anyone with the configured ADMIN_TOKEN is treated as admin.
    if x_admin_token and x_admin_token == settings.admin_token:
        return CurrentUser(id=None, username="admin-token", role=UserRole.admin)

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}") from exc
    role_raw = payload.get("role")
    try:
        role = UserRole(role_raw)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid role claim") from exc

    user_id = payload.get("sub")
    if user_id:
        try:
            uid = UUID(str(user_id))
            db_user = await session.get(AdminUser, uid)
            if db_user is None or not db_user.is_active:
                raise HTTPException(status_code=401, detail="User disabled")
        except ValueError:
            pass
    return CurrentUser(
        id=UUID(str(user_id)) if user_id else None,
        username=str(payload.get("username", "")),
        role=role,
    )


def require_role(min_role: UserRole):
    async def dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.at_least(min_role):
            raise HTTPException(
                status_code=403, detail=f"Requires role>={min_role.value}"
            )
        return user

    return dep
