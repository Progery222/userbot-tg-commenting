from __future__ import annotations

import functools
import inspect
import logging

from typing import Any, Awaitable, Callable, TypeVar

from telethon.errors.rpcerrorlist import FloodPremiumWaitError, FloodWaitError

from userbot_stand.db.models import AccountStatus, CooldownScope
from userbot_stand.db.session import SessionLocal
from userbot_stand.services.control_plane import (
    create_cooldown,
    get_account,
    release_expired_cooldowns,
)

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Awaitable[Any]])


class AccountCooldownError(Exception):
    """Raised when an account is globally cooldown-blocked."""

    def __init__(self, account_id: str, cooldown_until: str) -> None:
        self.account_id = account_id
        self.cooldown_until = cooldown_until
        super().__init__(f"Account {account_id} is on cooldown until {cooldown_until}")


async def _is_account_cooldown(account_id: Any) -> bool:
    async with SessionLocal() as session:
        await release_expired_cooldowns(session)
        account = await get_account(session, account_id)
        return account.status == AccountStatus.cooldown


def telethon_flood_guard(
    *,
    scope: CooldownScope = CooldownScope.global_,
    on_cooldown: Callable[
        [Any, FloodWaitError | FloodPremiumWaitError], Awaitable[None]
    ]
    | None = None,
) -> Callable[[F], F]:
    """Decorator for async functions that call Telegram API.

    Intercepts FloodWaitError / FloodPremiumWaitError, extracts e.seconds,
    updates account status to cooldown in the database, and re-raises a
    AccountCooldownError so the caller can defer work and free the event loop.

    Args:
        scope: Cooldown scope (global, send_message, join, comment).
        on_cooldown: Optional async callback(account_id, exc) invoked after cooldown is recorded.
    """

    def decorator(func: F) -> F:
        if inspect.isasyncgenfunction(func):
            raise TypeError("telethon_flood_guard does not support async generators")

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Heuristic: try to find account_id in args/kwargs
            account_id = kwargs.get("account_id")
            if account_id is None and args:
                account_id = getattr(args[0], "account_id", None) or getattr(
                    args[0], "id", None
                )

            if account_id is not None:
                is_cooldown = await _is_account_cooldown(account_id)
                if is_cooldown:
                    raise AccountCooldownError(str(account_id), "active")

            try:
                return await func(*args, **kwargs)
            except (FloodWaitError, FloodPremiumWaitError) as exc:
                wait_seconds = int(getattr(exc, "seconds", 0))
                logger.warning(
                    "FloodWait caught in %s for account %s: %ds (scope=%s)",
                    func.__name__,
                    account_id,
                    wait_seconds,
                    scope.value,
                )
                if account_id is not None:
                    async with SessionLocal() as session:
                        await create_cooldown(
                            session,
                            account_id=account_id,
                            scope=scope,
                            wait_seconds=wait_seconds,
                            source_error=str(exc),
                        )
                        if on_cooldown is not None:
                            try:
                                await on_cooldown(account_id, exc)
                            except Exception:
                                logger.exception("on_cooldown callback failed")
                raise AccountCooldownError(
                    str(account_id), f"now+{wait_seconds}s"
                ) from exc

        return wrapper  # type: ignore[return-value]

    return decorator


class TelethonRateLimiter:
    """Middleware-style wrapper around a TelegramClient method call.

    Example:
        limiter = TelethonRateLimiter()
        result = await limiter.call(client.send_message, entity, message, account_id=aid)
    """

    def __init__(self) -> None:
        self._cooldown_accounts: set[str] = set()

    async def call(
        self,
        coro: Callable[..., Awaitable[Any]],
        *args: Any,
        account_id: Any | None = None,
        scope: CooldownScope = CooldownScope.global_,
        **kwargs: Any,
    ) -> Any:
        if account_id is not None:
            is_cooldown = await _is_account_cooldown(account_id)
            if is_cooldown:
                raise AccountCooldownError(str(account_id), "active")
        try:
            return await coro(*args, **kwargs)
        except (FloodWaitError, FloodPremiumWaitError) as exc:
            wait_seconds = int(getattr(exc, "seconds", 0))
            logger.warning(
                "FloodWait in rate-limiter call for account %s: %ds (scope=%s)",
                account_id,
                wait_seconds,
                scope.value,
            )
            if account_id is not None:
                async with SessionLocal() as session:
                    await create_cooldown(
                        session,
                        account_id=account_id,
                        scope=scope,
                        wait_seconds=wait_seconds,
                        source_error=str(exc),
                    )
            raise AccountCooldownError(str(account_id), f"now+{wait_seconds}s") from exc
