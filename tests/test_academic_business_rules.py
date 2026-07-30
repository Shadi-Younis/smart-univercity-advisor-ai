from __future__ import annotations

import math
import unittest
from decimal import Decimal

from app.services.enrollment_service import EnrollmentService
from app.services.student_service import StudentService


class FakeStudentRepository:
    student = {
        "id": 1,
        "user_id": 1,
        "current_gpa": Decimal("75"),
        "max_weekly_credits": 20,
    }

    def find_by_id(self, student_id):
        return dict(self.student) if student_id == 1 else None


class FakeCourseRepository:
    courses = [
        {"id": 1, "code": "CS101", "name": "Intro", "credits": 3,
         "difficulty_level": "easy", "estimated_weekly_hours": 5},
        {"id": 2, "code": "CS102", "name": "Next", "credits": 4,
         "difficulty_level": "hard", "estimated_weekly_hours": 9},
        {"id": 3, "code": "CS103", "name": "Planned", "credits": 3,
         "difficulty_level": "medium", "estimated_weekly_hours": 6},
    ]

    def find_by_id(self, course_id):
        return next((dict(c) for c in self.courses if c["id"] == course_id), None)

    def get_all_courses(self):
        return [dict(c) for c in self.courses]

    def find_prerequisites_by_course_id(self, course_id):
        # Mirrors the real query's columns exactly. An earlier version of this
        # fake omitted "name" and invented a "code" the other prerequisite
        # query never selected, which hid a KeyError in analyze_risk.
        if course_id == 2:
            return [
                {
                    "prerequisite_course_id": 1,
                    "code": "CS101",
                    "name": "Intro",
                    "minimum_grade": Decimal("60"),
                }
            ]
        return []


class FakeEnrollmentRepository:
    def __init__(
        self,
        passed=None,
        occupied=None,
        failed_attempts=None,
        semester_credits=0,
    ):
        self.passed = passed or []
        self.occupied = occupied or []
        self.failed_attempts = failed_attempts or []
        self.semester_credits = semester_credits
        self.grade_calls = []
        self.deleted_enrollment_ids = []

    def get_completed_courses(self, student_id):
        return list(self.passed)

    def get_active_or_planned_courses(self, student_id):
        return list(self.occupied)

    def has_passed_course(self, student_id, course_id):
        return any(row["course_id"] == course_id for row in self.passed)

    def has_active_or_planned_course(self, student_id, course_id):
        return any(row["course_id"] == course_id for row in self.occupied)

    def has_enrollment_in_semester(self, student_id, course_id, semester):
        return any(
            row["course_id"] == course_id and row["semester"] == semester
            for row in self.failed_attempts
        )

    def get_semester_active_planned_credits(self, student_id, semester):
        return self.semester_credits

    def find_by_id(self, enrollment_id):
        return {"id": enrollment_id, "student_id": 1}

    def create_planned(self, student_id, course_id, semester):
        return {"id": 8, "student_id": student_id, "course_id": course_id,
                "semester": semester, "status": "planned"}

    def upsert_grade_and_complete(self, enrollment_id, grade, passed):
        self.grade_calls.append((enrollment_id, grade, passed))
        return {"enrollment_id": enrollment_id, "grade": grade, "passed": passed}

    def delete_by_id_and_recalculate_gpa(self, enrollment_id):
        self.deleted_enrollment_ids.append(enrollment_id)
        return enrollment_id == 7


class AvailabilityAndRetakeTests(unittest.TestCase):
    def service(self, enrollment):
        return StudentService(FakeStudentRepository(), object(), enrollment,
                              FakeCourseRepository())

    def test_failed_course_is_available_but_passed_and_planned_are_not(self):
        enrollment = FakeEnrollmentRepository(
            passed=[{"course_id": 1, "grade": Decimal("80")}],
            occupied=[{"course_id": 3, "status": "planned"}],
        )
        ids = [c["id"] for c in self.service(enrollment).get_available_courses(1)]
        self.assertNotIn(1, ids)
        self.assertNotIn(3, ids)
        self.assertIn(2, ids)

    def test_completed_failed_course_is_available_for_later_semester_retake(self):
        enrollment = FakeEnrollmentRepository(
            failed_attempts=[
                {"course_id": 1, "semester": "2027A", "status": "completed",
                 "grade": Decimal("55"), "passed": False}
            ]
        )
        available = self.service(enrollment).get_available_courses(1)
        self.assertIn(1, [course["id"] for course in available])

        enrollment_service = EnrollmentService(
            FakeStudentRepository(), FakeCourseRepository(), enrollment
        )
        body, status = enrollment_service.create_enrollment(
            {"student_id": 1, "course_id": 1, "semester": "2027B"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["enrollment"]["semester"], "2027B")
        self.assertEqual(body["enrollment"]["status"], "planned")

    def test_completed_failed_course_does_not_satisfy_prerequisite(self):
        enrollment = FakeEnrollmentRepository(
            failed_attempts=[
                {"course_id": 1, "semester": "2027A", "status": "completed",
                 "grade": Decimal("55"), "passed": False}
            ]
        )
        available = self.service(enrollment).get_available_courses(1)
        self.assertNotIn(2, [course["id"] for course in available])

    def test_completed_failed_course_same_semester_retake_is_rejected(self):
        enrollment = FakeEnrollmentRepository(
            failed_attempts=[
                {"course_id": 1, "semester": "2027A", "status": "completed",
                 "grade": Decimal("55"), "passed": False}
            ]
        )
        body, status = EnrollmentService(
            FakeStudentRepository(), FakeCourseRepository(), enrollment
        ).create_enrollment(
            {"student_id": 1, "course_id": 1, "semester": "2027A"}
        )
        self.assertEqual(status, 400)
        self.assertIn("this semester", body["error"])

    def test_passed_active_and_planned_courses_cannot_be_enrolled(self):
        for enrollment, expected in (
            (FakeEnrollmentRepository(passed=[{"course_id": 1, "grade": 90}]),
             "passed"),
            (FakeEnrollmentRepository(occupied=[{"course_id": 1, "status": "active"}]),
             "enrolled"),
            (FakeEnrollmentRepository(occupied=[{"course_id": 1, "status": "planned"}]),
             "enrolled"),
        ):
            body, status = EnrollmentService(
                FakeStudentRepository(), FakeCourseRepository(), enrollment
            ).create_enrollment({"student_id": 1, "course_id": 1,
                                 "semester": "2027A"})
            self.assertEqual(status, 400)
            self.assertIn(expected, body["error"].lower())

    def test_semester_credit_limit_rejects_course_that_would_exceed_limit(self):
        enrollment = FakeEnrollmentRepository(semester_credits=18)
        body, status = EnrollmentService(
            FakeStudentRepository(), FakeCourseRepository(), enrollment
        ).create_enrollment(
            {"student_id": 1, "course_id": 1, "semester": "2027A"}
        )
        self.assertEqual(status, 400)
        self.assertIn("credit limit", body["error"])
        self.assertEqual(body["current_credits"], 18)
        self.assertEqual(body["course_credits"], 3)
        self.assertEqual(body["max_credits"], 20)


class ValidationAndRiskTests(unittest.TestCase):
    def service(self, enrollment=None):
        return StudentService(FakeStudentRepository(), object(),
                              enrollment or FakeEnrollmentRepository(),
                              FakeCourseRepository())

    def test_limits_reject_zero_negative_boolean_string_nan_and_infinity(self):
        service = self.service()
        for value in (0, -1, True, "2"):
            self.assertEqual(service.get_course_recommendations(
                1, {"max_recommendations": value})[1], 400)
        for value in (0, -1, True, "2", math.nan, math.inf, -math.inf):
            self.assertEqual(service.build_semester_plan(
                1, {"max_credits": value})[1], 400)
        self.assertEqual(service.get_course_recommendations(
            1, {"max_recommendations": 1})[1], 200)
        self.assertEqual(service.build_semester_plan(
            1, {"max_credits": 3.5})[1], 200)
        body, status = service.build_semester_plan(1, {"max_credits": 21})
        self.assertEqual(status, 400)
        self.assertIn("configured credit limit", body["error"])

    def test_risk_deduplicates_and_reports_ineligible_courses(self):
        enrollment = FakeEnrollmentRepository(
            occupied=[{"course_id": 3, "status": "planned"}]
        )
        body, status = self.service(enrollment).analyze_risk(
            1, {"course_ids": [2, 2, 3]}
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["total_credits"], 7)
        self.assertEqual(body["risk_level"], "High")
        self.assertTrue(any("missing prerequisites" in reason for reason in body["reasons"]))
        self.assertTrue(any("already planned" in reason for reason in body["reasons"]))

    def test_unknown_course_is_validation_error(self):
        self.assertEqual(self.service().analyze_risk(
            1, {"course_ids": [999]})[1], 400)


class GradeServiceTests(unittest.TestCase):
    def test_non_finite_grades_are_validation_errors(self):
        repository = FakeEnrollmentRepository()
        service = EnrollmentService(
            FakeStudentRepository(), FakeCourseRepository(), repository
        )

        for grade in ("NaN", "Infinity", "-Infinity"):
            body, status = service.update_grade(7, {"grade": grade})
            self.assertEqual(status, 400)
            self.assertIn("between 0 and 100", body["error"])
        self.assertEqual(repository.grade_calls, [])

    def test_grade_threshold_and_repository_transaction_entrypoint(self):
        repository = FakeEnrollmentRepository()
        service = EnrollmentService(FakeStudentRepository(), FakeCourseRepository(),
                                    repository)
        for grade, passed in ((Decimal("59.99"), False), (Decimal("60"), True)):
            body, status = service.update_grade(7, {"grade": grade})
            self.assertEqual(status, 200)
            self.assertEqual(body["grade"]["passed"], passed)
        self.assertEqual(repository.grade_calls,
                         [(7, Decimal("59.99"), False), (7, Decimal("60"), True)])

    def test_delete_uses_transactional_gpa_recalculation_entrypoint(self):
        repository = FakeEnrollmentRepository()
        service = EnrollmentService(
            FakeStudentRepository(), FakeCourseRepository(), repository
        )
        self.assertEqual(service.delete_enrollment(7)[1], 200)
        self.assertEqual(repository.deleted_enrollment_ids, [7])
        self.assertEqual(service.delete_enrollment(999)[1], 404)


class GpaStudentRepository(FakeStudentRepository):
    def __init__(self):
        self.student = dict(FakeStudentRepository.student)
        self.student["current_gpa"] = Decimal("0")

    def get_academic_summary_data(self, student_id):
        return {
            "student_id": student_id,
            "completed_courses_count": 1,
            "active_courses_count": 0,
            "failed_courses_count": 0,
            "completed_credits": 3,
            "current_gpa": self.student["current_gpa"],
        }


class TransactionalGradeRepository(FakeEnrollmentRepository):
    def __init__(self, student_repository, fail_gpa_update=False):
        super().__init__()
        self.student_repository = student_repository
        self.enrollments = {7: {"id": 7, "student_id": 1, "status": "active"}}
        self.grades = {}
        self.fail_gpa_update = fail_gpa_update

    def find_by_id(self, enrollment_id):
        row = self.enrollments.get(enrollment_id)
        return dict(row) if row else None

    def upsert_grade_and_complete(self, enrollment_id, grade, passed):
        old_enrollment = dict(self.enrollments[enrollment_id])
        old_grades = dict(self.grades)
        old_gpa = self.student_repository.student["current_gpa"]
        try:
            self.grades[enrollment_id] = grade
            self.enrollments[enrollment_id]["status"] = "completed"
            if self.fail_gpa_update:
                raise RuntimeError("simulated GPA update failure")
            completed_grades = [
                value for key, value in self.grades.items()
                if self.enrollments[key]["status"] == "completed"
            ]
            self.student_repository.student["current_gpa"] = (
                sum(completed_grades, Decimal("0")) / len(completed_grades)
                if completed_grades else Decimal("0")
            )
        except Exception:
            self.enrollments[enrollment_id] = old_enrollment
            self.grades = old_grades
            self.student_repository.student["current_gpa"] = old_gpa
            raise
        return {"enrollment_id": enrollment_id, "grade": grade, "passed": passed}


class GpaBehaviorFallbackTests(unittest.TestCase):
    def setUp(self):
        self.students = GpaStudentRepository()
        self.enrollments = TransactionalGradeRepository(self.students)
        self.enrollment_service = EnrollmentService(
            self.students, FakeCourseRepository(), self.enrollments
        )

    def test_initial_and_updated_grade_recalculate_gpa_and_summary(self):
        self.assertEqual(self.students.student["current_gpa"], Decimal("0"))
        self.enrollment_service.update_grade(7, {"grade": 72})
        self.assertEqual(self.students.student["current_gpa"], Decimal("72"))
        summary = StudentService(
            self.students, object(), self.enrollments, FakeCourseRepository()
        ).get_academic_summary(1)
        self.assertEqual(summary["current_gpa"], 72.0)

        self.enrollment_service.update_grade(7, {"grade": 88})
        self.assertEqual(self.students.student["current_gpa"], Decimal("88"))
        self.assertEqual(StudentService(
            self.students, object(), self.enrollments, FakeCourseRepository()
        ).get_academic_summary(1)["current_gpa"], 88.0)

    def test_gpa_failure_rolls_back_grade_enrollment_and_gpa(self):
        failing = TransactionalGradeRepository(self.students, fail_gpa_update=True)
        with self.assertRaisesRegex(RuntimeError, "GPA update failure"):
            EnrollmentService(
                self.students, FakeCourseRepository(), failing
            ).update_grade(7, {"grade": 80})
        self.assertEqual(failing.grades, {})
        self.assertEqual(failing.enrollments[7]["status"], "active")
        self.assertEqual(self.students.student["current_gpa"], Decimal("0"))


if __name__ == "__main__":
    unittest.main()
