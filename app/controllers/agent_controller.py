from flask import Blueprint, jsonify, request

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

    def query(self):
        response_body, status_code = self.agent_service.handle_query(
            request.get_json() or {}
        )
        return jsonify(response_body), status_code
