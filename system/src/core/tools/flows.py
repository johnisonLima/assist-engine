from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TypeAlias

from core.tools.contracts import (
    RetryPolicy,
    ToolFailureResult,
    ToolResult,
    ToolSuccessResult,
)
from core.tools.runner import ToolRunner


@dataclass(frozen=True)
class FromInput:
    """Parâmetro lido da entrada original do fluxo."""

    key: str

    def __post_init__(self) -> None:
        _require_text(self.key, "FromInput key")


@dataclass(frozen=True)
class FromStep:
    """Parâmetro lido dos dados produzidos por uma etapa anterior."""

    step_id: str
    key: str

    def __post_init__(self) -> None:
        _require_text(self.step_id, "FromStep step_id")
        _require_text(self.key, "FromStep key")


ParameterSource: TypeAlias = FromInput | FromStep


@dataclass(frozen=True)
class ToolFlowStep:
    """Etapa que invoca uma Tool individual.

    `retry_policy`, quando informada, substitui a política da Tool somente nesta
    etapa (ADR-016).
    """

    step_id: str
    tool_id: str
    parameter_mapping: Mapping[str, ParameterSource]
    retry_policy: RetryPolicy | None = None

    def __post_init__(self) -> None:
        _require_text(self.step_id, "ToolFlowStep step_id")
        _require_text(self.tool_id, "ToolFlowStep tool_id")

        if not isinstance(self.parameter_mapping, Mapping):
            raise TypeError("ToolFlowStep parameter_mapping must be a mapping.")

        # A cópia impede que o mapping recebido altere a etapa posteriormente.
        parameter_mapping = MappingProxyType(dict(self.parameter_mapping))
        object.__setattr__(self, "parameter_mapping", parameter_mapping)

        for name, source in parameter_mapping.items():
            _require_text(name, "ToolFlowStep parameter name")

            if not isinstance(source, (FromInput, FromStep)):
                raise TypeError(
                    "ToolFlowStep parameter source must be FromInput or FromStep."
                )

        if self.retry_policy is not None and not isinstance(
            self.retry_policy, RetryPolicy
        ):
            raise TypeError("ToolFlowStep retry_policy must be a RetryPolicy or None.")


@dataclass(frozen=True)
class ToolFlow:
    """Composição linear e sequencial de Tools (ADR-010).

    Sem `output_step_id`, a saída é o resultado da última etapa.
    """

    flow_id: str
    steps: tuple[ToolFlowStep, ...]
    output_step_id: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.flow_id, "ToolFlow flow_id")

        if not isinstance(self.steps, tuple) or not all(
            isinstance(step, ToolFlowStep) for step in self.steps
        ):
            raise TypeError("ToolFlow steps must be a tuple of ToolFlowStep.")

        if not self.steps:
            raise ValueError("ToolFlow steps cannot be empty.")

        previous: set[str] = set()

        for step in self.steps:
            if step.step_id in previous:
                raise ValueError(f"ToolFlow step {step.step_id!r} is duplicated.")

            for source in step.parameter_mapping.values():
                if isinstance(source, FromStep) and source.step_id not in previous:
                    raise ValueError(
                        f"ToolFlow step {step.step_id!r} must reference a previous "
                        f"step, not {source.step_id!r}."
                    )

            previous.add(step.step_id)

        if self.output_step_id is not None:
            _require_text(self.output_step_id, "ToolFlow output_step_id")

            if self.output_step_id not in previous:
                raise ValueError("ToolFlow output_step_id must be an existing step.")


class ToolFlowRunner:
    """Coordena as etapas; validação, execução e retry são do ToolRunner."""

    def __init__(self, runner: ToolRunner) -> None:
        self._runner = runner

    async def run(
        self, flow: ToolFlow, parameters: Mapping[str, object]
    ) -> ToolResult[object]:
        if not isinstance(parameters, Mapping):
            return _resolution_failure("ToolFlow input must be a mapping.")

        # A cópia mantém a entrada estável entre as etapas assíncronas.
        flow_input = dict(parameters)
        results: dict[str, ToolSuccessResult[object]] = {}

        for step in flow.steps:
            arguments = _resolve_parameters(step, flow_input, results)

            if isinstance(arguments, ToolFailureResult):
                return arguments

            result = await self._runner.run(step.tool_id, arguments, step.retry_policy)

            if isinstance(result, ToolFailureResult):
                return result

            results[step.step_id] = result

        return results[flow.output_step_id or flow.steps[-1].step_id]


def _resolve_parameters(
    step: ToolFlowStep,
    flow_input: Mapping[str, object],
    results: Mapping[str, ToolSuccessResult[object]],
) -> dict[str, object] | ToolFailureResult:
    arguments: dict[str, object] = {}

    for name, source in step.parameter_mapping.items():
        data = (
            flow_input
            if isinstance(source, FromInput)
            else results[source.step_id].data
        )

        # Uma chave presente com valor `None` segue para validação no ToolRunner.
        if not isinstance(data, Mapping) or source.key not in data:
            return _resolution_failure(
                f"Parameter {name!r} of step {step.step_id!r} could not be resolved."
            )

        arguments[name] = data[source.key]

    return arguments


def _resolution_failure(message: str) -> ToolFailureResult:
    return ToolFailureResult(
        code="tool_flow.parameter_resolution_failed", message=message, retryable=False
    )


def _require_text(value: object, label: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{label} must be text.")

    if not value.strip():
        raise ValueError(f"{label} cannot be empty.")
