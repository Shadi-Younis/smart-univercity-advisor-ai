"""Unit tests for AuthService.register/login using fake repositories."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest.mock import patch

from app.auth.jwt_utils import TokenInvalidError, decode_token
from app.auth.server_boot import override_server_boot_id
from app.services.auth_service import GENERIC_LOGIN_ERROR, AuthService

TEST_SECRET = "test-secret-that-is-long-enough-to-avoid-warnings"
KNOWN_PASSWORD = "correct-horse-battery-staple"


class FakeUserRepository:
    def __init__(self, users: list[dict[str, Any]] | None = None) -> None:
        self.users_by_email: dict[str, dict[str, Any]] = {
            user["email"]: dict(user) for user in (users or [])
        }
        self.create_calls: list[dict[str, Any]] = []
        self._next_id = len(self.users_by_email) + 1

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        user = self.users_by_email.get(email)
        return dict(user) if user else None

    def create(
        self, name: str, email: str, password_hash: str, role: str
    ) -> dict[str, Any]:
        self.create_calls.append(
            {"name": name, "email": email, "password_hash": password_hash, "role": role}
        )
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
    def __init__(self, students_by_user_id: dict[int, dict[str, Any]] | None = None) -> None:
        self.students_by_user_id = students_by_user_id or {}
        self._next_id = 100

    def create_for_user(self, user_id: int) -> dict[str, Any]:
        student = {"id": self._next_id, "user_id": user_id}
        self._next_id += 1
        self.students_by_user_id[user_id] = student
        return student

    def find_by_user_id(self, user_id: int) -> dict[str, Any] | None:
        return self.students_by_user_id.get(user_id)


class AuthServiceRegisterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.user_repository = FakeUserRepository()
        self.student_repository = FakeStudentRepository()
        self.user_repository.student_repository = self.student_repository
        self.service = AuthService(
            user_repository=self.user_repository,
            student_repository=self.student_repository,
        )

    def test_successful_register_returns_201_without_password_hash(self) -> None:
        body, status = self.service.register(
            {"name": "Ada", "email": "ada@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 201)
        self.assertNotIn("password_hash", body["user"])
        self.assertEqual(body["user"]["email"], "ada@example.com")
        self.assertEqual(body["user"]["student_id"], 100)
        self.assertEqual(
            self.student_repository.find_by_user_id(body["user"]["id"])["id"], 100
        )

    def test_register_forces_student_role_regardless_of_client_input(self) -> None:
        body, status = self.service.register(
            {
                "name": "Ada",
                "email": "ada@example.com",
                "password": KNOWN_PASSWORD,
                "role": "admin",
            }
        )

        self.assertEqual(status, 201)
        self.assertEqual(body["user"]["role"], "student")
        self.assertEqual(self.user_repository.create_calls[0]["role"], "student")

    def test_duplicate_email_returns_409(self) -> None:
        self.user_repository.users_by_email["ada@example.com"] = {
            "id": 1,
            "name": "Ada",
            "email": "ada@example.com",
            "password_hash": "irrelevant",
            "role": "student",
            "created_at": "2026-01-01T00:00:00",
        }

        body, status = self.service.register(
            {"name": "Ada", "email": "ada@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 409)
        self.assertIn("error", body)

    def test_short_password_is_rejected(self) -> None:
        body, status = self.service.register(
            {"name": "Ada", "email": "ada@example.com", "password": "short1"}
        )

        self.assertEqual(status, 400)
        self.assertIn("error", body)


class AuthServiceLoginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patcher = patch.dict(
            os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.user_repository = FakeUserRepository()
        self.student_repository = FakeStudentRepository()
        self.user_repository.student_repository = self.student_repository
        self.service = AuthService(
            user_repository=self.user_repository,
            student_repository=self.student_repository,
        )
        register_body, _ = self.service.register(
            {"name": "Ada", "email": "ada@example.com", "password": KNOWN_PASSWORD}
        )
        self.registered_user_id = register_body["user"]["id"]

    def test_correct_password_login_succeeds_with_token_claims(self) -> None:
        body, status = self.service.login(
            {"email": "ada@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 200)
        self.assertIn("token", body)
        decoded = decode_token(body["token"])
        self.assertEqual(decoded["user_id"], self.registered_user_id)
        self.assertEqual(decoded["email"], "ada@example.com")
        self.assertEqual(decoded["role"], "student")

    def test_wrong_password_and_unknown_email_return_identical_generic_message(
        self,
    ) -> None:
        wrong_password_body, wrong_password_status = self.service.login(
            {"email": "ada@example.com", "password": "totally-wrong-password"}
        )
        unknown_email_body, unknown_email_status = self.service.login(
            {"email": "nobody@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(wrong_password_status, 401)
        self.assertEqual(unknown_email_status, 401)
        self.assertEqual(wrong_password_body["error"], GENERIC_LOGIN_ERROR)
        self.assertEqual(unknown_email_body["error"], GENERIC_LOGIN_ERROR)
        self.assertEqual(wrong_password_body["error"], unknown_email_body["error"])

    def test_student_users_token_contains_their_real_student_id(self) -> None:
        self.student_repository.students_by_user_id[self.registered_user_id] = {
            "id": 42,
            "user_id": self.registered_user_id,
        }

        body, status = self.service.login(
            {"email": "ada@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 200)
        decoded = decode_token(body["token"])
        self.assertEqual(decoded["student_id"], 42)
        self.assertEqual(body["user"]["student_id"], 42)

    def test_staff_users_token_has_null_student_id(self) -> None:
        self.user_repository.users_by_email["advisor@example.com"] = {
            "id": 99,
            "name": "Advisor Ann",
            "email": "advisor@example.com",
            "password_hash": self.user_repository.users_by_email["ada@example.com"][
                "password_hash"
            ],
            "role": "advisor",
            "created_at": "2026-01-01T00:00:00",
        }

        body, status = self.service.login(
            {"email": "advisor@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 200)
        decoded = decode_token(body["token"])
        self.assertIsNone(decoded["student_id"])
        self.assertIsNone(body["user"]["student_id"])

    def test_registered_student_login_contains_created_student_id(self) -> None:
        body, status = self.service.login(
            {"email": "ada@example.com", "password": KNOWN_PASSWORD}
        )

        self.assertEqual(status, 200)
        decoded = decode_token(body["token"])
        self.assertEqual(decoded["student_id"], 100)
        self.assertEqual(body["user"]["student_id"], 100)

    def test_new_login_after_backend_restart_issues_a_valid_new_token(self) -> None:
        with override_server_boot_id("boot-before-restart"):
            old_body, old_status = self.service.login(
                {"email": "ada@example.com", "password": KNOWN_PASSWORD}
            )
        self.assertEqual(old_status, 200)

        with override_server_boot_id("boot-after-restart"):
            with self.assertRaises(TokenInvalidError):
                decode_token(old_body["token"])

            new_body, new_status = self.service.login(
                {"email": "ada@example.com", "password": KNOWN_PASSWORD}
            )
            decoded = decode_token(new_body["token"])

        self.assertEqual(new_status, 200)
        self.assertEqual(decoded["server_boot_id"], "boot-after-restart")
        self.assertEqual(decoded["role"], "student")
        self.assertEqual(decoded["student_id"], 100)


if __name__ == "__main__":
    unittest.main()
