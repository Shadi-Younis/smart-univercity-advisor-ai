"""Unit tests for course function tools."""

from __future__ import annotations

import unittest
from typing import Any

from app.tools.course_tools import GetCourseDetailsTool, SearchCoursesTool


class FakeCourseServiceForDetails:
    def __init__(self, course: dict[str, Any] | None) -> None:
        self.course = course
        self.requested_course_id: int | None = None

    def get_course_details(self, course_id: int) -> dict[str, Any] | None:
        self.requested_course_id = course_id
        return self.course


class GetCourseDetailsToolTests(unittest.TestCase):
    def test_declaration_name_is_get_course_details(self) -> None:
        tool = GetCourseDetailsTool(FakeCourseServiceForDetails(None))
        self.assertEqual(tool.get_declaration()["name"], "get_course_details")

    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        course = {"id": 1, "code": "CS101"}
        service = FakeCourseServiceForDetails(course)
        tool = GetCourseDetailsTool(service)

        result = tool.execute({"course_id": 1})

        self.assertEqual(service.requested_course_id, 1)
        self.assertIs(result["success"], True)
        self.assertIs(result["data"], course)

    def test_missing_course_returns_structured_result(self) -> None:
        tool = GetCourseDetailsTool(FakeCourseServiceForDetails(None))

        result = tool.execute({"course_id": 999})

        self.assertEqual(
            result,
            {"success": False, "error": "Course not found", "course_id": 999},
        )

    def test_non_integer_course_id_raises_value_error(self) -> None:
        tool = GetCourseDetailsTool(FakeCourseServiceForDetails(None))
        with self.assertRaisesRegex(ValueError, "course_id must be an integer"):
            tool.execute({"course_id": "1"})


class FakeCourseServiceForSearch:
    def __init__(
        self,
        courses: list[dict[str, Any]] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.courses = courses if courses is not None else []
        self.error = error
        self.received_filters: dict[str, str] | None = None

    def get_courses(self, filters: dict[str, str]) -> list[dict[str, Any]]:
        self.received_filters = filters
        if self.error is not None:
            raise self.error
        return self.courses


class SearchCoursesToolTests(unittest.TestCase):
    def test_declaration_name_is_search_courses(self) -> None:
        tool = SearchCoursesTool(FakeCourseServiceForSearch())
        self.assertEqual(tool.get_declaration()["name"], "search_courses")

    def test_declaration_requires_nothing(self) -> None:
        tool = SearchCoursesTool(FakeCourseServiceForSearch())
        self.assertEqual(tool.get_declaration()["parameters"]["required"], [])

    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        service = FakeCourseServiceForSearch([{"id": 1}])
        tool = SearchCoursesTool(service)

        result = tool.execute({"department": "CS", "credits": 3})

        self.assertEqual(
            service.received_filters, {"department": "CS", "credits": "3"}
        )
        self.assertIs(result["success"], True)
        self.assertEqual(result["data"], [{"id": 1}])

    def test_service_value_error_returns_structured_failure(self) -> None:
        service = FakeCourseServiceForSearch(
            error=ValueError("credits must be an integer")
        )
        tool = SearchCoursesTool(service)

        result = tool.execute({"credits": 3})

        self.assertEqual(
            result, {"success": False, "error": "credits must be an integer"}
        )

    def test_non_string_department_raises_value_error(self) -> None:
        service = FakeCourseServiceForSearch()
        tool = SearchCoursesTool(service)

        with self.assertRaisesRegex(ValueError, "department must be a string"):
            tool.execute({"department": 5})

    def test_unexpected_argument_raises_value_error(self) -> None:
        service = FakeCourseServiceForSearch()
        tool = SearchCoursesTool(service)

        with self.assertRaisesRegex(ValueError, "unexpected argument"):
            tool.execute({"unknown": "value"})


if __name__ == "__main__":
    unittest.main()
