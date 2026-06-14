from decimal import Decimal
from typing import Any

from app.database.connection import get_connection


class EnrollmentRepository:
    def get_completed_courses(self, student_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        e.course_id,
                        g.grade
                    FROM enrollments e
                    JOIN grades g ON g.enrollment_id = e.id
                    WHERE e.student_id = %s
                      AND e.status = 'completed'
                      AND g.passed = true
                    """,
                    (student_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def get_active_courses(self, student_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT course_id
                    FROM enrollments
                    WHERE student_id = %s
                      AND status = 'active'
                    """,
                    (student_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def has_completed_course(self, student_id: int, course_id: int) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 1
                    FROM enrollments
                    WHERE student_id = %s
                      AND course_id = %s
                      AND status = 'completed'
                    LIMIT 1
                    """,
                    (student_id, course_id),
                )
                row = cursor.fetchone()

        return row is not None

    def has_active_or_planned_course(self, student_id: int, course_id: int) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 1
                    FROM enrollments
                    WHERE student_id = %s
                      AND course_id = %s
                      AND status IN ('active', 'planned')
                    LIMIT 1
                    """,
                    (student_id, course_id),
                )
                row = cursor.fetchone()

        return row is not None

    def create_planned(
        self,
        student_id: int,
        course_id: int,
        semester: str,
    ) -> dict[str, Any]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO enrollments (student_id, course_id, semester, status)
                    VALUES (%s, %s, %s, 'planned')
                    RETURNING id, student_id, course_id, semester, status
                    """,
                    (student_id, course_id, semester),
                )
                row = cursor.fetchone()

        return dict(row)

    def find_by_id(self, enrollment_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, student_id, course_id, semester, status
                    FROM enrollments
                    WHERE id = %s
                    """,
                    (enrollment_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def upsert_grade_and_complete(
        self,
        enrollment_id: int,
        grade: Decimal,
        passed: bool,
    ) -> dict[str, Any]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO grades (enrollment_id, grade, passed)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (enrollment_id)
                    DO UPDATE SET
                        grade = EXCLUDED.grade,
                        passed = EXCLUDED.passed,
                        graded_at = NOW()
                    RETURNING enrollment_id, grade, passed
                    """,
                    (enrollment_id, grade, passed),
                )
                row = cursor.fetchone()

                cursor.execute(
                    """
                    UPDATE enrollments
                    SET status = 'completed'
                    WHERE id = %s
                    """,
                    (enrollment_id,),
                )

        return dict(row)

    def delete_by_id(self, enrollment_id: int) -> None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM enrollments
                    WHERE id = %s
                    """,
                    (enrollment_id,),
                )
