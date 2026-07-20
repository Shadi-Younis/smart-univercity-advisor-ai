"""Gemini client wrapper for one-shot text generation."""

from __future__ import annotations

from typing import Any

from app.config.settings import get_gemini_api_key, get_gemini_model


class GeminiClient:
    """Small wrapper around the official Google Gen AI SDK client."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        sdk_client: object | None = None,
    ) -> None:
        if api_key is None:
            resolved_api_key = get_gemini_api_key()
        else:
            if not isinstance(api_key, str):
                raise TypeError("api_key must be a string")
            resolved_api_key = api_key.strip()
            if not resolved_api_key:
                raise ValueError("api_key must not be empty")

        if model is None:
            resolved_model = get_gemini_model()
        else:
            if not isinstance(model, str):
                raise TypeError("model must be a string")
            resolved_model = model.strip()
            if not resolved_model:
                raise ValueError("model must not be empty")

        if sdk_client is None:
            from google import genai

            sdk_client = genai.Client(api_key=resolved_api_key)

        self._client = sdk_client
        self._model = resolved_model

    def generate_text(self, prompt: str) -> str:
        """Generate plain text from a single prompt."""
        if not isinstance(prompt, str):
            raise TypeError("prompt must be a string")
        if not prompt.strip():
            raise ValueError("prompt must not be empty")

        response = self._client.models.generate_content(
            model=self._model,
            contents=prompt,
        )
        text = getattr(response, "text", None)
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Gemini returned an empty response")

        return text.strip()

    def generate_with_tools(
        self,
        contents: list[Any],
        tools: list[dict[str, Any]],
        system_instruction: str | None = None,
    ) -> Any:
        """Send one turn of a multi-turn, tool-enabled conversation.

        Returns the raw SDK response object unchanged so the caller can
        inspect ``.function_calls`` / ``.text`` / ``.candidates`` itself.
        """
        if not isinstance(contents, list):
            raise TypeError("contents must be a list")
        if not contents:
            raise ValueError("contents must not be empty")

        if not isinstance(tools, list):
            raise TypeError("tools must be a list")
        if not tools:
            raise ValueError("tools must not be empty")

        if system_instruction is not None and not isinstance(system_instruction, str):
            raise TypeError("system_instruction must be a string")

        from google.genai import types

        function_declarations = [
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool.get("description", ""),
                parameters_json_schema=tool["parameters"],
            )
            for tool in tools
        ]

        config_kwargs: dict[str, Any] = {
            "tools": [types.Tool(function_declarations=function_declarations)],
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(
                disable=True
            ),
        }
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction

        return self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        )
