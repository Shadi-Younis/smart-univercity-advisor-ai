"""Enrollment mutation tools for the AI agent."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.services.enrollment_service import EnrollmentService


class CreatePlannedEnrollmentTool:
    """Create a planned enrollment exclusively through EnrollmentService."""

    name = "create_planned_enrollment"
    description = (
        "Add a course to a student's semester plan with planned status. Call this "
        "only after the user explicitly asks to add or plan that specific course; "
        "never call it for recommendations, previews, or hypothetical plans."
    )

    def __init__(
        self,
        enrollment_service: EnrollmentService | None = None,
    ) -> None:
        if enrollment_service is None:
            from app.services.enrollment_service import EnrollmentService

            enrollment_service = EnrollmentService()

        self._enrollment_service = enrollment_service

    def get_declaration(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "The authenticated student's database ID.",
                    },
                    "course_id": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "The database ID of the course to plan.",
                    },
                    "semester": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 30,
                        "description": "The semester for the planned enrollment.",
                    },
                },
                "required": ["student_id", "course_id", "semester"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        allowed_arguments = {"student_id", "course_id", "semester"}
        unexpected_arguments = set(arguments) - allowed_arguments
        if unexpected_arguments:
            names = ", ".join(sorted(unexpected_arguments))
            raise ValueError(f"unexpected argument(s): {names}")

        for required_argument in ("student_id", "course_id", "semester"):
            if required_argument not in arguments:
                raise ValueError(f"{required_argument} is required")

        student_id = arguments["student_id"]
        if isinstance(student_id, bool) or not isinstance(student_id, int):
            raise ValueError("student_id must be an integer")
        if student_id <= 0:
            raise ValueError("student_id must be greater than zero")

        course_id = arguments["course_id"]
        if isinstance(course_id, bool) or not isinstance(course_id, int):
            raise ValueError("course_id must be an integer")
        if course_id <= 0:
            raise ValueError("course_id must be greater than zero")

        semester = arguments["semester"]
        if not isinstance(semester, str):
            raise ValueError("semester must be a string")
        semester = semester.strip()
        if not semester:
            raise ValueError("semester must not be empty")
        if len(semester) > 30:
            raise ValueError("semester must be at most 30 characters")

        body, status_code = self._enrollment_service.create_enrollment(
            {
                "student_id": student_id,
                "course_id": course_id,
                "semester": semester,
            }
        )

        if status_code != 201:
            result = {
                "success": False,
                "error": body.get("error", "Enrollment could not be created"),
            }
            if "missing_prerequisites" in body:
                result["missing_prerequisites"] = body["missing_prerequisites"]
            return result

        return {
            "success": True,
            "data": body,
        }
