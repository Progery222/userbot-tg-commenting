from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest

from userbot_stand.db.models import UserRole
from userbot_stand.services import auth


def test_password_round_trip() -> None:
    h = auth.hash_password("s3cret")
    assert h != "s3cret"
    assert auth.verify_password("s3cret", h) is True
    assert auth.verify_password("wrong", h) is False


def test_verify_password_garbage_hash() -> None:
    assert auth.verify_password("x", "not-a-hash") is False


def test_issue_and_decode_token() -> None:
    user = SimpleNamespace(id=uuid4(), username="alice", role=UserRole.operator)
    token = auth.issue_token(user)
    payload = auth.decode_token(token)
    assert payload["username"] == "alice"
    assert payload["role"] == "operator"
    assert payload["sub"] == str(user.id)


def test_token_expires() -> None:
    user = SimpleNamespace(id=uuid4(), username="bob", role=UserRole.viewer)
    token = auth.issue_token(user, ttl=timedelta(seconds=-1))
    with pytest.raises(jwt.ExpiredSignatureError):
        auth.decode_token(token)


def test_role_hierarchy_at_least() -> None:
    admin = auth.CurrentUser(id=None, username="a", role=UserRole.admin)
    op = auth.CurrentUser(id=None, username="o", role=UserRole.operator)
    viewer = auth.CurrentUser(id=None, username="v", role=UserRole.viewer)

    assert admin.at_least(UserRole.admin)
    assert admin.at_least(UserRole.operator)
    assert admin.at_least(UserRole.viewer)

    assert op.at_least(UserRole.operator)
    assert op.at_least(UserRole.viewer)
    assert not op.at_least(UserRole.admin)

    assert viewer.at_least(UserRole.viewer)
    assert not viewer.at_least(UserRole.operator)
    assert not viewer.at_least(UserRole.admin)


def test_decode_rejects_token_signed_with_other_key() -> None:
    bogus = jwt.encode(
        {"sub": "x", "username": "x", "role": "admin", "exp": 9999999999},
        "different-secret",
        algorithm="HS256",
    )
    with pytest.raises(jwt.PyJWTError):
        auth.decode_token(bogus)
