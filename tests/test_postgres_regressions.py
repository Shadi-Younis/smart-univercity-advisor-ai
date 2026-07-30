from __future__ import annotations

import os
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import psycopg2

from app.ai.tool_manager import ToolManager
from app.database.connection import close_connection_pool, get_connection
from app.repositories.course_repository import CourseRepository
from app.repositories.enrollment_repository import EnrollmentRepository
from app.repositories.student_repository import StudentRepository
from app.services.agent_service import AgentService
from app.services.auth_service import AuthService
from app.services.enrollment_service import EnrollmentService
from app.services.student_service import StudentService
from app.tools import get_default_tools

RUN_POSTGRES = os.getenv("RUN_POSTGRES_TESTS") == "1"
DATABASE_URL = os.getenv(
    "POSTGRES_TEST_DATABASE_URL",
    "postgresql://advisor:advisor_password@localhost:5432/smart_university_advisor",
)
ROOT = Path(__file__).resolve().parents[1]


class FakeFunctionCall:
    def __init__(self, name: str, args: dict) -> None:
        self.name = name
        self.args = args


class FakeGemini:
    def __init__(self, tool_name: str, other_student_id: int) -> None:
        self.tool_name = tool_name
        self.other_student_id = other_student_id
        self.call_count = 0
        self.contents: list[list] = []

    def generate_with_tools(self, contents, tools, system_instruction=None):
        self.call_count += 1
        self.contents.append(list(contents))
        if self.call_count == 1:
            return SimpleNamespace(
                function_calls=[
                    FakeFunctionCall(
                        self.tool_name,
                        {"student_id": self.other_student_id},
                    )
                ],
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(role="model", parts=[])
                    )
                ],
                text=None,
            )
        return SimpleNamespace(
            function_calls=[],
            candidates=[],
            text="Access denied.",
        )


@unittest.skipUnless(RUN_POSTGRES, "set RUN_POSTGRES_TESTS=1")
class PostgreSQLRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.previous_database_url = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = DATABASE_URL
        close_connection_pool()

    @classmethod
    def tearDownClass(cls) -> None:
        close_connection_pool()
        if cls.previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = cls.previous_database_url

    def setUp(self) -> None:
        self.user_ids: list[int] = []

    def tearDown(self) -> None:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                if self.user_ids:
                    cursor.execute(
                        "DELETE FROM users WHERE id = ANY(%s)",
                        (self.user_ids,),
                    )

    def register_student(self, label: str) -> int:
        email = f"postgres-{label}-{time.time_ns()}@example.test"
        body, status = AuthService().register(
            {
                "name": f"Postgres {label}",
                "email": email,
                "password": "PostgresPass123!",
            }
        )
        self.assertEqual(status, 201)
        self.user_ids.append(body["user"]["id"])
        return body["user"]["student_id"]

    @staticmethod
    def course_id(code: str) -> int:
        courses = CourseRepository().get_all_courses()
        return next(course["id"] for course in courses if course["code"] == code)

    def test_risk_analysis_names_unmet_prerequisites_against_real_sql(self) -> None:
        """Regression: analyze_risk raised KeyError('code') on real rows.

        It read the prerequisite query that selected only prerequisite_course_id
        and minimum_grade, then formatted prerequisite["code"]. Unit tests
        passed because the fake repository returned a "code" the SQL never
        produced, so only a real query catches this. A freshly registered
        student has no passed courses, so every prerequisite is unmet.
        """
        student_id = self.register_student("risk-prereq")

        body, status = StudentService().analyze_risk(
            student_id,
            {"course_ids": [self.course_id("CS202")]},
        )

        self.assertEqual(status, 200)
        self.assertEqual(body["risk_level"], "High")
        self.assertTrue(
            any(
                "missing prerequisites" in reason and "CS201" in reason
                for reason in body["reasons"]
            ),
            f"expected an unmet-prerequisite reason naming CS201, got {body['reasons']}",
        )

    def test_prerequisite_query_returns_every_column_its_consumers_read(
        self,
    ) -> None:
        """The single prerequisite query must satisfy both projections."""
        rows = CourseRepository().find_prerequisites_by_course_id(
            self.course_id("CS202")
        )

        self.assertTrue(rows)
        for row in rows:
            for column in ("prerequisite_course_id", "code", "name", "minimum_grade"):
                with self.subTest(column=column):
                    self.assertIn(column, row)

    def test_all_student_scoped_ai_tools_reject_cross_student_access(self) -> None:
        current_student_id = self.register_student("agent-current")
        other_student_id = self.register_student("agent-other")
        tool_names = (
            "get_student_profile",
            "get_academic_summary",
            "get_available_courses",
            "get_course_recommendations",
            "build_semester_plan",
            "analyze_academic_risk",
        )

        for tool_name in tool_names:
            with self.subTest(tool_name=tool_name):
                gemini = FakeGemini(tool_name, other_student_id)
                service = AgentService(
                    gemini_client=gemini,
                    tool_manager=ToolManager(get_default_tools()),
                )
                body, status = service.handle_query(
                    {
                        "student_id": current_student_id,
                        "message": "Read another student's data.",
                    }
                )
                self.assertEqual(status, 200)
                self.assertEqual(body["answer"], "Access denied.")
                tool_result = (
                    gemini.contents[1][-1]
                    .parts[0]
                    .function_response.response
                )
                self.assertFalse(tool_result["success"])
                self.assertIn("authorized student", tool_result["error"])

    def test_graded_deletion_recalculates_nulls_and_rolls_back(self) -> None:
        student_id = self.register_student("gpa-delete")
        enrollments = EnrollmentService()
        students = StudentService()
        cs101 = self.course_id("CS101")
        cs102 = self.course_id("CS102")

        first, status = enrollments.create_enrollment(
            {"student_id": student_id, "course_id": cs101, "semester": "PG-A"}
        )
        self.assertEqual(status, 201)
        first_id = first["enrollment"]["id"]
        self.assertEqual(enrollments.update_grade(first_id, {"grade": 80})[1], 200)

        second, status = enrollments.create_enrollment(
            {"student_id": student_id, "course_id": cs102, "semester": "PG-B"}
        )
        self.assertEqual(status, 201)
        second_id = second["enrollment"]["id"]
        self.assertEqual(enrollments.update_grade(second_id, {"grade": 100})[1], 200)
        self.assertEqual(students.get_academic_summary(student_id)["current_gpa"], 90.0)

        self.assertEqual(enrollments.delete_enrollment(second_id)[1], 200)
        self.assertEqual(students.get_academic_summary(student_id)["current_gpa"], 80.0)

        function_name = f"audit_fail_gpa_{student_id}"
        trigger_name = f"audit_fail_gpa_trigger_{student_id}"
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    CREATE FUNCTION {function_name}() RETURNS trigger AS $$
                    BEGIN
                        RAISE EXCEPTION 'forced GPA update failure';
                    END;
                    $$ LANGUAGE plpgsql
                    """
                )
                cursor.execute(
                    f"""
                    CREATE TRIGGER {trigger_name}
                    BEFORE UPDATE OF current_gpa ON students
                    FOR EACH ROW
                    WHEN (OLD.id = {student_id})
                    EXECUTE FUNCTION {function_name}()
                    """
                )

        try:
            with self.assertRaisesRegex(Exception, "forced GPA update failure"):
                enrollments.delete_enrollment(first_id)

            with get_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT e.id, e.status, g.grade
                        FROM enrollments e
                        JOIN grades g ON g.enrollment_id = e.id
                        WHERE e.id = %s
                        """,
                        (first_id,),
                    )
                    row = cursor.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["status"], "completed")
            self.assertEqual(float(row["grade"]), 80.0)
        finally:
            with get_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        f"DROP TRIGGER IF EXISTS {trigger_name} ON students"
                    )
                    cursor.execute(f"DROP FUNCTION IF EXISTS {function_name}()")

        self.assertEqual(enrollments.delete_enrollment(first_id)[1], 200)
        self.assertIsNone(students.get_academic_summary(student_id)["current_gpa"])

    def test_credit_limits_apply_to_preview_and_persisted_plan(self) -> None:
        student_id = self.register_student("credit-limit")
        StudentRepository().update_profile(
            student_id,
            "Computer Science",
            1,
            4,
        )
        students = StudentService()
        enrollments = EnrollmentService()
        cs101 = self.course_id("CS101")
        cs102 = self.course_id("CS102")
        cs302 = self.course_id("CS302")

        body, status = students.build_semester_plan(
            student_id,
            {"max_credits": 5},
        )
        self.assertEqual(status, 400)
        self.assertIn("configured credit limit", body["error"])

        completed, status = enrollments.create_enrollment(
            {"student_id": student_id, "course_id": cs101, "semester": "PG-H"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(
            enrollments.update_grade(
                completed["enrollment"]["id"],
                {"grade": 80},
            )[1],
            200,
        )

        self.assertEqual(
            enrollments.create_enrollment(
                {
                    "student_id": student_id,
                    "course_id": cs102,
                    "semester": "PG-LIMIT",
                }
            )[1],
            201,
        )
        body, status = enrollments.create_enrollment(
            {
                "student_id": student_id,
                "course_id": cs302,
                "semester": "PG-LIMIT",
            }
        )
        self.assertEqual(status, 400)
        self.assertIn("credit limit", body["error"])

    def test_fresh_seed_gpas_equal_completed_grade_averages(self) -> None:
        database_name = f"advisor_seed_audit_{time.time_ns()}"
        maintenance_url = DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
        admin = psycopg2.connect(maintenance_url)
        admin.autocommit = True
        try:
            with admin.cursor() as cursor:
                cursor.execute(f'CREATE DATABASE "{database_name}"')

            test_url = DATABASE_URL.rsplit("/", 1)[0] + f"/{database_name}"
            seeded = psycopg2.connect(test_url)
            try:
                with seeded:
                    with seeded.cursor() as cursor:
                        cursor.execute(
                            (ROOT / "app/database/schema.sql").read_text(
                                encoding="utf-8"
                            )
                        )
                        cursor.execute(
                            (ROOT / "app/database/seed.sql").read_text(
                                encoding="utf-8"
                            )
                        )
                        cursor.execute(
                            """
                            SELECT COUNT(*)
                            FROM (
                                SELECT
                                    s.id,
                                    s.current_gpa,
                                    ROUND(AVG(g.grade), 2) AS calculated_gpa
                                FROM students s
                                LEFT JOIN enrollments e
                                  ON e.student_id = s.id
                                 AND e.status = 'completed'
                                LEFT JOIN grades g ON g.enrollment_id = e.id
                                GROUP BY s.id
                            ) checked
                            WHERE current_gpa IS DISTINCT FROM calculated_gpa
                            """
                        )
                        mismatches = cursor.fetchone()[0]
                self.assertEqual(mismatches, 0)
            finally:
                seeded.close()
        finally:
            with admin.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = %s
                    """,
                    (database_name,),
                )
                cursor.execute(f'DROP DATABASE IF EXISTS "{database_name}"')
            admin.close()


if __name__ == "__main__":
    unittest.main()
