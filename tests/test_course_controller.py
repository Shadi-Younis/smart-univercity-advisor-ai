"""Auth-layer tests for CourseController, using a fake CourseService."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from flask import Flask

from app.auth.jwt_utils import encode_token
from app.controllers.course_controller import CourseController

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


class FakeCourseService:
    def __init__(self) -> None:
        self.courses = [{"id": 1, "code": "CS101"}]
        self.course_details_by_id = {1: {"id": 1, "code": "CS101"}}

    def get_courses(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        return self.courses

    def get_course_details(self, course_id: int) -> dict[str, Any] | None:
        return self.course_details_by_id.get(course_id)


def make_token(role: str = "student", student_id: int | None = 1) -> str:
    return encode_token(
        {"user_id": 1, "email": "a@b.com", "role": role, "student_id": student_id}
    )


class CourseControllerAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        app = Flask(__name__)
        app.register_blueprint(CourseController(FakeCourseService()).blueprint)
        self.client = app.test_client()

    def test_get_courses_without_token_returns_200(self) -> None:
        response = self.client.get("/courses")
        self.assertEqual(response.status_code, 200)

    def test_get_courses_with_valid_student_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        response = self.client.get(
            "/courses", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)

    def test_get_course_details_without_token_returns_200(self) -> None:
        response = self.client.get("/courses/1/details")
        self.assertEqual(response.status_code, 200)

    def test_get_course_details_with_valid_advisor_token_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        response = self.client.get(
            "/courses/1/details", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
