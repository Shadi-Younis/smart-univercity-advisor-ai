from flask import Blueprint, g, jsonify, request

from app.auth.authorization import STAFF_ROLES
from app.auth.decorators import require_auth
from app.services.enrollment_service import EnrollmentService


class EnrollmentController:
    def __init__(self, enrollment_service: EnrollmentService | None = None) -> None:
        self.enrollment_service = enrollment_service or EnrollmentService()
        self.blueprint = Blueprint("enrollments", __name__)
        self.blueprint.add_url_rule(
            "/enrollments",
            view_func=self.create_enrollment,
            methods=["POST"],
        )
        self.blueprint.add_url_rule(
            "/enrollments/<int:enrollment_id>/grade",
            view_func=self.update_grade,
            methods=["PATCH"],
        )
        self.blueprint.add_url_rule(
            "/enrollments/<int:enrollment_id>",
            view_func=self.delete_enrollment,
            methods=["DELETE"],
        )

    @require_auth
    def create_enrollment(self):
        if g.current_user["role"] not in STAFF_ROLES:
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.enrollment_service.create_enrollment(
            request.get_json() or {}
        )
        return jsonify(response_body), status_code

    @require_auth
    def update_grade(self, enrollment_id: int):
        if g.current_user["role"] not in STAFF_ROLES:
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.enrollment_service.update_grade(
            enrollment_id,
            request.get_json() or {},
        )
        return jsonify(response_body), status_code

    @require_auth
    def delete_enrollment(self, enrollment_id: int):
        if g.current_user["role"] not in STAFF_ROLES:
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.enrollment_service.delete_enrollment(
            enrollment_id
        )
        return jsonify(response_body), status_code
