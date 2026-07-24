from decimal import Decimal
import math
from typing import Any

from app.repositories.course_repository import CourseRepository
from app.repositories.enrollment_repository import EnrollmentRepository
from app.repositories.student_repository import StudentRepository
from app.repositories.user_repository import UserRepository


class StudentService:
    def __init__(
        self,
        student_repository: StudentRepository | None = None,
        user_repository: UserRepository | None = None,
        enrollment_repository: EnrollmentRepository | None = None,
        course_repository: CourseRepository | None = None,
    ) -> None:
        self.student_repository = student_repository or StudentRepository()
        self.user_repository = user_repository or UserRepository()
        self.enrollment_repository = enrollment_repository or EnrollmentRepository()
        self.course_repository = course_repository or CourseRepository()

    def get_student_profile(self, student_id: int) -> dict[str, Any] | None:
        student = self.student_repository.find_by_id(student_id)
        if not student:
            return None

        user = self.user_repository.find_by_id(student["user_id"])
        if not user:
            return None

        return {
            "student_id": student["id"],
            "user_id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "student_number": student["student_number"],
            "department": student["department"],
            "year_level": student["year_level"],
            "current_gpa": self._to_float(student["current_gpa"]),
            "max_weekly_credits": student["max_weekly_credits"],
        }

    def update_student_profile(
        self,
        student_id: int,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        department = data.get("department")
        if not isinstance(department, str) or not department.strip():
            return {"error": "department is required"}, 400
        department = department.strip()
        if len(department) > 120:
            return {"error": "department must be at most 120 characters"}, 400

        year_level = data.get("year_level")
        if isinstance(year_level, bool) or not isinstance(year_level, int):
            return {"error": "year_level must be an integer"}, 400
        if year_level < 1 or year_level > 6:
            return {"error": "year_level must be between 1 and 6"}, 400

        max_weekly_credits = data.get("max_weekly_credits")
        if isinstance(max_weekly_credits, bool) or not isinstance(
            max_weekly_credits, int
        ):
            return {"error": "max_weekly_credits must be an integer"}, 400
        if max_weekly_credits < 1 or max_weekly_credits > 30:
            return {"error": "max_weekly_credits must be between 1 and 30"}, 400

        student = self.student_repository.update_profile(
            student_id,
            department,
            year_level,
            max_weekly_credits,
        )
        if not student:
            return {"error": "Student not found"}, 404

        profile = self.get_student_profile(student_id)
        return {
            "message": "Profile updated successfully",
            "profile": profile,
        }, 200

    def get_academic_summary(self, student_id: int) -> dict[str, Any] | None:
        summary = self.student_repository.get_academic_summary_data(student_id)
        if not summary:
            return None

        return {
            "student_id": summary["student_id"],
            "completed_courses_count": summary["completed_courses_count"],
            "active_courses_count": summary["active_courses_count"],
            "failed_courses_count": summary["failed_courses_count"],
            "completed_credits": summary["completed_credits"],
            "current_gpa": self._to_float(summary["current_gpa"]),
        }

    def get_available_courses(self, student_id: int) -> list[dict[str, Any]] | None:
        if not self.student_repository.find_by_id(student_id):
            return None

        completed_courses = self.enrollment_repository.get_completed_courses(student_id)
        active_courses = self.enrollment_repository.get_active_or_planned_courses(
            student_id
        )
        all_courses = self.course_repository.get_all_courses()

        completed_grades_by_course_id = {
            course["course_id"]: course["grade"] for course in completed_courses
        }
        passed_course_ids = set(completed_grades_by_course_id)
        active_course_ids = {course["course_id"] for course in active_courses}

        available_courses = []
        for course in all_courses:
            if course["id"] in passed_course_ids or course["id"] in active_course_ids:
                continue

            prerequisites = self.course_repository.get_prerequisites(course["id"])
            if not self._get_missing_prerequisites(
                prerequisites, completed_grades_by_course_id
            ):
                available_courses.append(
                    {
                        "id": course["id"],
                        "code": course["code"],
                        "name": course["name"],
                        "credits": course["credits"],
                        "difficulty_level": course["difficulty_level"],
                        "estimated_weekly_hours": course["estimated_weekly_hours"],
                    }
                )

        return available_courses

    def get_course_recommendations(
        self,
        student_id: int,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        student = self.student_repository.find_by_id(student_id)
        if not student:
            return {"error": "Student not found"}, 404

        preferred_difficulty = data.get("preferred_difficulty")
        if preferred_difficulty:
            preferred_difficulty = str(preferred_difficulty).strip()
            if preferred_difficulty not in {"easy", "medium", "hard"}:
                return {
                    "error": "preferred_difficulty must be one of: easy, medium, hard"
                }, 400

        max_recommendations = data.get("max_recommendations", 3)
        if isinstance(max_recommendations, bool) or not isinstance(
            max_recommendations, int
        ):
            return {"error": "max_recommendations must be an integer"}, 400
        if max_recommendations < 1:
            return {"error": "max_recommendations must be at least 1"}, 400

        available_courses = self.get_available_courses(student_id)
        if available_courses is None:
            return {"error": "Student not found"}, 404

        current_gpa = self._to_float(student["current_gpa"])
        ranked_courses = sorted(
            available_courses,
            key=lambda course: self._recommendation_score(
                course,
                current_gpa,
                preferred_difficulty,
            ),
            reverse=True,
        )

        recommendations = [
            {
                "id": course["id"],
                "code": course["code"],
                "name": course["name"],
                "credits": course["credits"],
                "difficulty_level": course["difficulty_level"],
                "reason": (
                    "Recommended because prerequisites are satisfied; GPA is not "
                    "available yet, so it was not used for ranking."
                    if current_gpa is None
                    else (
                        "Recommended because prerequisites are satisfied and it "
                        "fits the selected difficulty preferences."
                    )
                ),
            }
            for course in ranked_courses[:max_recommendations]
        ]

        return {
            "student_id": student_id,
            "recommendations": recommendations,
        }, 200

    def build_semester_plan(
        self,
        student_id: int,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        student = self.student_repository.find_by_id(student_id)
        if not student:
            return {"error": "Student not found"}, 404

        max_credits = data.get("max_credits", student["max_weekly_credits"])
        if isinstance(max_credits, bool) or not isinstance(max_credits, (int, float)):
            return {"error": "max_credits must be numeric"}, 400
        if not math.isfinite(max_credits) or max_credits < 1:
            return {"error": "max_credits must be a finite number of at least 1"}, 400
        if max_credits > student["max_weekly_credits"]:
            return {
                "error": (
                    "max_credits cannot exceed the student's configured "
                    "credit limit"
                )
            }, 400

        preferred_difficulty = data.get("preferred_difficulty")
        if preferred_difficulty:
            preferred_difficulty = str(preferred_difficulty).strip()
            if preferred_difficulty not in {"easy", "medium", "hard"}:
                return {
                    "error": "preferred_difficulty must be one of: easy, medium, hard"
                }, 400

        available_courses = self.get_available_courses(student_id)
        if available_courses is None:
            return {"error": "Student not found"}, 404

        ranked_courses = sorted(
            available_courses,
            key=lambda course: (
                course["difficulty_level"] == preferred_difficulty,
                -course["credits"],
            ),
            reverse=True,
        )

        selected_courses = []
        total_credits = 0
        estimated_weekly_hours = 0
        for course in ranked_courses:
            if total_credits + course["credits"] > max_credits:
                continue

            total_credits += course["credits"]
            estimated_weekly_hours += course["estimated_weekly_hours"]
            selected_courses.append(
                {
                    "id": course["id"],
                    "code": course["code"],
                    "name": course["name"],
                    "credits": course["credits"],
                    "difficulty_level": course["difficulty_level"],
                    "estimated_weekly_hours": course["estimated_weekly_hours"],
                    "reason": (
                        "Selected because it is available and fits within the "
                        "credit limit."
                    ),
                }
            )

        return {
            "student_id": student_id,
            "max_credits": max_credits,
            "total_credits": total_credits,
            "estimated_weekly_hours": estimated_weekly_hours,
            "courses": selected_courses,
        }, 200

    def analyze_risk(
        self,
        student_id: int,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        student = self.student_repository.find_by_id(student_id)
        if not student:
            return {"error": "Student not found"}, 404

        if "course_ids" not in data:
            return {"error": "course_ids is required"}, 400

        course_ids = data["course_ids"]
        if not isinstance(course_ids, list) or not course_ids:
            return {"error": "course_ids must be a non-empty list"}, 400

        if not all(
            isinstance(course_id, int) and not isinstance(course_id, bool)
            for course_id in course_ids
        ):
            return {"error": "course_ids must contain only integers"}, 400

        course_ids = list(dict.fromkeys(course_ids))

        courses = []
        for course_id in course_ids:
            course = self.course_repository.find_by_id(course_id)
            if course is None:
                return {"error": "One or more course_ids were not found"}, 400
            courses.append(course)

        passed_courses = self.enrollment_repository.get_completed_courses(student_id)
        passed_grades = {
            course["course_id"]: course["grade"] for course in passed_courses
        }
        passed_ids = set(passed_grades)
        active_or_planned = self.enrollment_repository.get_active_or_planned_courses(
            student_id
        )
        statuses = {
            enrollment["course_id"]: enrollment.get("status")
            for enrollment in active_or_planned
        }

        eligibility_reasons: list[str] = []
        for course in courses:
            course_id = course["id"]
            if course_id in passed_ids:
                eligibility_reasons.append(f"{course['code']} has already been passed.")
            elif statuses.get(course_id) == "active":
                eligibility_reasons.append(f"{course['code']} is already active.")
            elif statuses.get(course_id) == "planned":
                eligibility_reasons.append(f"{course['code']} is already planned.")

            prerequisites = self.course_repository.get_prerequisites(course_id)
            missing = self._get_missing_prerequisites(prerequisites, passed_grades)
            if missing:
                codes = ", ".join(prerequisite["code"] for prerequisite in missing)
                eligibility_reasons.append(
                    f"{course['code']} is missing prerequisites: {codes}."
                )

        total_credits = sum(course["credits"] for course in courses)
        estimated_weekly_hours = sum(
            course["estimated_weekly_hours"] for course in courses
        )
        hard_courses_count = sum(
            1 for course in courses if course["difficulty_level"] == "hard"
        )

        risk_score = 0
        reasons: list[str] = list(eligibility_reasons)
        recommendations: list[str] = []
        current_gpa = self._to_float(student["current_gpa"])

        if current_gpa is None:
            reasons.append(
                "No GPA is available yet; GPA was not included in the risk score."
            )
        elif current_gpa < 60:
            risk_score += 2
            reasons.append("The student's GPA is below 60.")
            recommendations.append(
                "Consider reducing the course load and focusing on GPA recovery."
            )
        elif current_gpa < 70:
            risk_score += 1
            reasons.append("The student's GPA is below 70.")
            recommendations.append(
                "Consider selecting easier courses or reducing total credits."
            )

        if total_credits > student["max_weekly_credits"]:
            risk_score += 1
            reasons.append(
                "The selected courses exceed the student's maximum weekly credits."
            )
            recommendations.append(
                "Reduce the plan to fit within the student's credit limit."
            )

        if estimated_weekly_hours > 30:
            risk_score += 1
            reasons.append(
                "The selected courses require more than 30 estimated weekly hours."
            )
            recommendations.append(
                "Consider replacing a high-workload course with a lighter course."
            )

        if hard_courses_count >= 3:
            risk_score += 2
            reasons.append("The plan includes 3 or more hard courses.")
            recommendations.append(
                "Consider replacing at least one hard course with a medium difficulty course."
            )
        elif hard_courses_count >= 2:
            risk_score += 1
            reasons.append("The plan includes 2 hard courses.")
            recommendations.append(
                "Consider replacing one hard course with a medium difficulty course."
            )

        if eligibility_reasons:
            risk_level = "High"
            recommendations.append(
                "Remove academically ineligible courses before using this plan."
            )
        elif risk_score >= 3:
            risk_level = "High"
        elif risk_score >= 1:
            risk_level = "Medium"
        else:
            risk_level = "Low"
            reasons.append("The selected course load appears manageable.")
            recommendations.append("Maintain steady study habits and monitor workload.")

        return {
            "student_id": student_id,
            "risk_level": risk_level,
            "total_credits": total_credits,
            "estimated_weekly_hours": estimated_weekly_hours,
            "hard_courses_count": hard_courses_count,
            "reasons": reasons,
            "recommendations": recommendations,
        }, 200

    def _recommendation_score(
        self,
        course: dict[str, Any],
        current_gpa: float | None,
        preferred_difficulty: str | None,
    ) -> float:
        score = 0.0
        difficulty = course["difficulty_level"]

        if preferred_difficulty and difficulty == preferred_difficulty:
            score += 30

        if current_gpa is None:
            score += {"easy": 10, "medium": 10, "hard": 10}[difficulty]
        elif current_gpa < 70:
            score += {"easy": 25, "medium": 15, "hard": 0}[difficulty]
        elif current_gpa <= 85:
            score += {"easy": 10, "medium": 25, "hard": 15}[difficulty]
        else:
            score += {"easy": 10, "medium": 20, "hard": 25}[difficulty]

        score += max(0, 10 - course["credits"])
        return score

    def _get_missing_prerequisites(
        self,
        prerequisites: list[dict[str, Any]],
        completed_grades_by_course_id: dict[int, Any],
    ) -> list[dict[str, Any]]:
        return [
            prerequisite
            for prerequisite in prerequisites
            if completed_grades_by_course_id.get(
                prerequisite["prerequisite_course_id"]
            )
            is None
            or completed_grades_by_course_id[
                prerequisite["prerequisite_course_id"]
            ]
            < prerequisite["minimum_grade"]
        ]

    @staticmethod
    def _to_float(value: Any) -> float:
        if isinstance(value, Decimal):
            return float(value)
        return value
