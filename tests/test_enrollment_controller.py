"""Auth-layer tests for EnrollmentController, using a fake EnrollmentService."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from flask import Flask

from app.auth.jwt_utils import encode_token
from app.controllers.enrollment_controller import EnrollmentController

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


class FakeEnrollmentService:
    def __init__(self) -> None:
        self.tuple_response: tuple[dict[str, Any], int] = ({"ok": True}, 200)

    def create_enrollment(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        return self.tuple_response

    def update_grade(
        self, enrollment_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        return self.tuple_response

    def delete_enrollment(self, enrollment_id: int) -> tuple[dict[str, Any], int]:
        return self.tuple_response


def make_token(role: str = "student", student_id: int | None = 1) -> str:
    return encode_token(
        {"user_id": 1, "email": "a@b.com", "role": role, "student_id": student_id}
    )


class EnrollmentControllerAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        app = Flask(__name__)
        app.register_blueprint(EnrollmentController(FakeEnrollmentService()).blueprint)
        self.client = app.test_client()

    def _auth(self, token: str | None) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"} if token else {}

    def test_create_enrollment_without_token_returns_401(self) -> None:
        response = self.client.post("/enrollments", json={})
        self.assertEqual(response.status_code, 401)

    def test_create_enrollment_as_student_returns_403(self) -> None:
        token = make_token(role="student", student_id=1)
        response = self.client.post(
            "/enrollments", headers=self._auth(token), json={}
        )
        self.assertEqual(response.status_code, 403)

    def test_create_enrollment_as_advisor_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        response = self.client.post(
            "/enrollments", headers=self._auth(token), json={}
        )
        self.assertEqual(response.status_code, 200)

    def test_create_enrollment_as_admin_returns_200(self) -> None:
        token = make_token(role="admin", student_id=None)
        response = self.client.post(
            "/enrollments", headers=self._auth(token), json={}
        )
        self.assertEqual(response.status_code, 200)

    def test_update_grade_without_token_returns_401(self) -> None:
        response = self.client.patch("/enrollments/1/grade", json={})
        self.assertEqual(response.status_code, 401)

    def test_update_grade_as_student_returns_403(self) -> None:
        token = make_token(role="student", student_id=1)
        response = self.client.patch(
            "/enrollments/1/grade", headers=self._auth(token), json={}
        )
        self.assertEqual(response.status_code, 403)

    def test_update_grade_as_advisor_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        response = self.client.patch(
            "/enrollments/1/grade", headers=self._auth(token), json={}
        )
        self.assertEqual(response.status_code, 200)

    def test_delete_enrollment_without_token_returns_401(self) -> None:
        response = self.client.delete("/enrollments/1")
        self.assertEqual(response.status_code, 401)

    def test_delete_enrollment_as_student_returns_403(self) -> None:
        token = make_token(role="student", student_id=1)
        response = self.client.delete("/enrollments/1", headers=self._auth(token))
        self.assertEqual(response.status_code, 403)

    def test_delete_enrollment_as_advisor_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        response = self.client.delete("/enrollments/1", headers=self._auth(token))
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
