from __future__ import annotations

import unittest
from contextlib import contextmanager
from unittest.mock import patch

from app.repositories.user_repository import UserRepository


class FakeCursor:
    def __init__(self) -> None:
        self.execute_calls = []
        self.rows = [
            {
                "id": 12,
                "name": "Atomic Student",
                "email": "atomic@example.com",
                "role": "student",
                "created_at": "2026-01-01T00:00:00",
            },
            {"id": 34},
        ]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, parameters):
        self.execute_calls.append((query, parameters))

    def fetchone(self):
        return self.rows.pop(0)


class FakeConnection:
    def __init__(self) -> None:
        self.cursor_instance = FakeCursor()

    def cursor(self):
        return self.cursor_instance


class UserRepositoryRegistrationTests(unittest.TestCase):
    def test_user_and_student_are_created_in_one_connection_scope(self) -> None:
        connection = FakeConnection()
        connection_entries = 0

        @contextmanager
        def fake_get_connection():
            nonlocal connection_entries
            connection_entries += 1
            yield connection

        with patch(
            "app.repositories.user_repository.get_connection",
            fake_get_connection,
        ):
            user = UserRepository().create_student_user(
                "Atomic Student",
                "atomic@example.com",
                "hash",
                "student",
            )

        self.assertEqual(connection_entries, 1)
        self.assertEqual(len(connection.cursor_instance.execute_calls), 2)
        self.assertIn(
            "INSERT INTO users",
            connection.cursor_instance.execute_calls[0][0],
        )
        self.assertIn(
            "INSERT INTO students",
            connection.cursor_instance.execute_calls[1][0],
        )
        self.assertEqual(user["student_id"], 34)


if __name__ == "__main__":
    unittest.main()
