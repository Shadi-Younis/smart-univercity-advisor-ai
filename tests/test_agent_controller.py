"""Auth-layer tests for AgentController, using a fake AgentService."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from flask import Flask

from app.auth.jwt_utils import encode_token
from app.controllers.agent_controller import AgentController

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


class FakeAgentService:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.response: tuple[dict[str, Any], int] = (
            {"answer": "ok", "status": "ok"},
            200,
        )

    def handle_query(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        self.calls.append(data)
        return self.response


def make_token(role: str = "student", student_id: int | None = 1) -> str:
    return encode_token(
        {"user_id": 1, "email": "a@b.com", "role": role, "student_id": student_id}
    )


class AgentControllerAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.agent_service = FakeAgentService()
        app = Flask(__name__)
        app.register_blueprint(AgentController(self.agent_service).blueprint)
        self.client = app.test_client()

    def _post(self, body: dict[str, Any], token: str | None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.post("/agent/query", headers=headers, json=body)

    def test_without_token_calls_service_and_returns_200(self) -> None:
        response = self._post({"student_id": 1, "message": "hi"}, None)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.agent_service.calls), 1)

    def test_querying_another_students_id_calls_service_and_returns_200(
        self,
    ) -> None:
        token = make_token(role="student", student_id=1)
        response = self._post({"student_id": 2, "message": "hi"}, token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.agent_service.calls), 1)

    def test_student_querying_own_id_calls_service_and_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        response = self._post({"student_id": 1, "message": "hi"}, token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.agent_service.calls, [{"student_id": 1, "message": "hi"}])

    def test_advisor_querying_any_students_id_calls_service_and_returns_200(
        self,
    ) -> None:
        token = make_token(role="advisor", student_id=None)
        response = self._post({"student_id": 999, "message": "hi"}, token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.agent_service.calls), 1)

    def test_missing_student_id_is_passed_through_to_service_for_validation(
        self,
    ) -> None:
        self.agent_service.response = ({"error": "student_id is required"}, 400)
        token = make_token(role="student", student_id=1)
        response = self._post({"message": "hi"}, token)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.agent_service.calls), 1)


if __name__ == "__main__":
    unittest.main()
