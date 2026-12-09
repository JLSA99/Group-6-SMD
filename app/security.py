"""Who is asking? A signed token that proves which user is signed in.

Shared by every module (like app/database.py), so each one can protect its own personal data
without calling the users module. Only the standard library is used, so no new dependency.

How it works:
1. Sign-up and login (users module) give the browser a token: create_token(user_id).
2. The browser sends it in every request: "Authorization: Bearer <token>".
3. A module that has personal data asks for the user with `Depends(current_user_id)` and checks
   that the data it is asked for belongs to that user with `check_user(...)`.

The token is "<payload>.<signature>". The payload has the user id and an expiry date. The
signature is an HMAC-SHA256 of the payload with SECRET_KEY, so nobody can change the user id
without the key.
"""

import base64
import hashlib
import hmac
import json
import time

from fastapi import Header, HTTPException

from app import config

# A token is valid for 7 days. After that the user signs in again.
TOKEN_LIFETIME_SECONDS = 7 * 24 * 3600


def _sign(payload: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def create_token(user_id: int, now: float | None = None) -> str:
    """A signed token for this user, valid for TOKEN_LIFETIME_SECONDS."""
    expires = int((time.time() if now is None else now) + TOKEN_LIFETIME_SECONDS)
    body = json.dumps({"sub": user_id, "exp": expires}).encode()
    payload = base64.urlsafe_b64encode(body).decode().rstrip("=")
    return f"{payload}.{_sign(payload)}"


def read_token(token: str, now: float | None = None) -> int | None:
    """The user id inside a token, or None if it is wrong, changed or expired."""
    try:
        payload, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(payload)):
            return None
        padded = payload + "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded))
        if data["exp"] < (time.time() if now is None else now):
            return None
        return int(data["sub"])
    except (ValueError, KeyError, TypeError):
        return None


def current_user_id(authorization: str | None = Header(default=None)) -> int:
    """FastAPI dependency: the id of the signed-in user, or 401 if there is no valid token.

    Use it in a route as `me: int = Depends(current_user_id)`.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401, detail="Sign in first", headers={"WWW-Authenticate": "Bearer"}
        )
    user_id = read_token(authorization.removeprefix("Bearer ").strip())
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Your session has expired. Sign in again",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id


def check_user(me: int, user_id: int) -> None:
    """403 unless the data asked for (user_id) belongs to the signed-in user (me)."""
    if me != user_id:
        raise HTTPException(status_code=403, detail="This is not your data")
