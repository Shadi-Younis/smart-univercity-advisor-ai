"""Regression tests for Docker Compose and container runtime configuration."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DockerComposeConfigurationTests(unittest.TestCase):
    def test_flask_receives_jwt_secret_from_environment(self) -> None:
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

        self.assertIn("JWT_SECRET: ${JWT_SECRET:-}", compose)

    def test_env_example_contains_placeholders_not_credentials(self) -> None:
        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")

        self.assertIn("GEMINI_API_KEY=your_gemini_api_key_here", env_example)
        self.assertIn(
            "JWT_SECRET=generate_a_strong_random_secret",
            env_example,
        )
        gemini_credential_pattern = r"^GEMINI_API_KEY=" + r"AIza\S+"
        self.assertIsNone(
            re.search(gemini_credential_pattern, env_example, re.MULTILINE)
        )
        self.assertIsNone(
            re.search(r"^JWT_SECRET=[0-9a-f]{32,}$", env_example, re.MULTILINE)
        )

    def test_env_example_jwt_placeholder_meets_the_enforced_length(self) -> None:
        """The template must not hand out a secret the app would reject."""
        from app.config.settings import MIN_JWT_SECRET_LENGTH

        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
        placeholder = re.search(
            r"^JWT_SECRET=(.+)$", env_example, re.MULTILINE
        )

        self.assertIsNotNone(placeholder)
        self.assertGreaterEqual(
            len(placeholder.group(1).strip()), MIN_JWT_SECRET_LENGTH
        )


class ContainerRuntimeTests(unittest.TestCase):
    def test_container_runs_gunicorn_and_not_the_development_server(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

        self.assertIn("gunicorn", dockerfile)
        self.assertIn("app.main:app", dockerfile)
        self.assertNotIn("flask", dockerfile.split("CMD")[-1])

    def test_gunicorn_config_is_copied_into_the_image(self) -> None:
        """CMD references the config file, so the image must contain it."""
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

        self.assertIn("COPY gunicorn.conf.py", dockerfile)

    def test_requirements_pin_gunicorn(self) -> None:
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

        self.assertIsNotNone(
            re.search(r"^gunicorn==\d+\.\d+", requirements, re.MULTILINE)
        )


if __name__ == "__main__":
    unittest.main()
