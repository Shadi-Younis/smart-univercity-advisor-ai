"""Shared contract for internal AI function tools."""

from __future__ import annotations

from typing import Any, Protocol


class FunctionTool(Protocol):
    """Minimal contract required by :class:`ToolManager`."""

    name: str
    description: str

    def get_declaration(self) -> dict[str, Any]:
        """Return an SDK-independent function declaration."""
        ...

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute the tool with validated arguments."""
        ...
