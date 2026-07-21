from __future__ import annotations

import time
from typing import Any

import jwt

from app.config.settings import get_jwt_secret

ALGORITHM = "HS256"
TOKEN_LIFETIME_SECONDS = 24 * 60 * 60


class TokenExpiredError(Exception):
    """Raised when a JWT's exp claim is in the past."""


class TokenInvalidError(Exception):
    """Raised when a JWT is malformed, unsigned, or signed with the wrong secret."""


def encode_token(payload: dict[str, Any]) -> str:
    """Encode payload as a signed JWT that expires 24 hours from now."""
    claims = dict(payload)
    claims["exp"] = time.time() + TOKEN_LIFETIME_SECONDS
    return jwt.encode(claims, get_jwt_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT, raising TokenExpiredError or TokenInvalidError."""
    try:
        return jwt.decode(token, get_jwt_secret(), algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as error:
        raise TokenExpiredError("token has expired") from error
    except jwt.InvalidTokenError as error:
        raise TokenInvalidError("token is invalid") from error
