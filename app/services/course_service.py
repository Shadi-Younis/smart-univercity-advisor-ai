from decimal import Decimal
from typing import Any

from app.repositories.course_repository import CourseRepository


class CourseService:
    def __init__(self, course_repository: CourseRepository | None = None) -> None:
        self.course_repository = course_repository or CourseRepository()

    def get_courses(self, filters: dict[str, str]) -> list[dict[str, Any]]:
        normalized_filters: dict[str, Any] = {}

        department = filters.get("department")
        if department:
            normalized_filters["department"] = department.strip()

        difficulty = filters.get("difficulty")
        if difficulty:
            normalized_filters["difficulty"] = difficulty.strip()

        credits = filters.get("credits")
        if credits:
            try:
                normalized_filters["credits"] = int(credits)
            except ValueError:
                raise ValueError("credits must be an integer") from None

        instructor = filters.get("instructor")
        if instructor:
            normalized_filters["instructor"] = instructor.strip()

        return self.course_repository.find_all(normalized_filters)

    def get_course_details(self, course_id: int) -> dict[str, Any] | None:
        course = self.course_repository.find_by_id(course_id)
        if not course:
            return None

        prerequisites = self.course_repository.find_prerequisites_by_course_id(course_id)

        return {
            "id": course["id"],
            "code": course["code"],
            "name": course["name"],
            "department": course["department"],
            "credits": course["credits"],
            "difficulty_level": course["difficulty_level"],
            "estimated_weekly_hours": course["estimated_weekly_hours"],
            "description": course["description"],
            "instructor": {
                "id": course["instructor_id"],
                "name": course["instructor_name"],
                "email": course["instructor_email"],
            },
            "prerequisites": [
                {
                    "id": prerequisite["prerequisite_course_id"],
                    "code": prerequisite["code"],
                    "name": prerequisite["name"],
                    "minimum_grade": self._to_number(prerequisite["minimum_grade"]),
                }
                for prerequisite in prerequisites
            ],
        }

    @staticmethod
    def _to_number(value: Any) -> Any:
        if isinstance(value, Decimal):
            as_float = float(value)
            if as_float.is_integer():
                return int(as_float)
            return as_float
        return value
