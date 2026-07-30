from __future__ import annotations

import logging
from typing import Any

# A standard library logger rather than flask.current_app.logger: the service
# layer stays framework-agnostic, and the record still reaches the same stderr
# stream the web server collects.
logger = logging.getLogger(__name__)

MAX_TOOL_LOOP_STEPS = 6

SYSTEM_INSTRUCTION = (
    "You are the Smart University Advisor. Use the available tools to look up "
    "real student, course, and enrollment data before answering questions about "
    "a specific student. Always ground your answer in tool results rather than "
    "guessing."
)

STUDENT_SCOPED_TOOLS = frozenset(
    {
        "get_student_profile",
        "get_academic_summary",
        "get_available_courses",
        "get_course_recommendations",
        "build_semester_plan",
        "analyze_academic_risk",
    }
)


class AgentService:
    def __init__(
        self,
        gemini_client: Any | None = None,
        tool_manager: Any | None = None,
    ) -> None:
        self._gemini_client = gemini_client
        self._tool_manager = tool_manager

    @property
    def gemini_client(self) -> Any:
        """Build the real GeminiClient lazily, on first actual use."""
        if self._gemini_client is None:
            from app.ai.gemini_client import GeminiClient

            self._gemini_client = GeminiClient()

        return self._gemini_client

    @property
    def tool_manager(self) -> Any:
        """Build the real ToolManager lazily, on first actual use."""
        if self._tool_manager is None:
            from app.ai.tool_manager import ToolManager
            from app.tools import get_default_tools

            self._tool_manager = ToolManager(get_default_tools())

        return self._tool_manager

    def handle_query(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        if "student_id" not in data:
            return {"error": "student_id is required"}, 400

        student_id = data["student_id"]
        if isinstance(student_id, bool) or not isinstance(student_id, int):
            return {"error": "student_id must be an integer"}, 400
        if student_id <= 0:
            return {"error": "student_id must be greater than zero"}, 400

        if "message" not in data:
            return {"error": "message is required"}, 400

        message = data["message"]
        if not isinstance(message, str) or not message.strip():
            return {"error": "message must be a non-empty string"}, 400

        from google.genai import types

        system_instruction = (
            f"{SYSTEM_INSTRUCTION} The current student's id is {student_id}. Use "
            "this student_id for every student-scoped tool call."
        )
        contents: list[Any] = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=message.strip())],
            )
        ]
        tools = self.tool_manager.get_declarations()
        tools_used: list[str] = []

        for _ in range(MAX_TOOL_LOOP_STEPS):
            try:
                response = self.gemini_client.generate_with_tools(
                    contents,
                    tools,
                    system_instruction=system_instruction,
                )
            except Exception:
                # The client gets a generic 502 on purpose, so the real cause
                # has to be recorded here or it is lost entirely. Diagnosing a
                # revoked API key previously meant running Python by hand
                # inside the container to recover the provider's message.
                # Nothing is re-raised, so the central handler in app.main
                # never sees this and cannot log it a second time.
                logger.exception(
                    "Gemini request failed for student_id=%s after tools=%s",
                    student_id,
                    tools_used or "none",
                )
                return {
                    "error": "Gemini request failed",
                    "tools_used": tools_used,
                }, 502

            function_calls = getattr(response, "function_calls", None)

            if not function_calls:
                answer = getattr(response, "text", None)
                if not isinstance(answer, str) or not answer.strip():
                    return {
                        "error": "Gemini returned no answer and no tool calls",
                        "tools_used": tools_used,
                    }, 502

                return {
                    "student_id": student_id,
                    "message": message,
                    "answer": answer.strip(),
                    "tools_used": tools_used,
                    "status": "ok",
                }, 200

            contents.append(response.candidates[0].content)

            response_parts = []
            for function_call in function_calls:
                tool_name = function_call.name
                arguments = dict(function_call.args or {})
                if tool_name not in tools_used:
                    tools_used.append(tool_name)

                try:
                    if (
                        tool_name in STUDENT_SCOPED_TOOLS
                        and arguments.get("student_id") != student_id
                    ):
                        result = {
                            "success": False,
                            "error": (
                                "student_id must match the authorized "
                                "student for this request"
                            ),
                        }
                    else:
                        result = self.tool_manager.execute(tool_name, arguments)
                except Exception as error:
                    result = {"success": False, "error": str(error)}

                response_parts.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response=result,
                    )
                )

            contents.append(types.Content(role="tool", parts=response_parts))

        return {
            "error": (
                "Reached the maximum number of tool-call steps without a final "
                "answer"
            ),
            "tools_used": tools_used,
        }, 502
