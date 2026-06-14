from typing import Any

from app.database.connection import get_connection


class CourseRepository:
    def find_all(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        filters = filters or {}
        conditions: list[str] = []
        params: list[Any] = []

        if filters.get("department"):
            conditions.append("c.department = %s")
            params.append(filters["department"])

        if filters.get("difficulty"):
            conditions.append("c.difficulty_level = %s")
            params.append(filters["difficulty"])

        if filters.get("credits") is not None:
            conditions.append("c.credits = %s")
            params.append(filters["credits"])

        if filters.get("instructor"):
            conditions.append("(CAST(c.instructor_id AS TEXT) = %s OR i.name ILIKE %s)")
            params.append(filters["instructor"])
            params.append(f"%{filters['instructor']}%")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT
                        c.id,
                        c.code,
                        c.name,
                        c.department,
                        c.credits,
                        c.difficulty_level,
                        c.estimated_weekly_hours,
                        c.instructor_id,
                        i.name AS instructor_name
                    FROM courses c
                    LEFT JOIN instructors i ON i.id = c.instructor_id
                    {where_clause}
                    ORDER BY c.code
                    """,
                    params,
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def find_by_id(self, course_id: int) -> dict[str, Any] | None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        c.id,
                        c.code,
                        c.name,
                        c.department,
                        c.credits,
                        c.difficulty_level,
                        c.estimated_weekly_hours,
                        c.description,
                        c.instructor_id,
                        i.name AS instructor_name,
                        i.email AS instructor_email
                    FROM courses c
                    LEFT JOIN instructors i ON i.id = c.instructor_id
                    WHERE c.id = %s
                    """,
                    (course_id,),
                )
                row = cursor.fetchone()

        return dict(row) if row else None

    def find_prerequisites_by_course_id(self, course_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        p.id AS prerequisite_course_id,
                        p.code,
                        p.name,
                        cp.minimum_grade
                    FROM course_prerequisites cp
                    JOIN courses p ON p.id = cp.prerequisite_course_id
                    WHERE cp.course_id = %s
                    ORDER BY p.code
                    """,
                    (course_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def get_all_courses(self) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        id,
                        code,
                        name,
                        credits,
                        difficulty_level,
                        estimated_weekly_hours
                    FROM courses
                    ORDER BY code
                    """
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def get_prerequisites(self, course_id: int) -> list[dict[str, Any]]:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        prerequisite_course_id,
                        minimum_grade
                    FROM course_prerequisites
                    WHERE course_id = %s
                    """,
                    (course_id,),
                )
                rows = cursor.fetchall()

        return [dict(row) for row in rows]
