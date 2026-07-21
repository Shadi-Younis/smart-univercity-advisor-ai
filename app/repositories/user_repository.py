from typing import Any

from app.database.connection import get_connection


class UserRepository:
    def find_by_id(self, user_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name, email, role, created_at
                    FROM users
                    WHERE id = %s
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        """Look up a user by email, including password_hash for login checks."""
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name, email, password_hash, role, created_at
                    FROM users
                    WHERE email = %s
                    """,
                    (email,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def create(
        self,
        name: str,
        email: str,
        password_hash: str,
        role: str,
    ) -> dict[str, Any]:
        """Insert a new user and return it, without the password_hash."""
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, name, email, role, created_at
                    """,
                    (name, email, password_hash, role),
                )
                row = cursor.fetchone()

        return dict(row)
