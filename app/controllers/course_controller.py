from flask import Blueprint, jsonify, request

from app.auth.decorators import require_auth
from app.services.course_service import CourseService


class CourseController:
    def __init__(self, course_service: CourseService | None = None) -> None:
        self.course_service = course_service or CourseService()
        self.blueprint = Blueprint("courses", __name__)
        self.blueprint.add_url_rule(
            "/courses",
            view_func=self.get_courses,
            methods=["GET"],
        )
        self.blueprint.add_url_rule(
            "/courses/<int:course_id>/details",
            view_func=self.get_course_details,
            methods=["GET"],
        )

    @require_auth
    def get_courses(self):
        try:
            courses = self.course_service.get_courses(
                {
                    "department": request.args.get("department", ""),
                    "difficulty": request.args.get("difficulty", ""),
                    "credits": request.args.get("credits", ""),
                    "instructor": request.args.get("instructor", ""),
                }
            )
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

        return jsonify(courses), 200

    @require_auth
    def get_course_details(self, course_id: int):
        course = self.course_service.get_course_details(course_id)
        if course is None:
            return jsonify({"error": "Course not found"}), 404

        return jsonify(course), 200
