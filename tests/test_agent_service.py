"""Unit tests for AgentService's agentic tool-call loop."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any

from app.ai.tool_manager import ToolManager
from app.services.agent_service import MAX_TOOL_LOOP_STEPS, AgentService


class FakeFunctionCall:
    def __init__(self, name: str, args: dict[str, Any] | None = None) -> None:
        self.name = name
        self.args = args or {}


class FakeContent:
    """Stand-in for types.Content; only needs to survive a round trip."""

    def __init__(self, marker: str) -> None:
        self.marker = marker


class FakeResponse:
    def __init__(
        self,
        *,
        function_calls: list[FakeFunctionCall] | None = None,
        text: str | None = None,
        content_marker: str = "model-turn",
    ) -> None:
        self.function_calls = function_calls
        self.text = text
        self.candidates = [SimpleNamespace(content=FakeContent(content_marker))]


class FakeGeminiClient:
    def __init__(
        self,
        responses: list[FakeResponse] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._responses = list(responses or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def generate_with_tools(
        self,
        contents: list[Any],
        tools: list[dict[str, Any]],
        system_instruction: str | None = None,
    ) -> FakeResponse:
        self.calls.append(
            {
                "contents": list(contents),
                "tools": tools,
                "system_instruction": system_instruction,
            }
        )
        if self.error is not None:
            raise self.error
        return self._responses.pop(0)


class FakeTool:
    def __init__(
        self,
        name: str,
        result: dict[str, Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.name = name
        self.description = f"Description for {name}"
        self.result = result if result is not None else {"success": True}
        self.error = error
        self.received_arguments: dict[str, Any] | None = None

    def get_declaration(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self.received_arguments = arguments
        if self.error is not None:
            raise self.error
        return self.result


class AgentServiceValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = AgentService(
            gemini_client=FakeGeminiClient(),
            tool_manager=ToolManager([FakeTool("noop")]),
        )

    def test_missing_student_id_returns_400(self) -> None:
        body, status = self.service.handle_query({"message": "hi"})
        self.assertEqual(status, 400)
        self.assertIn("student_id", body["error"])

    def test_non_integer_student_id_returns_400(self) -> None:
        body, status = self.service.handle_query({"student_id": "1", "message": "hi"})
        self.assertEqual(status, 400)

    def test_boolean_student_id_returns_400(self) -> None:
        body, status = self.service.handle_query({"student_id": True, "message": "hi"})
        self.assertEqual(status, 400)

    def test_non_positive_student_id_returns_400(self) -> None:
        body, status = self.service.handle_query({"student_id": 0, "message": "hi"})
        self.assertEqual(status, 400)

    def test_missing_message_returns_400(self) -> None:
        body, status = self.service.handle_query({"student_id": 1})
        self.assertEqual(status, 400)
        self.assertIn("message", body["error"])

    def test_whitespace_only_message_returns_400(self) -> None:
        body, status = self.service.handle_query({"student_id": 1, "message": "   "})
        self.assertEqual(status, 400)


class AgentServiceLazyConstructionTests(unittest.TestCase):
    def test_defaults_are_not_constructed_in_init(self) -> None:
        service = AgentService()
        self.assertIsNone(service._gemini_client)
        self.assertIsNone(service._tool_manager)


class AgentServiceLoopTests(unittest.TestCase):
    def test_create_planned_enrollment_call_executes_and_returns_tool_response(
        self,
    ) -> None:
        enrollment_tool = FakeTool(
            "create_planned_enrollment",
            {
                "success": True,
                "data": {
                    "enrollment": {
                        "student_id": 1,
                        "course_id": 2,
                        "semester": "2027A",
                        "status": "planned",
                    }
                },
            },
        )
        gemini_client = FakeGeminiClient(
            [
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall(
                            "create_planned_enrollment",
                            {
                                "student_id": 1,
                                "course_id": 2,
                                "semester": "2027A",
                            },
                        )
                    ]
                ),
                FakeResponse(
                    function_calls=None,
                    text="The course was added to your semester plan.",
                ),
            ]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([enrollment_tool]),
        )

        body, status = service.handle_query(
            {
                "student_id": 1,
                "message": "Add course 2 to my 2027A semester plan.",
            }
        )

        self.assertEqual(status, 200)
        self.assertEqual(body["tools_used"], ["create_planned_enrollment"])
        self.assertEqual(
            enrollment_tool.received_arguments,
            {"student_id": 1, "course_id": 2, "semester": "2027A"},
        )
        tool_content = gemini_client.calls[1]["contents"][-1]
        self.assertEqual(tool_content.role, "tool")
        self.assertEqual(
            tool_content.parts[0].function_response.response["success"],
            True,
        )
        self.assertIn(
            "only when the user explicitly asks",
            gemini_client.calls[0]["system_instruction"],
        )

    def test_create_planned_enrollment_cannot_target_another_student(self) -> None:
        enrollment_tool = FakeTool("create_planned_enrollment")
        gemini_client = FakeGeminiClient(
            [
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall(
                            "create_planned_enrollment",
                            {
                                "student_id": 2,
                                "course_id": 3,
                                "semester": "2027A",
                            },
                        )
                    ]
                ),
                FakeResponse(function_calls=None, text="I could not add it."),
            ]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([enrollment_tool]),
        )

        body, status = service.handle_query(
            {"student_id": 1, "message": "Add course 3 to my plan."}
        )

        self.assertEqual(status, 200)
        self.assertIsNone(enrollment_tool.received_arguments)
        response = (
            gemini_client.calls[1]["contents"][-1]
            .parts[0]
            .function_response.response
        )
        self.assertFalse(response["success"])
        self.assertIn("authenticated student", response["error"])

    def test_direct_answer_with_no_tool_calls(self) -> None:
        gemini_client = FakeGeminiClient(
            [FakeResponse(function_calls=None, text="Hello there")]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([FakeTool("noop")]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 200)
        self.assertEqual(body["answer"], "Hello there")
        self.assertEqual(body["tools_used"], [])
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["student_id"], 1)
        self.assertEqual(len(gemini_client.calls), 1)

    def test_three_chained_tool_calls_accumulate_in_order(self) -> None:
        profile_tool = FakeTool(
            "get_student_profile", {"success": True, "data": {"current_gpa": 65}}
        )
        available_tool = FakeTool(
            "get_available_courses", {"success": True, "data": [{"id": 1}]}
        )
        plan_tool = FakeTool(
            "build_semester_plan", {"success": True, "data": {"courses": [{"id": 1}]}}
        )
        risk_tool = FakeTool(
            "analyze_academic_risk", {"success": True, "data": {"risk_level": "Medium"}}
        )

        gemini_client = FakeGeminiClient(
            [
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall("get_student_profile", {"student_id": 1})
                    ]
                ),
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall("get_available_courses", {"student_id": 1})
                    ]
                ),
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall("build_semester_plan", {"student_id": 1}),
                        FakeFunctionCall(
                            "analyze_academic_risk",
                            {"student_id": 1, "course_ids": [1]},
                        ),
                    ]
                ),
                FakeResponse(
                    function_calls=None,
                    text="Here is your semester plan and its risk level.",
                ),
            ]
        )
        tool_manager = ToolManager(
            [profile_tool, available_tool, plan_tool, risk_tool]
        )
        service = AgentService(gemini_client=gemini_client, tool_manager=tool_manager)

        body, status = service.handle_query(
            {
                "student_id": 1,
                "message": "Build me a semester plan and tell me if it's risky.",
            }
        )

        self.assertEqual(status, 200)
        self.assertEqual(
            body["tools_used"],
            [
                "get_student_profile",
                "get_available_courses",
                "build_semester_plan",
                "analyze_academic_risk",
            ],
        )
        self.assertEqual(len(gemini_client.calls), 4)
        self.assertEqual(profile_tool.received_arguments, {"student_id": 1})
        self.assertEqual(
            risk_tool.received_arguments, {"student_id": 1, "course_ids": [1]}
        )

    def test_tool_exception_is_caught_and_fed_back_without_crashing(self) -> None:
        failing_tool = FakeTool(
            "get_student_profile", error=RuntimeError("db exploded")
        )

        gemini_client = FakeGeminiClient(
            [
                FakeResponse(
                    function_calls=[
                        FakeFunctionCall("get_student_profile", {"student_id": 1})
                    ]
                ),
                FakeResponse(
                    function_calls=None, text="I could not fetch the profile."
                ),
            ]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([failing_tool]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 200)
        self.assertEqual(body["tools_used"], ["get_student_profile"])

        second_call_contents = gemini_client.calls[1]["contents"]
        self.assertEqual(second_call_contents[-2].marker, "model-turn")
        self.assertEqual(second_call_contents[-1].role, "tool")
        function_response_part = second_call_contents[-1].parts[0]
        self.assertIsNotNone(function_response_part.function_response)
        self.assertEqual(
            function_response_part.function_response.response,
            {"success": False, "error": "db exploded"},
        )

    def test_multiple_function_responses_share_one_tool_content_after_model(self) -> None:
        model_content = FakeContent("two-calls")
        first_response = FakeResponse(
            function_calls=[FakeFunctionCall("first"), FakeFunctionCall("second")]
        )
        first_response.candidates[0].content = model_content
        gemini_client = FakeGeminiClient(
            [first_response, FakeResponse(function_calls=None, text="Done")]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([FakeTool("first"), FakeTool("second")]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 200)
        self.assertEqual(body["tools_used"], ["first", "second"])
        next_contents = gemini_client.calls[1]["contents"]
        self.assertIs(next_contents[-2], model_content)
        self.assertEqual(next_contents[-1].role, "tool")
        self.assertEqual(len(next_contents[-1].parts), 2)
        self.assertTrue(
            all(part.function_response is not None for part in next_contents[-1].parts)
        )

    def test_unknown_tool_call_is_caught_and_fed_back_without_crashing(self) -> None:
        gemini_client = FakeGeminiClient(
            [
                FakeResponse(
                    function_calls=[FakeFunctionCall("does_not_exist", {})]
                ),
                FakeResponse(function_calls=None, text="Final answer."),
            ]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([FakeTool("noop")]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 200)
        self.assertEqual(body["tools_used"], ["does_not_exist"])

    def test_step_cap_reached_returns_clear_error(self) -> None:
        tool = FakeTool("get_student_profile")
        responses = [
            FakeResponse(
                function_calls=[
                    FakeFunctionCall("get_student_profile", {"student_id": 1})
                ]
            )
            for _ in range(MAX_TOOL_LOOP_STEPS)
        ]
        gemini_client = FakeGeminiClient(responses)
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([tool]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 502)
        self.assertIn("maximum number of tool-call steps", body["error"])
        self.assertEqual(body["tools_used"], ["get_student_profile"])
        self.assertEqual(len(gemini_client.calls), MAX_TOOL_LOOP_STEPS)

    def test_gemini_client_error_returns_clean_502(self) -> None:
        gemini_client = FakeGeminiClient(error=RuntimeError("bad api key"))
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([FakeTool("noop")]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 502)
        self.assertEqual(body["error"], "Gemini request failed")
        self.assertEqual(body["tools_used"], [])

    def test_empty_final_text_returns_clean_502(self) -> None:
        gemini_client = FakeGeminiClient(
            [FakeResponse(function_calls=None, text="   ")]
        )
        service = AgentService(
            gemini_client=gemini_client,
            tool_manager=ToolManager([FakeTool("noop")]),
        )

        body, status = service.handle_query({"student_id": 1, "message": "hi"})

        self.assertEqual(status, 502)
        self.assertEqual(body["tools_used"], [])


if __name__ == "__main__":
    unittest.main()
