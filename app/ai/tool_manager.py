"""Registry and dispatcher for internal AI function tools."""

from __future__ import annotations

from typing import Any

from app.tools.base import FunctionTool


class ToolManager:
    """Register tools and route validated execution requests to them."""

    def __init__(
        self,
        tools: list[FunctionTool] | None = None,
    ) -> None:
        self._tools: dict[str, FunctionTool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: FunctionTool) -> None:
        """Register one tool while preserving registration order."""
        tool_name = getattr(tool, "name", None)
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool name must be a non-empty string")
        if tool_name in self._tools:
            raise ValueError(f"tool '{tool_name}' is already registered")

        self._tools[tool_name] = tool

    def get_declarations(self) -> list[dict[str, Any]]:
        """Return declarations for all tools in registration order."""
        return [tool.get_declaration() for tool in self._tools.values()]

    def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a registered tool and return its result unchanged."""
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool_name must be a non-empty string")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be a dictionary")

        tool = self._tools.get(tool_name)
        if tool is None:
            raise ValueError(f"unknown tool: {tool_name}")

        return tool.execute(arguments)
