"""Regression tests for Docker Compose runtime configuration."""

from pathlib import Path
import unittest


class DockerComposeConfigurationTests(unittest.TestCase):
    def test_flask_receives_jwt_secret_from_environment(self) -> None:
        compose = Path("docker-compose.yml").read_text(encoding="utf-8")

        self.assertIn("JWT_SECRET: ${JWT_SECRET:-}", compose)


if __name__ == "__main__":
    unittest.main()