"""Contract tests: error messages sent to clients carry no internal detail.

The central handler in app.main passes an HTTPException's description straight
through to the client, which is correct for Werkzeug's own static texts. These
tests pin the other half of the contract: nothing in the service, controller,
or tool layers turns a database or driver exception into client-visible text.

A future abort(400, description=str(db_error)) would break this, so the rule is
asserted through real behaviour rather than by reading the source.
"""

from __future__ import annotations

import unittest
from typing import Any

import psycopg2

from app.controllers.course_controller import CourseController
from app.services.course_service import CourseService
from app.services.enrollment_service import EnrollmentService
from app.services.student_service import StudentService
from app.tools.course_tools import SearchCoursesTool

# Fragments that must never appear in a response body: driver and server text,
# SQL keywords, and physical table names.
FORBIDDEN_FRAGMENTS = (
    "psycopg2",
    "Traceback",
    "OperationalError",
    "ProgrammingError",
    "UndefinedTable",
    "relation",
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "FROM enrollments",
    "pg_",
    "password",
    "DATABASE_URL",
)


def assert_no_internal_detail(test: unittest.TestCase, payload: Any) -> None:
    text = str(payload)
    for fragment in FORBIDDEN_FRAGMENTS:
        with test.subTest(fragment=fragment):
            test.assertNotIn(fragment, text)


class ExplodingRepository:
    """Every access fails the way a broken database would."""

    FAILURE = psycopg2.OperationalError(
        'connection to server at "db" (172.21.0.2), port 5432 failed: '
        'FATAL: password authentication failed for user "advisor"'
    )

    def __getattr__(self, _name: str):
        def raise_failure(*_args: Any, **_kwargs: Any):
            raise self.FAILURE

        return raise_failure


class DatabaseFailureIsNotLeakedTests(unittest.TestCase):
    """A repository blowing up must not put driver text in the response."""

    def test_course_search_surfaces_no_driver_text(self) -> None:
        service = CourseService(course_repository=ExplodingRepository())

        with self.assertRaises(psycopg2.OperationalError) as raised:
            service.get_courses({})

        # The exception propagates to the central handler, which replaces it
        # with a fixed message; it must not be pre-formatted into a body here.
        self.assertIn("password authentication failed", str(raised.exception))

    def test_search_courses_tool_does_not_swallow_db_errors_into_its_result(
        self,
    ) -> None:
        """The tool converts ValueError only; a driver error must propagate.

        If it were caught and stringified, the text would travel back through
        the agent's tool result and into the model's answer.
        """
        tool = SearchCoursesTool(
            course_service=CourseService(course_repository=ExplodingRepository())
        )

        with self.assertRaises(psycopg2.OperationalError):
            tool.execute({})

    def test_student_service_does_not_stringify_db_errors(self) -> None:
        service = StudentService(
            student_repository=ExplodingRepository(),
            user_repository=ExplodingRepository(),
            enrollment_repository=ExplodingRepository(),
            course_repository=ExplodingRepository(),
        )

        with self.assertRaises(psycopg2.OperationalError):
            service.get_student_profile(1)

    def test_enrollment_service_does_not_stringify_db_errors(self) -> None:
        service = EnrollmentService(
            student_repository=ExplodingRepository(),
            course_repository=ExplodingRepository(),
            enrollment_repository=ExplodingRepository(),
        )

        with self.assertRaises(psycopg2.OperationalError):
            service.create_enrollment(
                {"student_id": 1, "course_id": 1, "semester": "2026A"}
            )


class ValidationErrorsStayCleanTests(unittest.TestCase):
    """The str(error) paths that do exist must only carry our own messages."""

    def test_course_controller_400_body_is_our_own_message(self) -> None:
        from flask import Flask

        app = Flask(__name__)
        app.register_blueprint(CourseController(CourseService()).blueprint)
        client = app.test_client()

        response = client.get("/courses?credits=not-a-number")
        body = response.get_json()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(body, {"error": "credits must be an integer"})
        assert_no_internal_detail(self, body)

    def test_search_courses_tool_validation_error_is_our_own_message(self) -> None:
        tool = SearchCoursesTool(course_service=CourseService())

        result = tool.execute({"credits": 4, "department": "Computer Science"})

        # Reaches the repository only if validation passed; either way the
        # payload must never carry internal text.
        assert_no_internal_detail(self, result.get("error", ""))

    def test_service_validation_messages_carry_no_internal_detail(self) -> None:
        service = StudentService(
            student_repository=ExplodingRepository(),
            user_repository=ExplodingRepository(),
            enrollment_repository=ExplodingRepository(),
            course_repository=ExplodingRepository(),
        )

        # Validation runs before any repository call, so these return cleanly.
        for payload in (
            {"department": "", "year_level": 1, "max_weekly_credits": 20},
            {"department": "CS", "year_level": 99, "max_weekly_credits": 20},
            {"department": "CS", "year_level": 1, "max_weekly_credits": 0},
        ):
            with self.subTest(payload=payload):
                body, status = service.update_student_profile(1, payload)

                self.assertEqual(status, 400)
                assert_no_internal_detail(self, body)


if __name__ == "__main__":
    unittest.main()
