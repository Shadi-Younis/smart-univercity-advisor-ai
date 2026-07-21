"""Unit tests for AuthController routing, using a fake AuthService."""

from __future__ import annotations

import unittest
from typing import Any

from flask import Flask

from app.controllers.auth_controller import AuthController


class FakeAuthService:
    def __init__(self) -> None:
        self.register_calls: list[dict[str, Any]] = []
        self.login_calls: list[dict[str, Any]] = []
        self.register_response: tuple[dict[str, Any], int] = (
            {"user": {"id": 1}},
            201,
        )
        self.login_response: tuple[dict[str, Any], int] = (
            {"token": "abc", "user": {"id": 1}},
            200,
        )

    def register(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self.register_calls.append(data)
        return self.register_response

    def login(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self.login_calls.append(data)
        return self.login_response


class AuthControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.auth_service = FakeAuthService()
        app = Flask(__name__)
        app.register_blueprint(AuthController(self.auth_service).blueprint)
        self.client = app.test_client()

    def test_register_route_delegates_to_service_and_returns_its_status(self) -> None:
        payload = {"name": "Ada", "email": "ada@example.com", "password": "x" * 8}
        response = self.client.post("/auth/register", json=payload)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {"user": {"id": 1}})
        self.assertEqual(self.auth_service.register_calls, [payload])

    def test_login_route_delegates_to_service_and_returns_its_status(self) -> None:
        payload = {"email": "ada@example.com", "password": "x" * 8}
        response = self.client.post("/auth/login", json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"token": "abc", "user": {"id": 1}})
        self.assertEqual(self.auth_service.login_calls, [payload])

    def test_login_failure_status_is_forwarded(self) -> None:
        self.auth_service.login_response = (
            {"error": "Invalid email or password"},
            401,
        )
        response = self.client.post(
            "/auth/login", json={"email": "x@x.com", "password": "wrong"}
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"error": "Invalid email or password"})


if __name__ == "__main__":
    unittest.main()
