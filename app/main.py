from flask import Flask

from app.controllers.agent_controller import AgentController
from app.controllers.auth_controller import AuthController
from app.controllers.course_controller import CourseController
from app.controllers.enrollment_controller import EnrollmentController
from app.controllers.student_controller import StudentController


def create_app() -> Flask:
    app = Flask(__name__)
    app.register_blueprint(AgentController().blueprint)
    app.register_blueprint(AuthController().blueprint)
    app.register_blueprint(CourseController().blueprint)
    app.register_blueprint(EnrollmentController().blueprint)
    app.register_blueprint(StudentController().blueprint)
    return app


app = create_app()


if __name__ == "__main__":
    app.run()
