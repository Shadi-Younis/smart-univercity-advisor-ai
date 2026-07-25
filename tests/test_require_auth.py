"""Unit tests for the @require_auth Flask decorator."""

from __future__ import annotations

import os
import time
import unittest
from unittest.mock import patch

import jwt as pyjwt
from flask import Flask, g, jsonify

from app.auth.decorators import require_auth
from app.auth.jwt_utils import encode_token
from app.auth.server_boot import override_server_boot_id

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


def build_app() -> Flask:
    app = Flask(__name__)

    @app.route("/protected")
    @require_auth
    def protected():
        return jsonify(g.current_user), 200

    return app


class RequireAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)
        self.client = build_app().test_client()

    def test_missing_header_returns_401(self) -> None:
        response = self.client.get("/protected")
        self.assertEqual(response.status_code, 401)
        self.assertIn("error", response.get_json())

    def test_malformed_header_returns_401(self) -> None:
        response = self.client.get(
            "/protected", headers={"Authorization": "Token abc"}
        )
        self.assertEqual(response.status_code, 401)
        missing_header_message = response.get_json()["error"]

        no_header_response = self.client.get("/protected")
        self.assertEqual(missing_header_message, no_header_response.get_json()["error"])

    def test_invalid_signature_token_returns_401_with_distinct_message(self) -> None:
        response = self.client.get(
            "/protected", headers={"Authorization": "Bearer not-a-token"}
        )
        self.assertEqual(response.status_code, 401)
        invalid_message = response.get_json()["error"]

        no_header_message = self.client.get("/protected").get_json()["error"]
        self.assertNotEqual(invalid_message, no_header_message)

    def test_expired_token_returns_401_with_distinct_message(self) -> None:
        expired = pyjwt.encode(
            {"user_id": 1, "exp": time.time() - 10}, TEST_SECRET, algorithm="HS256"
        )
        response = self.client.get(
            "/protected", headers={"Authorization": f"Bearer {expired}"}
        )
        self.assertEqual(response.status_code, 401)
        expired_message = response.get_json()["error"]

        invalid_message = self.client.get(
            "/protected", headers={"Authorization": "Bearer not-a-token"}
        ).get_json()["error"]
        self.assertNotEqual(expired_message, invalid_message)

    def test_valid_token_attaches_current_user_and_calls_view(self) -> None:
        token = encode_token(
            {
                "user_id": 1,
                "email": "a@b.com",
                "role": "student",
                "student_id": 5,
            }
        )
        response = self.client.get(
            "/protected", headers={"Authorization": f"Bearer {token}"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"user_id": 1, "email": "a@b.com", "role": "student", "student_id": 5},
        )

    def test_valid_staff_token_has_null_student_id(self) -> None:
        token = encode_token(
            {
                "user_id": 2,
                "email": "staff@b.com",
                "role": "advisor",
                "student_id": None,
            }
        )
        response = self.client.get(
            "/protected", headers={"Authorization": f"Bearer {token}"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["student_id"])

    def test_token_from_previous_backend_boot_returns_401(self) -> None:
        with override_server_boot_id("boot-before-restart"):
            token = encode_token(
                {
                    "user_id": 1,
                    "email": "a@b.com",
                    "role": "student",
                    "student_id": 5,
                }
            )

        with override_server_boot_id("boot-after-restart"):
            response = self.client.get(
                "/protected",
                headers={"Authorization": f"Bearer {token}"},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"error": "Token is invalid"})


if __name__ == "__main__":
    unittest.main()
