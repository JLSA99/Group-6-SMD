"""The login token: who is asking (app/security.py)."""

import pytest
from fastapi import HTTPException

from app import security


def test_a_token_gives_back_its_user():
    assert security.read_token(security.create_token(7)) == 7


def test_a_changed_token_is_refused():
    payload, signature = security.create_token(7).split(".")
    other_payload, _ = security.create_token(8).split(".")
    # Another user id with the signature of the first one: the signature does not match.
    assert security.read_token(f"{other_payload}.{signature}") is None
    assert security.read_token(f"{payload}.{'0' * len(signature)}") is None


def test_a_token_signed_with_another_secret_is_refused(monkeypatch):
    token = security.create_token(7)
    monkeypatch.setattr(security.config, "SECRET_KEY", "another-secret")
    assert security.read_token(token) is None


def test_an_expired_token_is_refused():
    token = security.create_token(7, now=1_000_000)
    assert security.read_token(token, now=1_000_000 + security.TOKEN_LIFETIME_SECONDS - 1) == 7
    assert security.read_token(token, now=1_000_000 + security.TOKEN_LIFETIME_SECONDS + 1) is None


@pytest.mark.parametrize("garbage", ["", "abc", "a.b", "a.b.c", "....", "not a token"])
def test_garbage_is_refused(garbage):
    assert security.read_token(garbage) is None


def test_current_user_id_needs_a_bearer_token():
    for header in [None, "", "Basic abc", "Bearer ", "Bearer garbage"]:
        with pytest.raises(HTTPException) as error:
            security.current_user_id(header)
        assert error.value.status_code == 401
    assert security.current_user_id(f"Bearer {security.create_token(3)}") == 3


def test_check_user_only_lets_the_owner_through():
    security.check_user(3, 3)
    with pytest.raises(HTTPException) as error:
        security.check_user(3, 4)
    assert error.value.status_code == 403
