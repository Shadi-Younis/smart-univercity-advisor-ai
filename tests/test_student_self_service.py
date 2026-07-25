from __future__ import annotations

import os
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from app.auth.jwt_utils import encode_token
from app.controllers.student_controller import StudentController
from app.services.enrollment_service import EnrollmentService
from app.services.student_service import StudentService

TEST_SECRET = "student-self-service-test-secret-long-enough"
ROOT = Path(__file__).resolve().parents[1]


def token(role: str = "student", student_id: int | None = 7) -> str:
    return encode_token(
        {
            "user_id": 3,
            "email": "student@example.com",
            "role": role,
            "student_id": student_id,
        }
    )


class ControllerStudentService:
    def __init__(self) -> None:
        self.updated_with = None

    def update_student_profile(self, student_id, data):
        self.updated_with = (student_id, data)
        return {"profile": {"student_id": student_id, **data}}, 200


class ControllerEnrollmentService:
    def __init__(self) -> None:
        self.created_with = None
        self.listed_for = None
        self.deleted_with = None

    def create_enrollment(self, data):
        self.created_with = data
        return {"enrollment": {"student_id": data["student_id"]}}, 201

    def get_planned_enrollments(self, student_id):
        self.listed_for = student_id
        return {"student_id": student_id, "enrollments": []}, 200

    def delete_planned_enrollment(self, student_id, enrollment_id):
        self.deleted_with = (student_id, enrollment_id)
        return {"message": "removed"}, 200


class StudentSelfServiceControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env = patch.dict(os.environ, {"JWT_SECRET": TEST_SECRET}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.students = ControllerStudentService()
        self.enrollments = ControllerEnrollmentService()
        app = Flask(__name__)
        app.register_blueprint(
            StudentController(self.students, self.enrollments).blueprint
        )
        self.client = app.test_client()

    @staticmethod
    def headers(jwt: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {jwt}"}

    def test_profile_update_uses_only_jwt_student_id(self) -> None:
        response = self.client.patch(
            "/students/me/profile",
            headers=self.headers(token(student_id=7)),
            json={
                "student_id": 999,
                "department": "Computer Science",
                "year_level": 2,
                "max_weekly_credits": 18,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.students.updated_with[0], 7)

    def test_planned_create_overwrites_untrusted_body_student_id(self) -> None:
        response = self.client.post(
            "/students/me/planned-enrollments",
            headers=self.headers(token(student_id=7)),
            json={"student_id": 999, "course_id": 4, "semester": "2027A"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.enrollments.created_with["student_id"], 7)

    def test_list_and_delete_use_jwt_student_id(self) -> None:
        headers = self.headers(token(student_id=7))
        self.assertEqual(
            self.client.get(
                "/students/me/planned-enrollments", headers=headers
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.delete(
                "/students/me/planned-enrollments/44", headers=headers
            ).status_code,
            200,
        )
        self.assertEqual(self.enrollments.listed_for, 7)
        self.assertEqual(self.enrollments.deleted_with, (7, 44))

    def test_self_service_requires_student_jwt_with_profile(self) -> None:
        paths = (
            ("patch", "/students/me/profile"),
            ("get", "/students/me/planned-enrollments"),
            ("post", "/students/me/planned-enrollments"),
            ("delete", "/students/me/planned-enrollments/1"),
        )
        for method, path in paths:
            with self.subTest(method=method, path=path):
                response = getattr(self.client, method)(
                    path,
                    headers=self.headers(token("advisor", None)),
                    json={} if method in {"patch", "post"} else None,
                )
                self.assertEqual(response.status_code, 403)


class ProfileRepository:
    def __init__(self) -> None:
        self.student = {
            "id": 7,
            "user_id": 3,
            "student_number": "S0000003",
            "department": "Undeclared",
            "year_level": 1,
            "current_gpa": None,
            "max_weekly_credits": 20,
        }

    def find_by_id(self, student_id):
        return dict(self.student) if student_id == 7 else None

    def update_profile(self, student_id, department, year_level, max_credits):
        if student_id != 7:
            return None
        self.student.update(
            department=department,
            year_level=year_level,
            max_weekly_credits=max_credits,
        )
        return dict(self.student)


class UserRepository:
    def find_by_id(self, user_id):
        return {
            "id": user_id,
            "name": "Student",
            "email": "student@example.com",
        }


class EmptyEnrollmentRepository:
    def get_completed_courses(self, student_id):
        return []

    def get_active_or_planned_courses(self, student_id):
        return []


class CourseRepository:
    def get_all_courses(self):
        return [
            {
                "id": 1,
                "code": "CS101",
                "name": "Introduction",
                "credits": 4,
                "difficulty_level": "hard",
                "estimated_weekly_hours": 6,
            }
        ]

    def get_prerequisites(self, course_id):
        return []

    def find_by_id(self, course_id):
        return self.get_all_courses()[0] if course_id == 1 else None


class StudentProfileAndGpaServiceTests(unittest.TestCase):
    def make_service(self, gpa=None):
        students = ProfileRepository()
        students.student["current_gpa"] = gpa
        return StudentService(
            students,
            UserRepository(),
            EmptyEnrollmentRepository(),
            CourseRepository(),
        )

    def test_profile_update_validates_and_persists_allowed_fields(self) -> None:
        service = self.make_service()
        body, status = service.update_student_profile(
            7,
            {
                "department": " Computer Science ",
                "year_level": 2,
                "max_weekly_credits": 18,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["profile"]["department"], "Computer Science")
        self.assertEqual(body["profile"]["year_level"], 2)
        self.assertEqual(body["profile"]["max_weekly_credits"], 18)
        for invalid in (True, 0, 7):
            self.assertEqual(
                service.update_student_profile(
                    7,
                    {
                        "department": "CS",
                        "year_level": invalid,
                        "max_weekly_credits": 18,
                    },
                )[1],
                400,
            )

    def test_no_gpa_is_not_ranked_or_reported_as_failing(self) -> None:
        service = self.make_service(None)
        recommendations, status = service.get_course_recommendations(7, {})
        self.assertEqual(status, 200)
        self.assertIn(
            "GPA is not available",
            recommendations["recommendations"][0]["reason"],
        )
        risk, status = service.analyze_risk(7, {"course_ids": [1]})
        self.assertEqual(status, 200)
        self.assertEqual(risk["risk_level"], "Low")
        self.assertTrue(any("No GPA is available" in reason for reason in risk["reasons"]))
        self.assertFalse(any("below 60" in reason for reason in risk["reasons"]))

    def test_actual_zero_gpa_is_still_reported_as_failing(self) -> None:
        risk, status = self.make_service(Decimal("0")).analyze_risk(
            7, {"course_ids": [1]}
        )
        self.assertEqual(status, 200)
        self.assertEqual(risk["risk_level"], "Medium")
        self.assertTrue(any("below 60" in reason for reason in risk["reasons"]))


class PlannedRepository:
    def __init__(self, enrollment):
        self.enrollment = enrollment
        self.deleted = None

    def get_planned_enrollments(self, student_id):
        return [self.enrollment] if self.enrollment["student_id"] == student_id else []

    def find_by_id(self, enrollment_id):
        return self.enrollment if self.enrollment["id"] == enrollment_id else None

    def delete_planned_for_student(self, enrollment_id, student_id):
        self.deleted = (enrollment_id, student_id)
        return True


class PlannedEnrollmentServiceTests(unittest.TestCase):
    def test_lists_planned_enrollments(self) -> None:
        repository = PlannedRepository(
            {"id": 8, "student_id": 7, "status": "planned"}
        )
        body, status = EnrollmentService(
            ProfileRepository(), CourseRepository(), repository
        ).get_planned_enrollments(7)
        self.assertEqual(status, 200)
        self.assertEqual(body["enrollments"][0]["id"], 8)

    def test_student_can_only_remove_own_planned_enrollment(self) -> None:
        for enrollment in (
            {"id": 8, "student_id": 9, "status": "planned"},
            {"id": 8, "student_id": 7, "status": "active"},
            {"id": 8, "student_id": 7, "status": "completed"},
        ):
            repository = PlannedRepository(enrollment)
            body, status = EnrollmentService(
                ProfileRepository(), CourseRepository(), repository
            ).delete_planned_enrollment(7, 8)
            self.assertEqual(status, 404)
            self.assertIn("not found", body["error"].lower())
            self.assertIsNone(repository.deleted)

        repository = PlannedRepository(
            {"id": 8, "student_id": 7, "status": "planned"}
        )
        _, status = EnrollmentService(
            ProfileRepository(), CourseRepository(), repository
        ).delete_planned_enrollment(7, 8)
        self.assertEqual(status, 200)
        self.assertEqual(repository.deleted, (8, 7))


class DatabaseAndFrontendContractTests(unittest.TestCase):
    def test_schema_allows_unavailable_gpa(self) -> None:
        schema = (ROOT / "app/database/schema.sql").read_text(encoding="utf-8")
        self.assertIn("current_gpa NUMERIC(5,2) DEFAULT NULL", schema)

    def test_frontend_exposes_profile_and_plan_workflows(self) -> None:
        app = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")
        api = (ROOT / "frontend/src/services/studentApi.ts").read_text(
            encoding="utf-8"
        )
        profile = (ROOT / "frontend/src/pages/ProfilePage.tsx").read_text(
            encoding="utf-8"
        )
        plan = (
            ROOT / "frontend/src/pages/PlannedEnrollmentsPage.tsx"
        ).read_text(encoding="utf-8")
        self.assertIn('path="/plan"', app)
        self.assertIn("/students/me/profile", api)
        self.assertIn("/students/me/planned-enrollments", api)
        self.assertIn("Save profile", profile)
        self.assertIn("Add to plan", plan)
        self.assertIn("Remove", plan)

    def test_profile_retry_triggers_a_new_load_effect(self) -> None:
        profile = (ROOT / "frontend/src/pages/ProfilePage.tsx").read_text(
            encoding="utf-8"
        )
        self.assertIn("setProfileReload((value) => value + 1)", profile)
        self.assertIn(
            "[studentId, token, logout, navigate, profileReload]",
            profile,
        )

    def test_dashboard_is_removed_and_auth_flows_open_profile(self) -> None:
        app = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")
        navbar = (
            ROOT / "frontend/src/components/Navbar.tsx"
        ).read_text(encoding="utf-8")
        login = (ROOT / "frontend/src/pages/LoginPage.tsx").read_text(
            encoding="utf-8"
        )
        register = (ROOT / "frontend/src/pages/RegisterPage.tsx").read_text(
            encoding="utf-8"
        )
        guest_route = (
            ROOT / "frontend/src/auth/GuestRoute.tsx"
        ).read_text(encoding="utf-8")

        self.assertFalse(
            (ROOT / "frontend/src/pages/DashboardPage.tsx").exists()
        )
        self.assertIn(
            'path="/dashboard" element={<Navigate to="/profile" replace />}',
            app,
        )
        self.assertNotIn("DashboardPage", app)
        self.assertNotIn("Dashboard", navbar)
        self.assertIn("navigate('/profile', { replace: true })", login)
        self.assertIn("loginRequest(email.trim(), password)", register)
        self.assertIn("navigate('/profile', { replace: true })", register)
        self.assertIn('<Navigate to="/profile" replace />', guest_route)

    def test_chat_state_is_in_memory_above_routes_and_latest_request_only(self) -> None:
        main = (ROOT / "frontend/src/main.tsx").read_text(encoding="utf-8")
        context = (
            ROOT / "frontend/src/chat/ChatContext.tsx"
        ).read_text(encoding="utf-8")
        chat = (ROOT / "frontend/src/pages/ChatPage.tsx").read_text(
            encoding="utf-8"
        )
        agent_api = (
            ROOT / "frontend/src/services/agentApi.ts"
        ).read_text(encoding="utf-8")

        self.assertIn("<ChatProvider>", main)
        self.assertIn("<App />", main)
        self.assertIn("if (!isAuthenticated)", context)
        self.assertIn("setMessages(initialMessages)", context)
        self.assertNotIn("localStorage", context)
        self.assertIn("const { messages, appendExchange } = useChat()", chat)
        self.assertIn("conversation.scrollTo", chat)
        self.assertIn(
            "body: { student_id: studentId, message }",
            agent_api,
        )
        self.assertNotIn("messages", agent_api)

    def test_frontend_validates_session_storage_before_rendering_routes(self) -> None:
        auth = (ROOT / "frontend/src/auth/AuthContext.tsx").read_text(
            encoding="utf-8"
        )
        protected = (
            ROOT / "frontend/src/auth/ProtectedRoute.tsx"
        ).read_text(encoding="utf-8")
        guest = (ROOT / "frontend/src/auth/GuestRoute.tsx").read_text(
            encoding="utf-8"
        )
        validation = (
            ROOT / "frontend/src/auth/AuthValidationState.tsx"
        ).read_text(encoding="utf-8")
        chat = (
            ROOT / "frontend/src/chat/ChatContext.tsx"
        ).read_text(encoding="utf-8")

        self.assertIn("sessionStorage.getItem(STORAGE_KEY)", auth)
        self.assertIn("sessionStorage.setItem(STORAGE_KEY", auth)
        self.assertIn("sessionStorage.removeItem(STORAGE_KEY)", auth)
        self.assertIn("localStorage.removeItem(STORAGE_KEY)", auth)
        self.assertNotIn("localStorage.setItem", auth)
        self.assertIn("getProfile(studentId, candidate.token)", auth)
        self.assertIn("error.status === 401 || error.status === 403", auth)
        self.assertIn("setStatus('unavailable')", auth)
        self.assertIn("status === 'authenticated'", auth)
        self.assertIn("status === 'loading' || status === 'unavailable'", protected)
        self.assertIn("status === 'loading' || status === 'unavailable'", guest)
        self.assertIn("Validating your session", validation)
        self.assertIn("onRetry={retryValidation}", validation)
        self.assertIn("if (!isAuthenticated)", chat)
        self.assertIn("setMessages(initialMessages)", chat)

    def test_my_plan_handles_refresh_errors_and_displays_semester_totals(self) -> None:
        plan = (
            ROOT / "frontend/src/pages/PlannedEnrollmentsPage.tsx"
        ).read_text(encoding="utf-8")

        self.assertGreaterEqual(plan.count("if (isAuthError("), 3)
        self.assertIn("Promise.all([", plan)
        self.assertIn("await load()", plan)
        self.assertIn("onRetry={() => void load()}", plan)
        self.assertIn("No eligible courses are currently available", plan)
        self.assertIn("semesterTotals", plan)
        self.assertIn("estimated_weekly_hours", plan)
        self.assertIn("setCourseId('')", plan)
        self.assertGreaterEqual(plan.count("setActionError('')"), 4)
        self.assertNotIn("â", plan)
        self.assertNotIn("Â", plan)


if __name__ == "__main__":
    unittest.main()
