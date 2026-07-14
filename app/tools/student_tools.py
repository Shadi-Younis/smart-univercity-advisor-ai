"""Student-related function tools."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.services.student_service import StudentService


class GetStudentProfileTool:
    """Return the academic profile of one student through StudentService."""

    name = "get_student_profile"
    description = (
        "Return the academic profile of a student, including name, department, "
        "year level, GPA, student number, email, and maximum weekly credits."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
            # Import lazily so unit tests using a fake service do not load
            # repositories, psycopg2, or the database layer.
            from app.services.student_service import StudentService

            student_service = StudentService()

        self._student_service = student_service

    def get_declaration(self) -> dict[str, Any]:
        """Return the SDK-independent declaration for this tool."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "student_id": {
                        "type": "integer",
                        "description": "The database ID of the student.",
                    }
                },
                "required": ["student_id"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and retrieve the student profile."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        unexpected_arguments = set(arguments) - {"student_id"}
        if unexpected_arguments:
            names = ", ".join(sorted(unexpected_arguments))
            raise ValueError(f"unexpected argument(s): {names}")

        if "student_id" not in arguments:
            raise ValueError("student_id is required")

        student_id = arguments["student_id"]

        if isinstance(student_id, bool) or not isinstance(student_id, int):
            raise ValueError("student_id must be an integer")

        if student_id <= 0:
            raise ValueError("student_id must be greater than zero")

        profile = self._student_service.get_student_profile(student_id)

        if profile is None:
            return {
                "success": False,
                "error": "Student not found",
                "student_id": student_id,
            }

        return {
            "success": True,
            "data": profile,
        }