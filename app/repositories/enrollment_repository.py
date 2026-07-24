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

    def get_active_or_planned_courses(self, student_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT course_id, status
                    FROM enrollments
                    WHERE student_id = %s
                      AND status IN ('active', 'planned')
                    """,
                    (student_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def get_planned_enrollments(self, student_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        e.id,
                        e.student_id,
                        e.course_id,
                        e.semester,
                        e.status,
                        e.enrolled_at,
                        c.code,
                        c.name,
                        c.credits,
                        c.difficulty_level,
                        c.estimated_weekly_hours
                    FROM enrollments e
                    JOIN courses c ON c.id = e.course_id
                    WHERE e.student_id = %s
                      AND e.status = 'planned'
                    ORDER BY e.semester, c.code
                    """,
                    (student_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def get_semester_active_planned_credits(
        self,
        student_id: int,
        semester: str,
    ) -> int:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COALESCE(SUM(c.credits), 0) AS total_credits
                    FROM enrollments e
                    JOIN courses c ON c.id = e.course_id
                    WHERE e.student_id = %s
                      AND e.semester = %s
                      AND e.status IN ('active', 'planned')
                    """,
                    (student_id, semester),
                )
                row = cursor.fetchone()

        return int(row["total_credits"])

    def has_passed_course(self, student_id: int, course_id: int) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 1
                    FROM enrollments e
                    JOIN grades g ON g.enrollment_id = e.id
                    WHERE e.student_id = %s
                      AND e.course_id = %s
                      AND e.status = 'completed'
                      AND g.passed = true
                    LIMIT 1
                    """,
                    (student_id, course_id),
                )
                row = cursor.fetchone()

        return row is not None

    def has_enrollment_in_semester(
        self,
        student_id: int,
        course_id: int,
        semester: str,
    ) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 1
                    FROM enrollments e
                    WHERE e.student_id = %s
                      AND e.course_id = %s
                      AND e.semester = %s
                    LIMIT 1
                    """,
                    (student_id, course_id, semester),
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

                cursor.execute(
                    """
                    UPDATE students s
                    SET current_gpa = (
                        SELECT ROUND(AVG(g.grade), 2)
                        FROM enrollments e
                        JOIN grades g ON g.enrollment_id = e.id
                        WHERE e.student_id = s.id
                          AND e.status = 'completed'
                    )
                    FROM enrollments graded_enrollment
                    WHERE graded_enrollment.id = %s
                      AND s.id = graded_enrollment.student_id
                    """,
                    (enrollment_id,),
                )

        return dict(row)

    def delete_by_id_and_recalculate_gpa(self, enrollment_id: int) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT student_id
                    FROM enrollments
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (enrollment_id,),
                )
                enrollment = cursor.fetchone()
                if enrollment is None:
                    return False

                student_id = enrollment["student_id"]
                cursor.execute(
                    """
                    DELETE FROM enrollments
                    WHERE id = %s
                    """,
                    (enrollment_id,),
                )
                cursor.execute(
                    """
                    UPDATE students s
                    SET current_gpa = (
                        SELECT ROUND(AVG(g.grade), 2)
                        FROM enrollments e
                        JOIN grades g ON g.enrollment_id = e.id
                        WHERE e.student_id = s.id
                          AND e.status = 'completed'
                    )
                    WHERE s.id = %s
                    """,
                    (student_id,),
                )

        return True

    def delete_planned_for_student(
        self,
        enrollment_id: int,
        student_id: int,
    ) -> bool:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM enrollments
                    WHERE id = %s
                      AND student_id = %s
                      AND status = 'planned'
                    RETURNING id
                    """,
                    (enrollment_id, student_id),
                )
                row = cursor.fetchone()

        return row is not None
