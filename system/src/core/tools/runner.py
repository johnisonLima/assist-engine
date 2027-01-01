import asyncio
import inspect
import math
from collections.abc import Awaitable, Callable, Mapping

from core.tools.contracts import (
    ParameterSpec,
    RetryPolicy,
    Tool,
    ToolFailureResult,
    ToolResult,
    ToolSuccessResult,
)
from core.tools.metadata import ToolContractError, read_tool_metadata
from core.tools.registry import ToolRegistry


class ToolRunner:
    """Mecanismo único de validação, execução e retry de Tools (ADR-016).

    Exceções inesperadas da Tool propagam-se sem conversão e sem nova tentativa.
    """

    def __init__(
        self,
        registry: ToolRegistry,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._registry = registry
        self._sleep = sleep

    async def run(
        self,
        tool_id: str,
        parameters: Mapping[str, object],
        override_retry_policy: RetryPolicy | None = None,
    ) -> ToolResult[object]:
        if not isinstance(tool_id, str) or not tool_id.strip():
            return _invalid_parameters("Tool identifier must be non-empty text.")

        tool = self._registry.get(tool_id)

        if tool is None:
            return _tool_not_found(f"Tool {tool_id!r} is not registered.")

        metadata = read_tool_metadata(tool)

        if metadata.tool_id != tool_id:
            raise ToolContractError(
                f"Tool registered as {tool_id!r} declares another tool_id."
            )

        policy = _effective_policy(metadata.retry_policy, override_retry_policy)

        if not isinstance(parameters, Mapping):
            return _invalid_parameters("Parameters must be a mapping.")

        # A cópia garante que os valores validados sejam os executados.
        arguments = dict(parameters)
        problem = _find_parameter_problem(arguments, metadata.parameters_spec)

        if problem is not None:
            return _invalid_parameters(problem)

        attempt = 1

        while True:
            # Cada tentativa recebe sua cópia: a Tool pode alterar o mapping.
            result = await _execute(tool, tool_id, dict(arguments))

            can_retry = (
                policy.enabled
                and attempt < policy.max_attempts
                and metadata.is_retry_safe
                and isinstance(result, ToolFailureResult)
                and result.retryable
            )

            if not can_retry:
                return result

            await self._sleep(_retry_delay(policy, attempt))
            attempt += 1


async def _execute(
    tool: Tool, tool_id: str, arguments: dict[str, object]
) -> ToolResult[object]:
    execution = tool.execute(arguments)

    if not inspect.isawaitable(execution):
        raise ToolContractError(f"Tool {tool_id!r} execute must be asynchronous.")

    result = await execution

    if not isinstance(result, (ToolSuccessResult, ToolFailureResult)):
        raise ToolContractError(f"Tool {tool_id!r} must return a ToolResult.")

    return result


def _effective_policy(
    tool_policy: RetryPolicy, override: RetryPolicy | None
) -> RetryPolicy:
    if override is None:
        return tool_policy

    if not isinstance(override, RetryPolicy):
        raise ToolContractError("override_retry_policy must be a RetryPolicy.")

    return override


def _find_parameter_problem(
    arguments: Mapping[object, object], specs: tuple[ParameterSpec, ...]
) -> str | None:
    """Descreve o primeiro problema encontrado, sem expor valores recebidos."""
    # As chaves são validadas antes de qualquer comparação com os nomes.
    if not all(isinstance(key, str) and key.strip() for key in arguments):
        return "Parameter names must be non-empty text."

    unknown = arguments.keys() - {spec.name for spec in specs}

    if unknown:
        return f"Unknown parameters: {', '.join(sorted(map(str, unknown)))}."

    for spec in specs:
        # Ausência é diferente de `None`, que passa pela validação de tipo.
        if spec.name not in arguments:
            if spec.required:
                return f"Missing required parameter: {spec.name}."
            continue

        value = arguments[spec.name]

        if not _matches_type(value, spec.expected_type):
            return f"Parameter {spec.name} must be {spec.expected_type.__name__}."

        for constraint in spec.constraints:
            satisfied = constraint.is_satisfied_by(value)

            if not isinstance(satisfied, bool):
                raise ToolContractError(
                    f"Constraint of parameter {spec.name} must return a boolean."
                )

            if not satisfied:
                return f"Parameter {spec.name} {constraint.description}."

    return None


def _matches_type(value: object, expected_type: type) -> bool:
    # `bool` é subclasse de `int`, mas não é aceito como inteiro (ADR-013).
    if expected_type is int and isinstance(value, bool):
        return False

    return isinstance(value, expected_type)


def _retry_delay(policy: RetryPolicy, attempt: int) -> float:
    """Calcula o atraso após a tentativa `attempt`, contada a partir de 1."""
    try:
        delay = float(policy.interval_seconds) * float(
            policy.backoff_multiplier
        ) ** (attempt - 1)
    except OverflowError as exc:
        raise ToolContractError("Retry delay exceeds the supported range.") from exc

    if not math.isfinite(delay) or delay < 0:
        raise ToolContractError("Retry delay must be finite and non-negative.")

    return delay


def _tool_not_found(message: str) -> ToolFailureResult:
    return ToolFailureResult(
        code="invocation.tool_not_found", message=message, retryable=False
    )


def _invalid_parameters(message: str) -> ToolFailureResult:
    return ToolFailureResult(
        code="invocation.invalid_parameters", message=message, retryable=False
    )
