"""Course-related function tools."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.services.course_service import CourseService


class GetCourseDetailsTool:
    """Return the full details of one course through CourseService."""

    name = "get_course_details"
    description = (
        "Return the full details of a course, including its instructor and "
        "prerequisites."
    )

    def __init__(
        self,
        course_service: CourseService | None = None,
    ) -> None:
        if course_service is None:
            from app.services.course_service import CourseService

            course_service = CourseService()

        self._course_service = course_service

    def get_declaration(self) -> dict[str, Any]:
        """Return the SDK-independent declaration for this tool."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "course_id": {
                        "type": "integer",
                        "description": "The database ID of the course.",
                    }
                },
                "required": ["course_id"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and retrieve the course details."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        unexpected_arguments = set(arguments) - {"course_id"}
        if unexpected_arguments:
            names = ", ".join(sorted(unexpected_arguments))
            raise ValueError(f"unexpected argument(s): {names}")

        if "course_id" not in arguments:
            raise ValueError("course_id is required")

        course_id = arguments["course_id"]

        if isinstance(course_id, bool) or not isinstance(course_id, int):
            raise ValueError("course_id must be an integer")

        if course_id <= 0:
            raise ValueError("course_id must be greater than zero")

        course = self._course_service.get_course_details(course_id)

        if course is None:
            return {
                "success": False,
                "error": "Course not found",
                "course_id": course_id,
            }

        return {
            "success": True,
            "data": course,
        }


class SearchCoursesTool:
    """Search courses by department, difficulty, credits, or instructor."""

    name = "search_courses"
    description = (
        "Search the course catalog with optional filters for department, "
        "difficulty, credits, and instructor."
    )

    def __init__(
        self,
        course_service: CourseService | None = None,
    ) -> None:
        if course_service is None:
            from app.services.course_service import CourseService

            course_service = CourseService()

        self._course_service = course_service

    def get_declaration(self) -> dict[str, Any]:
        """Return the SDK-independent declaration for this tool."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "department": {
                        "type": "string",
                        "description": "Optional department name filter.",
                    },
                    "difficulty": {
                        "type": "string",
                        "enum": ["easy", "medium", "hard"],
                        "description": "Optional difficulty level filter.",
                    },
                    "credits": {
                        "type": "integer",
                        "description": "Optional exact credits filter.",
                    },
                    "instructor": {
                        "type": "string",
                        "description": (
                            "Optional instructor ID or partial instructor name "
                            "filter."
                        ),
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and search the course catalog."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        allowed_keys = {"department", "difficulty", "credits", "instructor"}
        unexpected_arguments = set(arguments) - allowed_keys
        if unexpected_arguments:
            names = ", ".join(sorted(unexpected_arguments))
            raise ValueError(f"unexpected argument(s): {names}")

        filters: dict[str, str] = {}

        for key in ("department", "difficulty", "instructor"):
            if key in arguments:
                value = arguments[key]
                if not isinstance(value, str):
                    raise ValueError(f"{key} must be a string")
                filters[key] = value

        if "credits" in arguments:
            credits = arguments["credits"]
            if isinstance(credits, bool) or not isinstance(credits, int):
                raise ValueError("credits must be an integer")
            filters["credits"] = str(credits)

        try:
            courses = self._course_service.get_courses(filters)
        except ValueError as error:
            return {
                "success": False,
                "error": str(error),
            }

        return {
            "success": True,
            "data": courses,
        }
