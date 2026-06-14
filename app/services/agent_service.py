from typing import Any


class AgentService:
    def handle_query(self, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
        if "student_id" not in data:
            return {"error": "student_id is required"}, 400

        if "message" not in data:
            return {"error": "message is required"}, 400

        message = data["message"]
        if not isinstance(message, str) or not message.strip():
            return {"error": "message must be a non-empty string"}, 400

        return {
            "student_id": data["student_id"],
            "message": message,
            "answer": (
                "Agent endpoint is ready. Gemini integration will be added in "
                "the AI layer."
            ),
            "status": "pending_ai_integration",
        }, 200
