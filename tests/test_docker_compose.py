"""Regression tests for Docker Compose runtime configuration."""

from pathlib import Path
import re
import unittest


class DockerComposeConfigurationTests(unittest.TestCase):
    def test_flask_receives_jwt_secret_from_environment(self) -> None:
        compose = Path("docker-compose.yml").read_text(encoding="utf-8")

        self.assertIn("JWT_SECRET: ${JWT_SECRET:-}", compose)

    def test_env_example_contains_placeholders_not_credentials(self) -> None:
        env_example = Path(".env.example").read_text(encoding="utf-8")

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


if __name__ == "__main__":
    unittest.main()
