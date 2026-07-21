from flask import Blueprint, g, jsonify, request

from app.auth.authorization import authorize_student_access
from app.auth.decorators import require_auth
from app.services.agent_service import AgentService


class AgentController:
    def __init__(self, agent_service: AgentService | None = None) -> None:
        self.agent_service = agent_service or AgentService()
        self.blueprint = Blueprint("agent", __name__)
        self.blueprint.add_url_rule(
            "/agent/query",
            view_func=self.query,
            methods=["POST"],
        )

    @require_auth
    def query(self):
        data = request.get_json() or {}
        requested_student_id = data.get("student_id")

        if requested_student_id is not None and not authorize_student_access(
            g.current_user, requested_student_id
        ):
            return jsonify({"error": "Forbidden"}), 403

        response_body, status_code = self.agent_service.handle_query(data)
        return jsonify(response_body), status_code
