from flask import Blueprint, g, jsonify, request

from app.auth.authorization import authorize_student_access
from app.auth.decorators import require_auth
from app.services.enrollment_service import EnrollmentService
from app.services.student_service import StudentService


class StudentController:
    def __init__(
        self,
        student_service: StudentService | None = None,
        enrollment_service: EnrollmentService | None = None,
    ) -> None:
        self.student_service = student_service or StudentService()
        self.enrollment_service = enrollment_service or EnrollmentService()
        self.blueprint = Blueprint("students", __name__)
        self.blueprint.add_url_rule(
            "/students/me/profile",
            view_func=self.update_own_profile,
            methods=["PATCH"],
        )
        self.blueprint.add_url_rule(
            "/students/me/planned-enrollments",
            view_func=self.get_own_planned_enrollments,
            methods=["GET"],
        )
        self.blueprint.add_url_rule(
            "/students/me/planned-enrollments",
            view_func=self.create_own_planned_enrollment,
            methods=["POST"],
        )
        self.blueprint.add_url_rule(
            "/students/me/planned-enrollments/<int:enrollment_id>",
            view_func=self.delete_own_planned_enrollment,
            methods=["DELETE"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/profile",
            view_func=self.get_profile,
            methods=["GET"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/academic-summary",
            view_func=self.get_academic_summary,
            methods=["GET"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/available-courses",
            view_func=self.get_available_courses,
            methods=["GET"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/course-recommendations",
            view_func=self.get_course_recommendations,
            methods=["POST"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/semester-plan",
            view_func=self.build_semester_plan,
            methods=["POST"],
        )
        self.blueprint.add_url_rule(
            "/students/<int:student_id>/risk-analysis",
            view_func=self.analyze_risk,
            methods=["POST"],
        )

    @staticmethod
    def _current_student_id() -> int | None:
        if g.current_user.get("role") != "student":
            return None
        student_id = g.current_user.get("student_id")
        if isinstance(student_id, bool) or not isinstance(student_id, int):
            return None
        return student_id

    @require_auth
    def update_own_profile(self):
        student_id = self._current_student_id()
        if student_id is None:
            return jsonify({"error": "Student profile required"}), 403

        response_body, status_code = self.student_service.update_student_profile(
            student_id,
            request.get_json() or {},
        )
        return jsonify(response_body), status_code

    @require_auth
    def get_own_planned_enrollments(self):
        student_id = self._current_student_id()
        if student_id is None:
            return jsonify({"error": "Student profile required"}), 403

        response_body, status_code = (
            self.enrollment_service.get_planned_enrollments(student_id)
        )
        return jsonify(response_body), status_code

    @require_auth
    def create_own_planned_enrollment(self):
        student_id = self._current_student_id()
        if student_id is None:
            return jsonify({"error": "Student profile required"}), 403

        data = dict(request.get_json() or {})
        data["student_id"] = student_id
        response_body, status_code = self.enrollment_service.create_enrollment(data)
        return jsonify(response_body), status_code

    @require_auth
    def delete_own_planned_enrollment(self, enrollment_id: int):
        student_id = self._current_student_id()
        if student_id is None:
            return jsonify({"error": "Student profile required"}), 403

        response_body, status_code = (
            self.enrollment_service.delete_planned_enrollment(
                student_id,
                enrollment_id,
            )
        )
        return jsonify(response_body), status_code

    @require_auth
    def get_profile(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        profile = self.student_service.get_student_profile(student_id)
        if profile is None:
            return jsonify({"error": "Student not found"}), 404

        return jsonify(profile), 200

    @require_auth
    def get_academic_summary(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        summary = self.student_service.get_academic_summary(student_id)
        if summary is None:
            return jsonify({"error": "Student not found"}), 404

        return jsonify(summary), 200

    @require_auth
    def get_available_courses(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        courses = self.student_service.get_available_courses(student_id)
        if courses is None:
            return jsonify({"error": "Student not found"}), 404

        return jsonify(courses), 200

    @require_auth
    def get_course_recommendations(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.student_service.get_course_recommendations(
            student_id,
            request.get_json() or {},
        )
        return jsonify(response_body), status_code

    @require_auth
    def build_semester_plan(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.student_service.build_semester_plan(
            student_id,
            request.get_json() or {},
        )
        return jsonify(response_body), status_code

    @require_auth
    def analyze_risk(self, student_id: int):
        if not authorize_student_access(g.current_user, student_id):
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.student_service.analyze_risk(
            student_id,
            request.get_json() or {},
        )
        return jsonify(response_body), status_code
