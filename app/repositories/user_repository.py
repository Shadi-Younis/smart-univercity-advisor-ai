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
