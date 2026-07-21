"""Auth-layer tests for StudentController, using a fake StudentService."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from flask import Flask

from app.auth.jwt_utils import encode_token
from app.controllers.student_controller import StudentController

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


class FakeStudentService:
    def __init__(self) -> None:
        self.profile = {"student_id": 1, "name": "Ada"}
        self.summary = {"student_id": 1, "current_gpa": 90}
        self.available_courses = [{"id": 1}]
        self.tuple_response: tuple[dict[str, Any], int] = (
            {"student_id": 1, "ok": True},
            200,
        )

    def get_student_profile(self, student_id: int) -> dict[str, Any] | None:
        return self.profile

    def get_academic_summary(self, student_id: int) -> dict[str, Any] | None:
        return self.summary

    def get_available_courses(self, student_id: int) -> list[dict[str, Any]] | None:
        return self.available_courses

    def get_course_recommendations(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        return self.tuple_response

    def build_semester_plan(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        return self.tuple_response

    def analyze_risk(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        return self.tuple_response


def make_token(role: str = "student", student_id: int | None = 1) -> str:
    return encode_token(
        {"user_id": 1, "email": "a@b.com", "role": role, "student_id": student_id}
    )


class StudentControllerAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        app = Flask(__name__)
        app.register_blueprint(StudentController(FakeStudentService()).blueprint)
        self.client = app.test_client()

    def _get(self, path: str, token: str | None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.get(path, headers=headers)

    def _post(self, path: str, token: str | None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.post(path, headers=headers, json={})

    # GET /students/<id>/profile
    def test_profile_without_token_returns_401(self) -> None:
        self.assertEqual(self._get("/students/1/profile", None).status_code, 401)

    def test_profile_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(self._get("/students/1/profile", token).status_code, 403)

    def test_profile_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(self._get("/students/1/profile", token).status_code, 200)

    def test_profile_advisor_token_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        self.assertEqual(self._get("/students/1/profile", token).status_code, 200)

    def test_profile_admin_token_returns_200(self) -> None:
        token = make_token(role="admin", student_id=None)
        self.assertEqual(self._get("/students/1/profile", token).status_code, 200)

    # GET /students/<id>/academic-summary
    def test_academic_summary_without_token_returns_401(self) -> None:
        self.assertEqual(
            self._get("/students/1/academic-summary", None).status_code, 401
        )

    def test_academic_summary_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(
            self._get("/students/1/academic-summary", token).status_code, 403
        )

    def test_academic_summary_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(
            self._get("/students/1/academic-summary", token).status_code, 200
        )

    # GET /students/<id>/available-courses
    def test_available_courses_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(
            self._get("/students/1/available-courses", token).status_code, 403
        )

    def test_available_courses_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(
            self._get("/students/1/available-courses", token).status_code, 200
        )

    # POST /students/<id>/course-recommendations
    def test_course_recommendations_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(
            self._post("/students/1/course-recommendations", token).status_code, 403
        )

    def test_course_recommendations_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(
            self._post("/students/1/course-recommendations", token).status_code, 200
        )

    # POST /students/<id>/semester-plan
    def test_semester_plan_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(
            self._post("/students/1/semester-plan", token).status_code, 403
        )

    def test_semester_plan_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(
            self._post("/students/1/semester-plan", token).status_code, 200
        )

    # POST /students/<id>/risk-analysis
    def test_risk_analysis_other_students_token_returns_403(self) -> None:
        token = make_token(role="student", student_id=2)
        self.assertEqual(
            self._post("/students/1/risk-analysis", token).status_code, 403
        )

    def test_risk_analysis_own_token_returns_200(self) -> None:
        token = make_token(role="student", student_id=1)
        self.assertEqual(
            self._post("/students/1/risk-analysis", token).status_code, 200
        )

    def test_risk_analysis_advisor_token_returns_200(self) -> None:
        token = make_token(role="advisor", student_id=None)
        self.assertEqual(
            self._post("/students/1/risk-analysis", token).status_code, 200
        )


if __name__ == "__main__":
    unittest.main()
