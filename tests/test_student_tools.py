"""Unit tests for student function tools."""

from __future__ import annotations

import unittest
from typing import Any

from app.tools.student_tools import (
    AnalyzeAcademicRiskTool,
    BuildSemesterPlanTool,
    GetAcademicSummaryTool,
    GetAvailableCoursesTool,
    GetCourseRecommendationsTool,
    GetStudentProfileTool,
)


class FakeStudentService:
    def __init__(self, profile: dict[str, Any] | None) -> None:
        self.profile = profile
        self.requested_student_id: int | None = None

    def get_student_profile(self, student_id: int) -> dict[str, Any] | None:
        self.requested_student_id = student_id
        return self.profile


class GetStudentProfileToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = {
            "student_id": 1,
            "name": "Adam Cohen",
            "department": "Computer Science",
        }
        self.service = FakeStudentService(self.profile)
        self.tool = GetStudentProfileTool(self.service)  # type: ignore[arg-type]

    def test_declaration_name_is_get_student_profile(self) -> None:
        self.assertEqual(
            self.tool.get_declaration()["name"],
            "get_student_profile",
        )

    def test_declaration_contains_required_student_id_integer_schema(self) -> None:
        parameters = self.tool.get_declaration()["parameters"]

        self.assertEqual(
            parameters["properties"]["student_id"]["type"],
            "integer",
        )
        self.assertEqual(parameters["required"], ["student_id"])

    def test_declaration_disallows_additional_properties(self) -> None:
        parameters = self.tool.get_declaration()["parameters"]

        self.assertIs(parameters["additionalProperties"], False)

    def test_successful_execution_calls_student_service(self) -> None:
        self.tool.execute({"student_id": 1})

        self.assertEqual(self.service.requested_student_id, 1)

    def test_student_id_is_passed_correctly(self) -> None:
        self.tool.execute({"student_id": 42})

        self.assertEqual(self.service.requested_student_id, 42)

    def test_successful_result_contains_success_and_profile(self) -> None:
        result = self.tool.execute({"student_id": 1})

        self.assertIs(result["success"], True)
        self.assertIs(result["data"], self.profile)

    def test_missing_student_returns_structured_result(self) -> None:
        tool = GetStudentProfileTool(  # type: ignore[arg-type]
            FakeStudentService(None)
        )

        result = tool.execute({"student_id": 999999})

        self.assertEqual(
            result,
            {
                "success": False,
                "error": "Student not found",
                "student_id": 999999,
            },
        )

    def test_missing_student_id_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "student_id is required"):
            self.tool.execute({})

    def test_string_student_id_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            self.tool.execute({"student_id": "1"})

    def test_boolean_student_id_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            self.tool.execute({"student_id": True})

    def test_zero_student_id_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            self.tool.execute({"student_id": 0})

    def test_negative_student_id_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            self.tool.execute({"student_id": -1})

    def test_unexpected_arguments_raise_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "unexpected argument"):
            self.tool.execute({"student_id": 1, "extra": "value"})

    def test_non_dictionary_arguments_raise_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "dictionary"):
            self.tool.execute([])  # type: ignore[arg-type]


class FakeStudentServiceForSummary:
    def __init__(self, summary: dict[str, Any] | None) -> None:
        self.summary = summary
        self.requested_student_id: int | None = None

    def get_academic_summary(self, student_id: int) -> dict[str, Any] | None:
        self.requested_student_id = student_id
        return self.summary


class GetAcademicSummaryToolTests(unittest.TestCase):
    def test_declaration_name_is_get_academic_summary(self) -> None:
        tool = GetAcademicSummaryTool(FakeStudentServiceForSummary({}))
        self.assertEqual(tool.get_declaration()["name"], "get_academic_summary")

    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        summary = {"student_id": 1, "current_gpa": 85.0}
        service = FakeStudentServiceForSummary(summary)
        tool = GetAcademicSummaryTool(service)

        result = tool.execute({"student_id": 1})

        self.assertEqual(service.requested_student_id, 1)
        self.assertIs(result["success"], True)
        self.assertIs(result["data"], summary)

    def test_missing_student_returns_structured_result(self) -> None:
        tool = GetAcademicSummaryTool(FakeStudentServiceForSummary(None))

        result = tool.execute({"student_id": 999})

        self.assertEqual(
            result,
            {"success": False, "error": "Student not found", "student_id": 999},
        )

    def test_missing_student_id_raises_value_error(self) -> None:
        tool = GetAcademicSummaryTool(FakeStudentServiceForSummary({}))
        with self.assertRaisesRegex(ValueError, "student_id is required"):
            tool.execute({})


class FakeStudentServiceForAvailableCourses:
    def __init__(self, courses: list[dict[str, Any]] | None) -> None:
        self.courses = courses
        self.requested_student_id: int | None = None

    def get_available_courses(self, student_id: int) -> list[dict[str, Any]] | None:
        self.requested_student_id = student_id
        return self.courses


class GetAvailableCoursesToolTests(unittest.TestCase):
    def test_declaration_name_is_get_available_courses(self) -> None:
        tool = GetAvailableCoursesTool(FakeStudentServiceForAvailableCourses([]))
        self.assertEqual(tool.get_declaration()["name"], "get_available_courses")

    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        courses = [{"id": 1, "code": "CS101"}]
        service = FakeStudentServiceForAvailableCourses(courses)
        tool = GetAvailableCoursesTool(service)

        result = tool.execute({"student_id": 1})

        self.assertEqual(service.requested_student_id, 1)
        self.assertIs(result["success"], True)
        self.assertIs(result["data"], courses)

    def test_missing_student_returns_structured_result(self) -> None:
        tool = GetAvailableCoursesTool(FakeStudentServiceForAvailableCourses(None))

        result = tool.execute({"student_id": 999})

        self.assertEqual(
            result,
            {"success": False, "error": "Student not found", "student_id": 999},
        )

    def test_unexpected_argument_raises_value_error(self) -> None:
        tool = GetAvailableCoursesTool(FakeStudentServiceForAvailableCourses([]))
        with self.assertRaisesRegex(ValueError, "unexpected argument"):
            tool.execute({"student_id": 1, "extra": "value"})


class FakeStudentServiceForRecommendations:
    def __init__(self, body: dict[str, Any], status_code: int) -> None:
        self.body = body
        self.status_code = status_code
        self.received_arguments: tuple[int, dict[str, Any]] | None = None

    def get_course_recommendations(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        self.received_arguments = (student_id, data)
        return self.body, self.status_code


class GetCourseRecommendationsToolTests(unittest.TestCase):
    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        service = FakeStudentServiceForRecommendations(
            {"student_id": 1, "recommendations": []}, 200
        )
        tool = GetCourseRecommendationsTool(service)

        result = tool.execute(
            {
                "student_id": 1,
                "preferred_difficulty": "easy",
                "max_recommendations": 2,
            }
        )

        self.assertEqual(
            service.received_arguments,
            (1, {"preferred_difficulty": "easy", "max_recommendations": 2}),
        )
        self.assertIs(result["success"], True)
        self.assertEqual(result["data"], {"student_id": 1, "recommendations": []})

    def test_domain_failure_returns_structured_error(self) -> None:
        service = FakeStudentServiceForRecommendations(
            {"error": "Student not found"}, 404
        )
        tool = GetCourseRecommendationsTool(service)

        result = tool.execute({"student_id": 999})

        self.assertEqual(result, {"success": False, "error": "Student not found"})

    def test_non_string_preferred_difficulty_raises_value_error(self) -> None:
        service = FakeStudentServiceForRecommendations({}, 200)
        tool = GetCourseRecommendationsTool(service)

        with self.assertRaisesRegex(
            ValueError, "preferred_difficulty must be a string"
        ):
            tool.execute({"student_id": 1, "preferred_difficulty": 5})


class FakeStudentServiceForSemesterPlan:
    def __init__(self, body: dict[str, Any], status_code: int) -> None:
        self.body = body
        self.status_code = status_code
        self.received_arguments: tuple[int, dict[str, Any]] | None = None

    def build_semester_plan(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        self.received_arguments = (student_id, data)
        return self.body, self.status_code


class BuildSemesterPlanToolTests(unittest.TestCase):
    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        service = FakeStudentServiceForSemesterPlan(
            {"student_id": 1, "courses": []}, 200
        )
        tool = BuildSemesterPlanTool(service)

        result = tool.execute({"student_id": 1, "max_credits": 15})

        self.assertEqual(service.received_arguments, (1, {"max_credits": 15}))
        self.assertIs(result["success"], True)

    def test_domain_failure_returns_structured_error(self) -> None:
        service = FakeStudentServiceForSemesterPlan(
            {"error": "Student not found"}, 404
        )
        tool = BuildSemesterPlanTool(service)

        result = tool.execute({"student_id": 999})

        self.assertEqual(result, {"success": False, "error": "Student not found"})

    def test_non_integer_max_credits_raises_value_error(self) -> None:
        service = FakeStudentServiceForSemesterPlan({}, 200)
        tool = BuildSemesterPlanTool(service)

        with self.assertRaisesRegex(ValueError, "max_credits must be an integer"):
            tool.execute({"student_id": 1, "max_credits": "15"})


class FakeStudentServiceForRisk:
    def __init__(self, body: dict[str, Any], status_code: int) -> None:
        self.body = body
        self.status_code = status_code
        self.received_arguments: tuple[int, dict[str, Any]] | None = None

    def analyze_risk(
        self, student_id: int, data: dict[str, Any]
    ) -> tuple[dict[str, Any], int]:
        self.received_arguments = (student_id, data)
        return self.body, self.status_code


class AnalyzeAcademicRiskToolTests(unittest.TestCase):
    def test_successful_call_reaches_service_with_correct_signature(self) -> None:
        service = FakeStudentServiceForRisk(
            {"student_id": 1, "risk_level": "Low"}, 200
        )
        tool = AnalyzeAcademicRiskTool(service)

        result = tool.execute({"student_id": 1, "course_ids": [1, 2]})

        self.assertEqual(
            service.received_arguments, (1, {"course_ids": [1, 2]})
        )
        self.assertIs(result["success"], True)

    def test_domain_failure_returns_structured_error(self) -> None:
        service = FakeStudentServiceForRisk(
            {"error": "One or more course_ids were not found"}, 400
        )
        tool = AnalyzeAcademicRiskTool(service)

        result = tool.execute({"student_id": 1, "course_ids": [999]})

        self.assertEqual(
            result,
            {"success": False, "error": "One or more course_ids were not found"},
        )

    def test_missing_course_ids_raises_value_error(self) -> None:
        service = FakeStudentServiceForRisk({}, 200)
        tool = AnalyzeAcademicRiskTool(service)

        with self.assertRaisesRegex(ValueError, "course_ids is required"):
            tool.execute({"student_id": 1})

    def test_non_integer_course_ids_raises_value_error(self) -> None:
        service = FakeStudentServiceForRisk({}, 200)
        tool = AnalyzeAcademicRiskTool(service)

        with self.assertRaisesRegex(
            ValueError, "course_ids must contain only integers"
        ):
            tool.execute({"student_id": 1, "course_ids": ["1"]})


if __name__ == "__main__":
    unittest.main()
