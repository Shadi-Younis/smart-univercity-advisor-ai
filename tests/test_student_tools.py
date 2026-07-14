"""Unit tests for student function tools."""

from __future__ import annotations

import unittest
from typing import Any

from app.tools.student_tools import GetStudentProfileTool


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


if __name__ == "__main__":
    unittest.main()
