"""Application factory and external-boundary wiring.

This module owns what lives at the edge of the application: blueprint
registration and JSON error handling. Business rules stay in the service layer.
"""

from __future__ import annotations

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from app.controllers.agent_controller import AgentController
from app.controllers.auth_controller import AuthController
from app.controllers.course_controller import CourseController
from app.controllers.enrollment_controller import EnrollmentController
from app.controllers.student_controller import StudentController

GENERIC_INTERNAL_ERROR = "Internal server error"


def register_error_handlers(app: Flask) -> None:
    """Make every error the app can produce come back as JSON.

    Flask's defaults render HTML, which the frontend cannot parse: it falls
    back to a generic "Something went wrong" message instead of the real
    reason. The error object shape matches what the services already return
    everywhere else: {"error": "..."}.
    """

    @app.errorhandler(404)
    def handle_not_found(_error):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        # errorhandler(Exception) is also consulted for HTTPException
        # subclasses, because Exception is in their MRO. Collapsing those into
        # a 500 would rewrite every 400/401/403/409 raised by abort() or by
        # routing into a server error and silently break correct behaviour.
        # HTTPExceptions therefore keep their own status code and description,
        # and only a genuine unhandled crash becomes a 500.
        if isinstance(error, HTTPException):
            return jsonify({"error": error.description}), error.code or 500

        # Log the real exception server-side; return nothing internal to the
        # client -- no stack trace, no SQL, no table names.
        app.logger.exception("Unhandled application error")
        return jsonify({"error": GENERIC_INTERNAL_ERROR}), 500


def create_app() -> Flask:
    app = Flask(__name__)
    app.register_blueprint(AgentController().blueprint)
    app.register_blueprint(AuthController().blueprint)
    app.register_blueprint(CourseController().blueprint)
    app.register_blueprint(EnrollmentController().blueprint)
    app.register_blueprint(StudentController().blueprint)

    register_error_handlers(app)

    return app


app = create_app()


if __name__ == "__main__":
    app.run()
