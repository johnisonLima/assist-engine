from collections.abc import Mapping

from core.tools.contracts import ToolInvocationPort, ToolResult
from core.tools.runner import ToolRunner


class ToolInvocationPortAdapter(ToolInvocationPort):
    """Delega ao ToolRunner compartilhado, responsável por validação e retry."""

    def __init__(self, runner: ToolRunner) -> None:
        self._runner = runner

    async def invoke(
        self, tool_id: str, parameters: Mapping[str, object]
    ) -> ToolResult[object]:
        return await self._runner.run(tool_id, parameters)
