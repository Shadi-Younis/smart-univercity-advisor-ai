from flask import Blueprint, g, jsonify, request

from app.auth.authorization import authorize_student_access
from app.auth.decorators import require_auth
from app.services.student_service import StudentService


class StudentController:
    def __init__(self, student_service: StudentService | None = None) -> None:
        self.student_service = student_service or StudentService()
        self.blueprint = Blueprint("students", __name__)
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
