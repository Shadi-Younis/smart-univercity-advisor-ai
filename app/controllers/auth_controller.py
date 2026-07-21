from flask import Blueprint, jsonify, request

from app.services.auth_service import AuthService


class AuthController:
    def __init__(self, auth_service: AuthService | None = None) -> None:
        self.auth_service = auth_service or AuthService()
        self.blueprint = Blueprint("auth", __name__)
        self.blueprint.add_url_rule(
            "/auth/register",
            view_func=self.register,
            methods=["POST"],
        )
        self.blueprint.add_url_rule(
            "/auth/login",
            view_func=self.login,
            methods=["POST"],
        )

    def register(self):
        response_body, status_code = self.auth_service.register(
            request.get_json() or {}
        )
        return jsonify(response_body), status_code

    def login(self):
        response_body, status_code = self.auth_service.login(
            request.get_json() or {}
        )
        return jsonify(response_body), status_code
