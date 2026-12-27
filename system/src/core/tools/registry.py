from typing import Protocol

from core.tools.contracts import Tool
from core.tools.metadata import read_tool_metadata


class ToolRegistry(Protocol):
    """Contrato de localização de Tools individuais (ADR-010)."""

    def get(self, tool_id: str) -> Tool | None:
        ...


class InMemoryToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Registra a Tool, recusando metadados inválidos e IDs duplicados."""
        tool_id = read_tool_metadata(tool).tool_id

        if tool_id in self._tools:
            raise ValueError(f"Tool {tool_id!r} is already registered.")

        self._tools[tool_id] = tool

    def get(self, tool_id: str) -> Tool | None:
        return self._tools.get(tool_id)
