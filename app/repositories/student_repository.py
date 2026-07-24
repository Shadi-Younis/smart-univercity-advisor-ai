from typing import Any

from app.database.connection import get_connection


class StudentRepository:
    def create_for_user(self, user_id: int) -> dict[str, Any]:
        """Create the default academic profile for a newly registered user."""
        student_number = f"S{user_id:07d}"
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO students (
                        user_id,
                        student_number,
                        department,
                        year_level,
                        max_weekly_credits
                    )
                    VALUES (%s, %s, 'Undeclared', 1, 20)
                    RETURNING id, user_id, student_number, department,
                              year_level, current_gpa, max_weekly_credits
                    """,
                    (user_id, student_number),
                )
                row = cursor.fetchone()

        return dict(row)

    def find_by_id(self, student_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        user_id,
                        student_number,
                        department,
                        year_level,
                        CASE
                            WHEN EXISTS (
                                SELECT 1
                                FROM enrollments e
                                JOIN grades g ON g.enrollment_id = e.id
                                WHERE e.student_id = students.id
                            ) THEN current_gpa
                            ELSE NULL
                        END AS current_gpa,
                        max_weekly_credits
                    FROM students
                    WHERE id = %s
                    """,
                    (student_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def find_by_user_id(self, user_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        user_id,
                        student_number,
                        department,
                        year_level,
                        CASE
                            WHEN EXISTS (
                                SELECT 1
                                FROM enrollments e
                                JOIN grades g ON g.enrollment_id = e.id
                                WHERE e.student_id = students.id
                            ) THEN current_gpa
                            ELSE NULL
                        END AS current_gpa,
                        max_weekly_credits
                    FROM students
                    WHERE user_id = %s
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def update_profile(
        self,
        student_id: int,
        department: str,
        year_level: int,
        max_weekly_credits: int,
    ) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE students
                    SET department = %s,
                        year_level = %s,
                        max_weekly_credits = %s
                    WHERE id = %s
                    RETURNING id, user_id, student_number, department,
                              year_level, current_gpa, max_weekly_credits
                    """,
                    (
                        department,
                        year_level,
                        max_weekly_credits,
                        student_id,
                    ),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def get_academic_summary_data(self, student_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        s.id AS student_id,
                        CASE
                            WHEN COUNT(g.id) > 0 THEN s.current_gpa
                            ELSE NULL
                        END AS current_gpa,
                        COUNT(e.id) FILTER (
                            WHERE e.status = 'completed' AND g.passed = true
                        ) AS completed_courses_count,
                        COUNT(e.id) FILTER (
                            WHERE e.status = 'active'
                        ) AS active_courses_count,
                        COUNT(e.id) FILTER (
                            WHERE e.status = 'completed' AND g.passed = false
                        ) AS failed_courses_count,
                        COALESCE(
                            SUM(c.credits) FILTER (
                                WHERE e.status = 'completed' AND g.passed = true
                            ),
                            0
                        ) AS completed_credits
                    FROM students s
                    LEFT JOIN enrollments e ON e.student_id = s.id
                    LEFT JOIN grades g ON g.enrollment_id = e.id
                    LEFT JOIN courses c ON c.id = e.course_id
                    WHERE s.id = %s
                    GROUP BY s.id, s.current_gpa
                    """,
                    (student_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None
