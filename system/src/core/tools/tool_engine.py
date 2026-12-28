from collections.abc import Mapping

from core.application.executor import Executor
from core.domain.capability import CapabilityIntent
from core.domain.context import Context
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, Result
from core.tools.capabilities import (
    CapabilityBindingCatalog,
    ExecutionTarget,
    ToolTarget,
)
from core.tools.contracts import ToolFailureResult, ToolResult
from core.tools.flows import ToolFlowRunner
from core.tools.runner import ToolRunner


# Mensagens seguras: a causa é identificada somente pelo código da falha.
_UNAVAILABLE_CONTENT = "Não foi possível atender à solicitação."

_INTENT_MISSING = ControlledFailureResult(
    content=_UNAVAILABLE_CONTENT, code="capability.intent_missing"
)

_INVALID_INTENT = ControlledFailureResult(
    content=_UNAVAILABLE_CONTENT, code="capability.invalid_intent"
)

_BINDING_NOT_FOUND = ControlledFailureResult(
    content=_UNAVAILABLE_CONTENT, code="capability.binding_not_found"
)


class ToolEngine(Executor):
    """Executa a capacidade indicada pela intenção do Context (ADR-010).

    Falhas anteriores a um `ToolResult` são controladas aqui. Todo `ToolResult`,
    inclusive de falha, é convertido pelo Binding. Exceções propagam-se.
    """

    def __init__(
        self,
        *,
        bindings: CapabilityBindingCatalog,
        runner: ToolRunner,
        flow_runner: ToolFlowRunner,
    ) -> None:
        self._bindings = bindings
        self._runner = runner
        self._flow_runner = flow_runner

    async def execute(self, request: Request, context: Context) -> Result:
        intent = context.capability_intent

        if intent is None:
            return _INTENT_MISSING

        if not _is_valid(intent):
            return _INVALID_INTENT

        binding = self._bindings.get(intent.capability_key)

        if binding is None:
            return _BINDING_NOT_FOUND

        adapted = binding.parameter_adapter.adapt(intent.payload)

        if isinstance(adapted, ToolFailureResult):
            return binding.result_converter.convert(adapted)

        tool_result = await self._dispatch(binding.execution_target, adapted)

        return binding.result_converter.convert(tool_result)

    async def _dispatch(
        self, target: ExecutionTarget, parameters: Mapping[str, object]
    ) -> ToolResult[object]:
        if isinstance(target, ToolTarget):
            return await self._runner.run(target.tool_id, parameters)

        return await self._flow_runner.run(target.flow, parameters)


def _is_valid(intent: object) -> bool:
    return (
        isinstance(intent, CapabilityIntent)
        and isinstance(intent.capability_key, str)
        and bool(intent.capability_key.strip())
    )
