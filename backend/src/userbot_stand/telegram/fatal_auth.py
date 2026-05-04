"""Classify Telethon RPC errors that indicate a dead or banned session."""

from __future__ import annotations

_FATAL_NAMES = frozenset(
    {
        "AuthKeyUnregisteredError",
        "AuthKeyInvalidError",
        "AuthKeyDuplicatedError",
        "SessionRevokedError",
        "UserDeactivatedError",
        "UserDeactivatedBanError",
    }
)


def is_fatal_session_error(exc: BaseException) -> bool:
    """Return True if the account should be marked revoked / isolated."""
    return type(exc).__name__ in _FATAL_NAMES
