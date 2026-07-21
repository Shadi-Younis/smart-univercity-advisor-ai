from __future__ import annotations

from typing import Any

import bcrypt

from app.auth.jwt_utils import encode_token
from app.repositories.student_repository import StudentRepository
from app.repositories.user_repository import UserRepository

MIN_PASSWORD_LENGTH = 8
FORCED_REGISTRATION_ROLE = "student"
GENERIC_LOGIN_ERROR = "Invalid email or password"


class AuthService:
    def __init__(
        self,
        user_repository: UserRepository | None = None,
        student_repository: StudentRepository | None = None,
    ) -> None:
        self.user_repository = user_repository or UserRepository()
        self.student_repository = student_repository or StudentRepository()

    def register(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            return {"error": "name is required"}, 400

        email = data.get("email")
        if not isinstance(email, str) or not email.strip() or "@" not in email:
            return {"error": "a valid email is required"}, 400
        email = email.strip()

        password = data.get("password")
        if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
            return {
                "error": (
                    f"password must be at least {MIN_PASSWORD_LENGTH} characters"
                )
            }, 400

        if self.user_repository.find_by_email(email):
            return {"error": "Email is already registered"}, 409

        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        # Role is never trusted from the client -- always force "student" here
        # so a self-registration request can't grant itself advisor/admin.
        user = self.user_repository.create(
            name.strip(), email, password_hash, FORCED_REGISTRATION_ROLE
        )
        student = self.student_repository.create_for_user(user["id"])
        user["student_id"] = student["id"]

        return {"user": user}, 201

    def login(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        email = data.get("email")
        password = data.get("password")
        if (
            not isinstance(email, str)
            or not email.strip()
            or not isinstance(password, str)
            or not password
        ):
            return {"error": "email and password are required"}, 400

        user = self.user_repository.find_by_email(email.strip())
        if not user or not bcrypt.checkpw(
            password.encode(), user["password_hash"].encode()
        ):
            # Same generic message whether the email is unknown or the
            # password is wrong, to avoid revealing which one was wrong.
            return {"error": GENERIC_LOGIN_ERROR}, 401

        student_id = None
        if user["role"] == "student":
            student = self.student_repository.find_by_user_id(user["id"])
            if student:
                student_id = student["id"]

        token = encode_token(
            {
                "user_id": user["id"],
                "email": user["email"],
                "role": user["role"],
                "student_id": student_id,
            }
        )

        return {
            "token": token,
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "role": user["role"],
                "student_id": student_id,
            },
        }, 200
