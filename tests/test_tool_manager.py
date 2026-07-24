"""Unit tests for ToolManager."""

from __future__ import annotations

import unittest
from typing import Any

from app.ai.tool_manager import ToolManager
from app.tools import get_default_tools


class FakeTool:
    def __init__(
        self,
        name: str,
        result: dict[str, Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.name = name
        self.description = f"Description for {name}"
        self.result = result if result is not None else {"tool": name}
        self.error = error
        self.received_arguments: dict[str, Any] | None = None

    def get_declaration(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {"type": "object"},
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self.received_arguments = arguments
        if self.error is not None:
            raise self.error
        return self.result


class ToolManagerTests(unittest.TestCase):
    def test_empty_manager_returns_no_declarations(self) -> None:
        self.assertEqual(ToolManager().get_declarations(), [])

    def test_constructor_registers_supplied_tools(self) -> None:
        tool = FakeTool("first")

        manager = ToolManager([tool])

        self.assertEqual(manager.get_declarations(), [tool.get_declaration()])

    def test_register_adds_a_tool(self) -> None:
        manager = ToolManager()
        tool = FakeTool("first")

        manager.register(tool)

        self.assertEqual(manager.get_declarations(), [tool.get_declaration()])

    def test_registration_order_is_preserved(self) -> None:
        first = FakeTool("first")
        second = FakeTool("second")
        manager = ToolManager([first, second])

        declarations = manager.get_declarations()

        self.assertEqual(
            [declaration["name"] for declaration in declarations],
            ["first", "second"],
        )

    def test_duplicate_tool_name_raises_value_error(self) -> None:
        manager = ToolManager([FakeTool("duplicate")])

        with self.assertRaisesRegex(ValueError, "already registered"):
            manager.register(FakeTool("duplicate"))

    def test_empty_tool_name_is_rejected(self) -> None:
        manager = ToolManager()

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            manager.register(FakeTool("   "))

    def test_get_declarations_returns_tool_declarations(self) -> None:
        tool = FakeTool("profile")
        manager = ToolManager([tool])

        self.assertEqual(manager.get_declarations()[0], tool.get_declaration())

    def test_execute_routes_to_the_correct_tool(self) -> None:
        first = FakeTool("first", {"selected": "first"})
        second = FakeTool("second", {"selected": "second"})
        manager = ToolManager([first, second])

        result = manager.execute("second", {"value": 1})

        self.assertEqual(result, {"selected": "second"})
        self.assertIsNone(first.received_arguments)

    def test_execute_passes_arguments_unchanged(self) -> None:
        tool = FakeTool("first")
        manager = ToolManager([tool])
        arguments = {"student_id": 1}

        manager.execute("first", arguments)

        self.assertIs(tool.received_arguments, arguments)

    def test_unknown_tool_raises_value_error(self) -> None:
        manager = ToolManager()

        with self.assertRaisesRegex(ValueError, "unknown tool"):
            manager.execute("missing", {})

    def test_default_registration_contains_exactly_eight_read_analysis_tools(
        self,
    ) -> None:
        names = [tool.name for tool in get_default_tools()]
        self.assertEqual(
            names,
            [
                "get_student_profile",
                "get_academic_summary",
                "get_available_courses",
                "get_course_recommendations",
                "build_semester_plan",
                "analyze_academic_risk",
                "get_course_details",
                "search_courses",
            ],
        )

    def test_empty_tool_name_is_rejected_by_execute(self) -> None:
        manager = ToolManager()

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            manager.execute("  ", {})

    def test_non_dictionary_arguments_are_rejected(self) -> None:
        manager = ToolManager([FakeTool("first")])

        with self.assertRaisesRegex(ValueError, "dictionary"):
            manager.execute("first", [])  # type: ignore[arg-type]

    def test_tool_exceptions_are_not_swallowed(self) -> None:
        error = RuntimeError("tool failed")
        manager = ToolManager([FakeTool("first", error=error)])

        with self.assertRaises(RuntimeError) as context:
            manager.execute("first", {})

        self.assertIs(context.exception, error)


if __name__ == "__main__":
    unittest.main()
