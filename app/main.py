"""Application factory and external-boundary wiring.

This module owns the three things that live at the edge of the application:
blueprint registration, JSON error handling, and the database connection
pool lifecycle. Business rules stay in the service layer.
"""

from __future__ import annotations

import atexit
import os

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from app.controllers.agent_controller import AgentController
from app.controllers.auth_controller import AuthController
from app.controllers.course_controller import CourseController
from app.controllers.enrollment_controller import EnrollmentController
from app.controllers.student_controller import StudentController
from app.database.connection import close_connection_pool, init_connection_pool

# gunicorn.conf.py sets this flag before gunicorn imports the application.
# With preload_app enabled the app is imported once in the *master* process,
# and a pool opened there would have its sockets inherited by every forked
# worker. The flag keeps the master connection-free; each worker opens its
# own pool in the post_fork hook instead. See gunicorn.conf.py.
DEFER_POOL_INIT_ENV = "ADVISOR_DEFER_POOL_INIT"

GENERIC_INTERNAL_ERROR = "Internal server error"


def pool_init_is_deferred() -> bool:
    """Return True when pool startup is delegated to a gunicorn worker."""
    return os.getenv(DEFER_POOL_INIT_ENV, "").strip() == "1"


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


def create_app(initialize_pool: bool | None = None) -> Flask:
    """Build the Flask application.

    initialize_pool controls the database pool at startup:
      * None (default) -- decide from DEFER_POOL_INIT_ENV, so a normal run
        opens the pool eagerly and a gunicorn master does not.
      * True  -- always open the pool now (fail fast on bad configuration).
      * False -- never touch the database; used by tests that only need routes.
    """
    app = Flask(__name__)
    app.register_blueprint(AgentController().blueprint)
    app.register_blueprint(AuthController().blueprint)
    app.register_blueprint(CourseController().blueprint)
    app.register_blueprint(EnrollmentController().blueprint)
    app.register_blueprint(StudentController().blueprint)

    register_error_handlers(app)

    if initialize_pool is None:
        initialize_pool = not pool_init_is_deferred()

    if initialize_pool:
        # Opening the pool during startup turns a bad DATABASE_URL into an
        # immediate, obvious boot failure instead of a 500 for whoever happens
        # to send the first request.
        init_connection_pool()
        atexit.register(close_connection_pool)

    return app


app = create_app()


if __name__ == "__main__":
    app.run()
