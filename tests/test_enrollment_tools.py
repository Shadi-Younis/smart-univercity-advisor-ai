from __future__ import annotations

import unittest
from typing import Any

from app.ai.tool_manager import ToolManager
from app.tools import get_default_tools
from app.tools.enrollment_tools import CreatePlannedEnrollmentTool


class FakeEnrollmentService:
    def __init__(
        self,
        response: tuple[dict[str, Any], int],
    ) -> None:
        self.response = response
        self.received_data: dict[str, Any] | None = None

    def create_enrollment(
        self,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        self.received_data = data
        return self.response


class CreatePlannedEnrollmentToolTests(unittest.TestCase):
    def test_successful_planned_enrollment(self) -> None:
        service = FakeEnrollmentService(
            (
                {
                    "message": "Enrollment created successfully",
                    "enrollment": {
                        "id": 9,
                        "student_id": 1,
                        "course_id": 2,
                        "semester": "2027A",
                        "status": "planned",
                    },
                },
                201,
            )
        )
        tool = CreatePlannedEnrollmentTool(service)

        result = tool.execute(
            {"student_id": 1, "course_id": 2, "semester": " 2027A "}
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["enrollment"]["status"], "planned")
        self.assertEqual(
            service.received_data,
            {"student_id": 1, "course_id": 2, "semester": "2027A"},
        )

    def test_invalid_arguments_are_rejected_before_service_call(self) -> None:
        invalid_arguments = (
            {"student_id": True, "course_id": 2, "semester": "2027A"},
            {"student_id": 1, "course_id": False, "semester": "2027A"},
            {"student_id": 1, "course_id": 2, "semester": "   "},
            {"student_id": 1, "course_id": 2},
            {"student_id": 1, "course_id": 2, "semester": "2027A", "extra": 1},
        )

        for arguments in invalid_arguments:
            service = FakeEnrollmentService(({}, 201))
            with self.subTest(arguments=arguments):
                with self.assertRaises(ValueError):
                    CreatePlannedEnrollmentTool(service).execute(arguments)
                self.assertIsNone(service.received_data)

    def test_duplicate_planned_enrollment_returns_structured_error(self) -> None:
        service = FakeEnrollmentService(
            ({"error": "Student already enrolled in this course"}, 400)
        )

        result = CreatePlannedEnrollmentTool(service).execute(
            {"student_id": 1, "course_id": 2, "semester": "2027A"}
        )

        self.assertEqual(
            result,
            {
                "success": False,
                "error": "Student already enrolled in this course",
            },
        )

    def test_passed_course_rejection_returns_structured_error(self) -> None:
        service = FakeEnrollmentService(({"error": "Course already passed"}, 400))

        result = CreatePlannedEnrollmentTool(service).execute(
            {"student_id": 1, "course_id": 2, "semester": "2027A"}
        )

        self.assertFalse(result["success"])
        self.assertEqual(result["error"], "Course already passed")

    def test_missing_prerequisite_details_are_preserved(self) -> None:
        missing = [{"id": 4, "code": "CS101", "minimum_grade": 60}]
        service = FakeEnrollmentService(
            (
                {
                    "error": "Course prerequisites not satisfied",
                    "missing_prerequisites": missing,
                },
                400,
            )
        )

        result = CreatePlannedEnrollmentTool(service).execute(
            {"student_id": 1, "course_id": 2, "semester": "2027A"}
        )

        self.assertFalse(result["success"])
        self.assertEqual(result["missing_prerequisites"], missing)

    def test_failed_course_retake_in_later_semester_delegates_successfully(self) -> None:
        service = FakeEnrollmentService(
            (
                {
                    "message": "Enrollment created successfully",
                    "enrollment": {
                        "id": 10,
                        "student_id": 1,
                        "course_id": 2,
                        "semester": "2027B",
                        "status": "planned",
                    },
                },
                201,
            )
        )

        result = CreatePlannedEnrollmentTool(service).execute(
            {"student_id": 1, "course_id": 2, "semester": "2027B"}
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["enrollment"]["semester"], "2027B")

    def test_registration_and_declaration(self) -> None:
        tools = get_default_tools()
        manager = ToolManager(tools)
        declarations = manager.get_declarations()
        declaration = next(
            item for item in declarations
            if item["name"] == "create_planned_enrollment"
        )

        self.assertEqual(len(tools), 9)
        self.assertEqual(
            declaration["parameters"]["required"],
            ["student_id", "course_id", "semester"],
        )
        self.assertFalse(declaration["parameters"]["additionalProperties"])
        self.assertEqual(
            declaration["parameters"]["properties"]["student_id"]["type"],
            "integer",
        )
        self.assertEqual(
            declaration["parameters"]["properties"]["course_id"]["type"],
            "integer",
        )


if __name__ == "__main__":
    unittest.main()
