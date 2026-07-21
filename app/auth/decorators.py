from __future__ import annotations

import functools
from typing import Any, Callable

from flask import g, jsonify, request

from app.auth.jwt_utils import TokenExpiredError, TokenInvalidError, decode_token

BEARER_PREFIX = "Bearer "


def require_auth(view_func: Callable) -> Callable:
    """Require a valid `Authorization: Bearer <token>` header.

    On success, attaches flask.g.current_user = {"user_id", "email", "role",
    "student_id"} and calls the wrapped view. On failure, returns a 401 JSON
    error distinguishing a missing/malformed header from an expired token
    from an invalid/tampered token.
    """

    @functools.wraps(view_func)
    def wrapper(*args: Any, **kwargs: Any):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith(BEARER_PREFIX):
            return jsonify({"error": "Missing or malformed Authorization header"}), 401

        token = auth_header[len(BEARER_PREFIX):].strip()
        if not token:
            return jsonify({"error": "Missing or malformed Authorization header"}), 401

        try:
            payload = decode_token(token)
        except TokenExpiredError:
            return jsonify({"error": "Token has expired"}), 401
        except TokenInvalidError:
            return jsonify({"error": "Token is invalid"}), 401

        g.current_user = {
            "user_id": payload.get("user_id"),
            "email": payload.get("email"),
            "role": payload.get("role"),
            "student_id": payload.get("student_id"),
        }

        return view_func(*args, **kwargs)

    return wrapper
