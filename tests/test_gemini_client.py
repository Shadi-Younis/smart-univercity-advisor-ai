from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any

from google.genai import types

from app.ai.gemini_client import GeminiClient

TOOL_DECLARATION = {
    "name": "get_student_profile",
    "description": "Return the academic profile of a student.",
    "parameters": {
        "type": "object",
        "properties": {
            "student_id": {
                "type": "integer",
                "description": "The database ID of the student.",
            }
        },
        "required": ["student_id"],
        "additionalProperties": False,
    },
}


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


class FakeModelsForTools:
    def __init__(self, response: object | None = None) -> None:
        self.response = response or SimpleNamespace(
            text="OK", function_calls=None, candidates=[]
        )
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: list, config: object) -> object:
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self.response


class FakeSdkClientForTools:
    def __init__(self, response: object | None = None) -> None:
        self.models = FakeModelsForTools(response)


class GeminiClientGenerateWithToolsTests(unittest.TestCase):
    @staticmethod
    def make_client(
        response: object | None = None,
    ) -> tuple[GeminiClient, FakeSdkClientForTools]:
        sdk_client = FakeSdkClientForTools(response)
        client = GeminiClient(
            api_key="test-api-key",
            model="test-model",
            sdk_client=sdk_client,
        )
        return client, sdk_client

    @staticmethod
    def make_contents() -> list:
        return [types.Content(role="user", parts=[types.Part.from_text(text="hi")])]

    def test_tool_declarations_are_attached_to_the_request(self) -> None:
        client, sdk_client = self.make_client()

        client.generate_with_tools(self.make_contents(), [TOOL_DECLARATION])

        config = sdk_client.models.calls[0]["config"]
        function_declarations = config.tools[0].function_declarations
        self.assertEqual(len(function_declarations), 1)
        self.assertEqual(function_declarations[0].name, "get_student_profile")
        self.assertEqual(
            function_declarations[0].parameters_json_schema,
            TOOL_DECLARATION["parameters"],
        )

    def test_automatic_function_calling_is_disabled(self) -> None:
        client, sdk_client = self.make_client()

        client.generate_with_tools(self.make_contents(), [TOOL_DECLARATION])

        config = sdk_client.models.calls[0]["config"]
        self.assertIs(config.automatic_function_calling.disable, True)

    def test_system_instruction_is_forwarded(self) -> None:
        client, sdk_client = self.make_client()

        client.generate_with_tools(
            self.make_contents(),
            [TOOL_DECLARATION],
            system_instruction="Be concise.",
        )

        config = sdk_client.models.calls[0]["config"]
        self.assertEqual(config.system_instruction, "Be concise.")

    def test_empty_contents_raises_value_error(self) -> None:
        client, sdk_client = self.make_client()

        with self.assertRaisesRegex(ValueError, "contents must not be empty"):
            client.generate_with_tools([], [TOOL_DECLARATION])
        self.assertEqual(sdk_client.models.calls, [])

    def test_empty_tools_raises_value_error(self) -> None:
        client, sdk_client = self.make_client()

        with self.assertRaisesRegex(ValueError, "tools must not be empty"):
            client.generate_with_tools(self.make_contents(), [])
        self.assertEqual(sdk_client.models.calls, [])

    def test_non_list_contents_raises_type_error(self) -> None:
        client, sdk_client = self.make_client()

        with self.assertRaisesRegex(TypeError, "contents must be a list"):
            client.generate_with_tools("not a list", [TOOL_DECLARATION])  # type: ignore[arg-type]
        self.assertEqual(sdk_client.models.calls, [])

    def test_returns_raw_response_unchanged(self) -> None:
        response = SimpleNamespace(text="raw", function_calls=None, candidates=[])
        client, sdk_client = self.make_client(response)

        result = client.generate_with_tools(self.make_contents(), [TOOL_DECLARATION])

        self.assertIs(result, response)


if __name__ == "__main__":
    unittest.main()
