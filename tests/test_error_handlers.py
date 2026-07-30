"""Behavioural tests for the JSON error boundary.

Every error leaving the application must be JSON shaped like the services'
own errors -- {"error": "..."} -- so the frontend can read it. These tests
exercise a real Flask app through its test client; none of them assert on
source text.
"""

from __future__ import annotations

import os
import unittest

from flask import Blueprint, abort

# app.main builds a module-level app on import. Defer pool initialization so
# importing it here never reaches for PostgreSQL.
os.environ.setdefault("ADVISOR_DEFER_POOL_INIT", "1")

from app.main import create_app  # noqa: E402


def build_client():
    """A real app plus a blueprint that raises errors on demand."""
    app = create_app(initialize_pool=False)

    probe = Blueprint("probe", __name__)

    @probe.route("/probe/boom")
    def boom():
        raise RuntimeError("database password is hunter2 and the table is users")

    @probe.route("/probe/forbidden")
    def forbidden():
        abort(403)

    @probe.route("/probe/conflict")
    def conflict():
        abort(409, description="Email is already registered")

    @probe.route("/probe/bad-request")
    def bad_request():
        abort(400)

    app.register_blueprint(probe)

    # Let the error handlers run instead of re-raising into the test client.
    app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.test_client()


class NotFoundAndMethodTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = build_client()

    def test_unknown_path_returns_json_404(self) -> None:
        response = self.client.get("/definitely-not-a-route")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.mimetype, "application/json")
        self.assertEqual(response.get_json(), {"error": "Resource not found"})

    def test_wrong_method_returns_json_405(self) -> None:
        response = self.client.delete("/courses")

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.mimetype, "application/json")
        self.assertEqual(response.get_json(), {"error": "Method not allowed"})

    def test_error_body_uses_the_same_key_as_the_services(self) -> None:
        for path, method in (("/nope", "get"), ("/courses", "delete")):
            with self.subTest(path=path):
                response = getattr(self.client, method)(path)
                body = response.get_json()

                self.assertIsInstance(body, dict)
                self.assertIn("error", body)
                self.assertIsInstance(body["error"], str)


class UnexpectedExceptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = build_client()

    def _crash(self):
        """Hit the crashing route, capturing the server-side log it emits."""
        with self.assertLogs("app.main", level="ERROR") as captured:
            response = self.client.get("/probe/boom")
        return response, captured

    def test_unexpected_exception_returns_json_500(self) -> None:
        response, _ = self._crash()

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.mimetype, "application/json")
        self.assertEqual(response.get_json(), {"error": "Internal server error"})

    def test_unexpected_exception_leaks_nothing_internal(self) -> None:
        response, _ = self._crash()
        payload = response.get_data(as_text=True)

        for leaked in ("hunter2", "Traceback", "RuntimeError", "users", "psycopg2"):
            with self.subTest(leaked=leaked):
                self.assertNotIn(leaked, payload)

    def test_real_exception_is_logged_server_side(self) -> None:
        """The detail withheld from the client must still reach the logs."""
        _, captured = self._crash()

        self.assertTrue(captured.output)
        self.assertIn("hunter2", "\n".join(captured.output))


class HttpExceptionPassthroughTests(unittest.TestCase):
    """The trap: errorhandler(Exception) also sees HTTPException subclasses.

    If those were treated as unexpected crashes, every abort(4xx) in the app
    would silently turn into a 500. These tests pin the correct behaviour.
    """

    def setUp(self) -> None:
        self.client = build_client()

    def test_aborted_statuses_keep_their_own_code(self) -> None:
        for path, expected in (
            ("/probe/bad-request", 400),
            ("/probe/forbidden", 403),
            ("/probe/conflict", 409),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, expected)
                self.assertNotEqual(response.status_code, 500)
                self.assertEqual(response.mimetype, "application/json")

    def test_abort_description_is_preserved_in_the_body(self) -> None:
        response = self.client.get("/probe/conflict")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json(), {"error": "Email is already registered"}
        )

    def test_every_aborted_status_still_returns_json(self) -> None:
        for path in ("/probe/bad-request", "/probe/forbidden", "/probe/conflict"):
            with self.subTest(path=path):
                body = self.client.get(path).get_json()

                self.assertIsInstance(body, dict)
                self.assertIn("error", body)


class ExistingControllerBehaviourTests(unittest.TestCase):
    """The new boundary must not disturb responses controllers already send."""

    def setUp(self) -> None:
        self.client = build_client()

    def test_protected_route_still_returns_its_own_401(self) -> None:
        response = self.client.get("/students/1/profile")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.mimetype, "application/json")
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
