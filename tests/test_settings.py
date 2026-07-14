from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from app.config.settings import get_gemini_api_key, get_gemini_model


class GeminiSettingsTests(unittest.TestCase):
    def test_missing_gemini_api_key_raises_runtime_error(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "GEMINI_API_KEY environment variable is required",
            ):
                get_gemini_api_key()

    def test_empty_gemini_api_key_raises_runtime_error(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "   "}, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "GEMINI_API_KEY environment variable is required",
            ):
                get_gemini_api_key()

    def test_placeholder_gemini_api_keys_are_rejected(self) -> None:
        placeholders = (
            "your_gemini_api_key_here",
            "PASTE_REAL_GEMINI_API_KEY_HERE",
        )
        for placeholder in placeholders:
            with self.subTest(placeholder=placeholder):
                with patch.dict(
                    os.environ,
                    {"GEMINI_API_KEY": placeholder},
                    clear=True,
                ):
                    with self.assertRaisesRegex(RuntimeError, "contains a placeholder"):
                        get_gemini_api_key()

    def test_valid_gemini_api_key_is_stripped(self) -> None:
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "  test-key  "},
            clear=True,
        ):
            self.assertEqual(get_gemini_api_key(), "test-key")

    def test_missing_gemini_model_raises_runtime_error(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "GEMINI_MODEL environment variable is required",
            ):
                get_gemini_model()

    def test_empty_gemini_model_raises_runtime_error(self) -> None:
        with patch.dict(os.environ, {"GEMINI_MODEL": "   "}, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "GEMINI_MODEL environment variable is required",
            ):
                get_gemini_model()

    def test_valid_gemini_model_is_stripped(self) -> None:
        with patch.dict(
            os.environ,
            {"GEMINI_MODEL": "  test-model  "},
            clear=True,
        ):
            self.assertEqual(get_gemini_model(), "test-model")


if __name__ == "__main__":
    unittest.main()
