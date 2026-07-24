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


class GetAcademicSummaryTool:
    """Return a student's academic summary through StudentService."""

    name = "get_academic_summary"
    description = (
        "Return a student's academic summary, including completed, active, and "
        "failed course counts, completed credits, and current GPA."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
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
        """Validate arguments and retrieve the student's academic summary."""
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

        summary = self._student_service.get_academic_summary(student_id)

        if summary is None:
            return {
                "success": False,
                "error": "Student not found",
                "student_id": student_id,
            }

        return {
            "success": True,
            "data": summary,
        }


class GetAvailableCoursesTool:
    """Return the courses a student is eligible to enroll in."""

    name = "get_available_courses"
    description = (
        "Return the courses a student has not completed or is not currently "
        "enrolled in and whose prerequisites the student has satisfied."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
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
        """Validate arguments and retrieve the student's available courses."""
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

        available_courses = self._student_service.get_available_courses(student_id)

        if available_courses is None:
            return {
                "success": False,
                "error": "Student not found",
                "student_id": student_id,
            }

        return {
            "success": True,
            "data": available_courses,
        }


class GetCourseRecommendationsTool:
    """Return ranked course recommendations for a student."""

    name = "get_course_recommendations"
    description = (
        "Return ranked course recommendations for a student based on their "
        "current GPA, available courses, and an optional preferred difficulty."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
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
                    },
                    "preferred_difficulty": {
                        "type": "string",
                        "enum": ["easy", "medium", "hard"],
                        "description": "Optional preferred course difficulty.",
                    },
                    "max_recommendations": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "Optional maximum number of recommendations.",
                    },
                },
                "required": ["student_id"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and retrieve course recommendations."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        allowed_keys = {"student_id", "preferred_difficulty", "max_recommendations"}
        unexpected_arguments = set(arguments) - allowed_keys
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

        data: dict[str, Any] = {}

        if "preferred_difficulty" in arguments:
            preferred_difficulty = arguments["preferred_difficulty"]
            if not isinstance(preferred_difficulty, str):
                raise ValueError("preferred_difficulty must be a string")
            data["preferred_difficulty"] = preferred_difficulty

        if "max_recommendations" in arguments:
            max_recommendations = arguments["max_recommendations"]
            if isinstance(max_recommendations, bool) or not isinstance(
                max_recommendations, int
            ):
                raise ValueError("max_recommendations must be an integer")
            data["max_recommendations"] = max_recommendations

        body, status_code = self._student_service.get_course_recommendations(
            student_id, data
        )

        if status_code != 200:
            return {
                "success": False,
                "error": body.get("error", "Request failed"),
            }

        return {
            "success": True,
            "data": body,
        }


class BuildSemesterPlanTool:
    """Build a semester course plan for a student."""

    name = "build_semester_plan"
    description = (
        "Build a semester course plan for a student that fits within their "
        "weekly credit limit, optionally favoring a preferred difficulty."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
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
                    },
                    "max_credits": {
                        "type": "number",
                        "minimum": 1,
                        "description": (
                            "Optional maximum weekly credits. Defaults to the "
                            "student's own maximum weekly credits."
                        ),
                    },
                    "preferred_difficulty": {
                        "type": "string",
                        "enum": ["easy", "medium", "hard"],
                        "description": "Optional preferred course difficulty.",
                    },
                },
                "required": ["student_id"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and build the student's semester plan."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        allowed_keys = {"student_id", "max_credits", "preferred_difficulty"}
        unexpected_arguments = set(arguments) - allowed_keys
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

        data: dict[str, Any] = {}

        if "max_credits" in arguments:
            max_credits = arguments["max_credits"]
            if isinstance(max_credits, bool) or not isinstance(
                max_credits, (int, float)
            ):
                raise ValueError("max_credits must be numeric")
            data["max_credits"] = max_credits

        if "preferred_difficulty" in arguments:
            preferred_difficulty = arguments["preferred_difficulty"]
            if not isinstance(preferred_difficulty, str):
                raise ValueError("preferred_difficulty must be a string")
            data["preferred_difficulty"] = preferred_difficulty

        body, status_code = self._student_service.build_semester_plan(
            student_id, data
        )

        if status_code != 200:
            return {
                "success": False,
                "error": body.get("error", "Request failed"),
            }

        return {
            "success": True,
            "data": body,
        }


class AnalyzeAcademicRiskTool:
    """Analyze the academic risk of a set of courses for a student."""

    name = "analyze_academic_risk"
    description = (
        "Analyze the academic risk of a specific set of courses for a student, "
        "based on their GPA, weekly credit limit, and course difficulty mix."
    )

    def __init__(
        self,
        student_service: StudentService | None = None,
    ) -> None:
        if student_service is None:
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
                    },
                    "course_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "minItems": 1,
                        "description": "The database IDs of the courses to analyze.",
                    },
                },
                "required": ["student_id", "course_ids"],
                "additionalProperties": False,
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and analyze the academic risk of the courses."""
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        unexpected_arguments = set(arguments) - {"student_id", "course_ids"}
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

        if "course_ids" not in arguments:
            raise ValueError("course_ids is required")

        course_ids = arguments["course_ids"]

        if not isinstance(course_ids, list) or not course_ids:
            raise ValueError("course_ids must be a non-empty list")

        if not all(
            isinstance(course_id, int) and not isinstance(course_id, bool)
            for course_id in course_ids
        ):
            raise ValueError("course_ids must contain only integers")

        body, status_code = self._student_service.analyze_risk(
            student_id, {"course_ids": course_ids}
        )

        if status_code != 200:
            return {
                "success": False,
                "error": body.get("error", "Request failed"),
            }

        return {
            "success": True,
            "data": body,
        }
