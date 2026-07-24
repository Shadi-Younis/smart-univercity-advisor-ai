from decimal import Decimal
from typing import Any

from app.repositories.course_repository import CourseRepository
from app.repositories.enrollment_repository import EnrollmentRepository
from app.repositories.student_repository import StudentRepository


class EnrollmentService:
    def __init__(
        self,
        student_repository: StudentRepository | None = None,
        course_repository: CourseRepository | None = None,
        enrollment_repository: EnrollmentRepository | None = None,
    ) -> None:
        self.student_repository = student_repository or StudentRepository()
        self.course_repository = course_repository or CourseRepository()
        self.enrollment_repository = enrollment_repository or EnrollmentRepository()

    def create_enrollment(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        student_id = data.get("student_id")
        course_id = data.get("course_id")
        semester = data.get("semester")

        if student_id is None or course_id is None or semester is None:
            return {"error": "student_id, course_id, and semester are required"}, 400
        if isinstance(student_id, bool) or not isinstance(student_id, int):
            return {"error": "student_id must be an integer"}, 400
        if isinstance(course_id, bool) or not isinstance(course_id, int):
            return {"error": "course_id must be an integer"}, 400
        if not isinstance(semester, str) or not semester.strip():
            return {"error": "semester must be a non-empty string"}, 400
        semester = semester.strip()
        if len(semester) > 30:
            return {"error": "semester must be at most 30 characters"}, 400

        student = self.student_repository.find_by_id(student_id)
        if not student:
            return {"error": "Student not found"}, 404

        course = self.course_repository.find_by_id(course_id)
        if not course:
            return {"error": "Course not found"}, 404

        if self.enrollment_repository.has_passed_course(student_id, course_id):
            return {"error": "Course already passed"}, 400

        if self.enrollment_repository.has_active_or_planned_course(student_id, course_id):
            return {"error": "Student already enrolled in this course"}, 400

        if self.enrollment_repository.has_enrollment_in_semester(
            student_id, course_id, semester
        ):
            return {"error": "Course already has an enrollment in this semester"}, 400

        missing_prerequisites = self._get_missing_prerequisites(student_id, course_id)
        if missing_prerequisites:
            return {
                "error": "Course prerequisites not satisfied",
                "missing_prerequisites": missing_prerequisites,
            }, 400

        current_semester_credits = (
            self.enrollment_repository.get_semester_active_planned_credits(
                student_id,
                semester,
            )
        )
        if current_semester_credits + course["credits"] > student[
            "max_weekly_credits"
        ]:
            return {
                "error": (
                    "Adding this course would exceed the student's configured "
                    "credit limit for this semester"
                ),
                "current_credits": current_semester_credits,
                "course_credits": course["credits"],
                "max_credits": student["max_weekly_credits"],
            }, 400

        enrollment = self.enrollment_repository.create_planned(
            student_id,
            course_id,
            semester,
        )
        return {
            "message": "Enrollment created successfully",
            "enrollment": enrollment,
        }, 201

    def get_planned_enrollments(
        self,
        student_id: int,
    ) -> tuple[dict[str, Any], int]:
        if not self.student_repository.find_by_id(student_id):
            return {"error": "Student not found"}, 404

        enrollments = self.enrollment_repository.get_planned_enrollments(student_id)
        return {
            "student_id": student_id,
            "enrollments": enrollments,
        }, 200

    def delete_planned_enrollment(
        self,
        student_id: int,
        enrollment_id: int,
    ) -> tuple[dict[str, Any], int]:
        enrollment = self.enrollment_repository.find_by_id(enrollment_id)
        if not enrollment:
            return {"error": "Planned enrollment not found"}, 404
        if (
            enrollment["student_id"] != student_id
            or enrollment["status"] != "planned"
        ):
            return {"error": "Planned enrollment not found"}, 404

        deleted = self.enrollment_repository.delete_planned_for_student(
            enrollment_id,
            student_id,
        )
        if not deleted:
            return {"error": "Planned enrollment not found"}, 404

        return {"message": "Planned enrollment removed successfully"}, 200

    def update_grade(
        self,
        enrollment_id: int,
        data: dict[str, Any],
    ) -> tuple[dict[str, Any], int]:
        if not self.enrollment_repository.find_by_id(enrollment_id):
            return {"error": "Enrollment not found"}, 404

        if "grade" not in data or data.get("grade") == "":
            return {"error": "grade is required"}, 400

        try:
            grade = Decimal(str(data["grade"]))
        except Exception:
            return {"error": "grade must be numeric"}, 400

        if not grade.is_finite() or grade < 0 or grade > 100:
            return {"error": "grade must be between 0 and 100"}, 400

        passed = grade >= 60
        updated_grade = self.enrollment_repository.upsert_grade_and_complete(
            enrollment_id,
            grade,
            passed,
        )

        return {
            "message": "Grade updated successfully",
            "grade": {
                "enrollment_id": updated_grade["enrollment_id"],
                "grade": self._to_number(updated_grade["grade"]),
                "passed": updated_grade["passed"],
            },
        }, 200

    def delete_enrollment(self, enrollment_id: int) -> tuple[dict[str, Any], int]:
        deleted = self.enrollment_repository.delete_by_id_and_recalculate_gpa(
            enrollment_id
        )
        if not deleted:
            return {"error": "Enrollment not found"}, 404

        return {"message": "Enrollment deleted successfully"}, 200

    def _get_missing_prerequisites(
        self,
        student_id: int,
        course_id: int,
    ) -> list[dict[str, Any]]:
        prerequisites = self.course_repository.find_prerequisites_by_course_id(course_id)
        completed_courses = self.enrollment_repository.get_completed_courses(student_id)
        completed_grades_by_course_id = {
            course["course_id"]: course["grade"] for course in completed_courses
        }

        missing_prerequisites = []
        for prerequisite in prerequisites:
            grade = completed_grades_by_course_id.get(
                prerequisite["prerequisite_course_id"]
            )
            if grade is None or grade < prerequisite["minimum_grade"]:
                missing_prerequisites.append(
                    {
                        "id": prerequisite["prerequisite_course_id"],
                        "code": prerequisite["code"],
                        "name": prerequisite["name"],
                        "minimum_grade": self._to_number(
                            prerequisite["minimum_grade"]
                        ),
                    }
                )

        return missing_prerequisites

    @staticmethod
    def _to_number(value: Any) -> Any:
        if isinstance(value, Decimal):
            as_float = float(value)
            if as_float.is_integer():
                return int(as_float)
            return as_float
        return value
