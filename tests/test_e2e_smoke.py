"""End-to-end smoke test for the full auth flow, using Flask's test client.

Wires AuthController (with fake user/student repositories), StudentController,
and EnrollmentController (with fake services) into one Flask app -- no live
DB/Docker needed -- and drives: register -> login -> receive token -> call a
student-scoped endpoint for yourself (200) -> call the same endpoint for a
different student_id (403) -> call an enrollment write endpoint as this
student (403).
"""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from flask import Flask

from app.controllers.auth_controller import AuthController
from app.controllers.enrollment_controller import EnrollmentController
from app.controllers.student_controller import StudentController
from app.services.auth_service import AuthService

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"


class FakeUserRepository:
    def __init__(self) -> None:
        self.users_by_email: dict[str, dict[str, Any]] = {}
        self._next_id = 1

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        user = self.users_by_email.get(email)
        return dict(user) if user else None

    def create(
        self, name: str, email: str, password_hash: str, role: str
    ) -> dict[str, Any]:
        record = {
            "id": self._next_id,
            "name": name,
            "email": email,
            "password_hash": password_hash,
            "role": role,
            "created_at": "2026-01-01T00:00:00",
        }
        self._next_id += 1
        self.users_by_email[email] = record
        return {k: v for k, v in record.items() if k != "password_hash"}

    def create_student_user(
        self, name: str, email: str, password_hash: str, role: str
    ) -> dict[str, Any]:
        user = self.create(name, email, password_hash, role)
        student = self.student_repository.create_for_user(user["id"])
        user["student_id"] = student["id"]
        return user


class FakeStudentRepository:
    def __init__(self) -> None:
        self.students_by_user_id: dict[int, dict[str, Any]] = {}
        self._next_id = 501

    def create_for_user(self, user_id: int) -> dict[str, Any]:
        student = {"id": self._next_id, "user_id": user_id}
        self._next_id += 1
        self.students_by_user_id[user_id] = student
        return student

    def find_by_user_id(self, user_id: int) -> dict[str, Any] | None:
        return self.students_by_user_id.get(user_id)


class FakeStudentService:
    def get_student_profile(self, student_id: int) -> dict[str, Any] | None:
        return {"student_id": student_id, "name": "Test Student"}


class FakeEnrollmentService:
    def create_enrollment(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        return {"message": "Enrollment created successfully"}, 201


class EndToEndAuthFlowSmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.user_repository = FakeUserRepository()
        self.student_repository = FakeStudentRepository()
        self.user_repository.student_repository = self.student_repository
        auth_service = AuthService(
            user_repository=self.user_repository,
            student_repository=self.student_repository,
        )

        app = Flask(__name__)
        app.register_blueprint(AuthController(auth_service).blueprint)
        app.register_blueprint(StudentController(FakeStudentService()).blueprint)
        app.register_blueprint(
            EnrollmentController(FakeEnrollmentService()).blueprint
        )
        self.client = app.test_client()

    def test_register_then_login_same_credentials_returns_token_and_user(self) -> None:
        credentials = {
            "name": "Immediate Login Student",
            "email": "immediate-login@example.com",
            "password": "same-password-123",
        }

        register_response = self.client.post("/auth/register", json=credentials)
        self.assertEqual(register_response.status_code, 201)

        login_response = self.client.post(
            "/auth/login",
            json={
                "email": credentials["email"],
                "password": credentials["password"],
            },
        )

        self.assertEqual(login_response.status_code, 200)
        login_body = login_response.get_json()
        self.assertTrue(login_body["token"])
        self.assertEqual(login_body["user"]["email"], credentials["email"])
        self.assertEqual(
            login_body["user"]["student_id"],
            register_response.get_json()["user"]["student_id"],
        )

    def test_full_register_login_self_other_enroll_flow(self) -> None:
        # 1. Register a new student user.
        register_response = self.client.post(
            "/auth/register",
            json={
                "name": "Test Student",
                "email": "newstudent@example.com",
                "password": "testpass123",
            },
        )
        print(f"POST /auth/register -> {register_response.status_code}")
        self.assertEqual(register_response.status_code, 201)
        new_student_id = register_response.get_json()["user"]["student_id"]

        # 2. Log in and receive a token.
        login_response = self.client.post(
            "/auth/login",
            json={"email": "newstudent@example.com", "password": "testpass123"},
        )
        print(f"POST /auth/login -> {login_response.status_code}")
        self.assertEqual(login_response.status_code, 200)
        token = login_response.get_json()["token"]
        self.assertEqual(login_response.get_json()["user"]["student_id"], new_student_id)
        auth_header = {"Authorization": f"Bearer {token}"}

        # 3. Call a student-scoped endpoint for yourself -> 200.
        own_profile_response = self.client.get(
            f"/students/{new_student_id}/profile", headers=auth_header
        )
        print(f"GET /students/{new_student_id}/profile (self) -> {own_profile_response.status_code}")
        self.assertEqual(own_profile_response.status_code, 200)

        # 4. Call the same endpoint for a different student_id -> 403.
        other_profile_response = self.client.get(
            f"/students/{new_student_id + 1}/profile", headers=auth_header
        )
        print(
            f"GET /students/{new_student_id + 1}/profile (other) -> "
            f"{other_profile_response.status_code}"
        )
        self.assertEqual(other_profile_response.status_code, 403)

        # 5. Call an enrollment write endpoint as this student -> 403.
        enroll_response = self.client.post(
            "/enrollments",
            headers=auth_header,
            json={"student_id": new_student_id, "course_id": 1, "semester": "2026A"},
        )
        print(f"POST /enrollments (as student) -> {enroll_response.status_code}")
        self.assertEqual(enroll_response.status_code, 403)

        print("All four outcomes match the authorization matrix.")


if __name__ == "__main__":
    unittest.main()
