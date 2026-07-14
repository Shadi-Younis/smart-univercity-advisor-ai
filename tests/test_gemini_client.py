from __future__ import annotations

import unittest
from types import SimpleNamespace

from app.ai.gemini_client import GeminiClient


class FakeModels:
    def __init__(self, response_text: str | None = "OK") -> None:
        self.response_text = response_text
        self.calls: list[dict[str, str]] = []
        self.exception: Exception | None = None

    def generate_content(self, *, model: str, contents: str) -> object:
        self.calls.append({"model": model, "contents": contents})
        if self.exception is not None:
            raise self.exception
        return SimpleNamespace(text=self.response_text)


class FakeSdkClient:
    def __init__(self, response_text: str | None = "OK") -> None:
        self.models = FakeModels(response_text)


class GeminiClientTests(unittest.TestCase):
    @staticmethod
    def make_client(
        response_text: str | None = "OK",
        *,
        model: str = "test-model",
    ) -> tuple[GeminiClient, FakeSdkClient]:
        sdk_client = FakeSdkClient(response_text)
        client = GeminiClient(
            api_key="test-api-key",
            model=model,
            sdk_client=sdk_client,
        )
        return client, sdk_client

    def test_successful_response_extraction(self) -> None:
        client, _ = self.make_client("GEMINI_OK")
        self.assertEqual(client.generate_text("Test prompt"), "GEMINI_OK")

    def test_response_whitespace_is_stripped(self) -> None:
        client, _ = self.make_client("  GEMINI_OK\n")
        self.assertEqual(client.generate_text("Test prompt"), "GEMINI_OK")

    def test_empty_response_raises_runtime_error(self) -> None:
        client, _ = self.make_client("   ")
        with self.assertRaisesRegex(RuntimeError, "Gemini returned an empty response"):
            client.generate_text("Test prompt")

    def test_none_response_text_raises_runtime_error(self) -> None:
        client, _ = self.make_client(None)
        with self.assertRaisesRegex(RuntimeError, "Gemini returned an empty response"):
            client.generate_text("Test prompt")

    def test_empty_prompt_raises_value_error(self) -> None:
        client, sdk_client = self.make_client()
        with self.assertRaisesRegex(ValueError, "prompt must not be empty"):
            client.generate_text("")
        self.assertEqual(sdk_client.models.calls, [])

    def test_whitespace_only_prompt_raises_value_error(self) -> None:
        client, sdk_client = self.make_client()
        with self.assertRaisesRegex(ValueError, "prompt must not be empty"):
            client.generate_text("   \t\n")
        self.assertEqual(sdk_client.models.calls, [])

    def test_non_string_prompt_raises_type_error(self) -> None:
        client, sdk_client = self.make_client()
        with self.assertRaisesRegex(TypeError, "prompt must be a string"):
            client.generate_text(123)  # type: ignore[arg-type]
        self.assertEqual(sdk_client.models.calls, [])

    def test_injected_model_is_passed_to_generate_content(self) -> None:
        client, sdk_client = self.make_client(model="injected-model")
        client.generate_text("Test prompt")
        self.assertEqual(sdk_client.models.calls[0]["model"], "injected-model")

    def test_prompt_is_passed_as_contents_without_rewriting(self) -> None:
        client, sdk_client = self.make_client()
        prompt = "  Keep surrounding spaces  "
        client.generate_text(prompt)
        self.assertEqual(sdk_client.models.calls[0]["contents"], prompt)

    def test_sdk_exceptions_are_not_swallowed_or_replaced(self) -> None:
        client, sdk_client = self.make_client()
        sdk_error = LookupError("SDK failure")
        sdk_client.models.exception = sdk_error

        with self.assertRaises(LookupError) as raised:
            client.generate_text("Test prompt")

        self.assertIs(raised.exception, sdk_error)


if __name__ == "__main__":
    unittest.main()
