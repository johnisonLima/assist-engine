from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol, TypeAlias

from core.domain.capability import CapabilityKey
from core.domain.result import Result
from core.tools.contracts import ToolFailureResult, ToolResult
from core.tools.flows import ToolFlow


@dataclass(frozen=True)
class ToolTarget:
    """Destino que referencia uma Tool individual pelo identificador."""

    tool_id: str

    def __post_init__(self) -> None:
        _require_text(self.tool_id, "ToolTarget tool_id")


@dataclass(frozen=True)
class ToolFlowTarget:
    """Destino que contém o ToolFlow configurado."""

    flow: ToolFlow

    def __post_init__(self) -> None:
        if not isinstance(self.flow, ToolFlow):
            raise TypeError("ToolFlowTarget flow must be a ToolFlow.")


ExecutionTarget: TypeAlias = ToolTarget | ToolFlowTarget


class ParameterAdapter(Protocol):
    """Transformação estrutural, síncrona e sem I/O do payload (ADR-010).

    Um payload incompatível é representado por `ToolFailureResult` com código
    `invocation.invalid_parameters`. Os parâmetros são validados no ToolRunner.
    """

    def adapt(self, payload: object) -> Mapping[str, object] | ToolFailureResult:
        ...


class ToolResultConverter(Protocol):
    """Conversão, específica da capacidade, do `ToolResult` final em `Result`."""

    def convert(self, result: ToolResult[object]) -> Result:
        ...


@dataclass(frozen=True)
class CapabilityBinding:
    """Associa uma capacidade ao destino, ao adapter e ao conversor (ADR-010)."""

    capability_key: CapabilityKey
    execution_target: ExecutionTarget
    parameter_adapter: ParameterAdapter
    result_converter: ToolResultConverter

    def __post_init__(self) -> None:
        _require_text(self.capability_key, "CapabilityBinding capability_key")

        if not isinstance(self.execution_target, (ToolTarget, ToolFlowTarget)):
            raise TypeError(
                "CapabilityBinding execution_target must be an ExecutionTarget."
            )

        if not callable(getattr(self.parameter_adapter, "adapt", None)):
            raise TypeError(
                "CapabilityBinding parameter_adapter must be a ParameterAdapter."
            )

        if not callable(getattr(self.result_converter, "convert", None)):
            raise TypeError(
                "CapabilityBinding result_converter must be a ToolResultConverter."
            )


class CapabilityBindingCatalog(Protocol):
    """Contrato de consulta de Bindings pela chave da capacidade."""

    def get(self, key: CapabilityKey) -> CapabilityBinding | None:
        ...


class InMemoryCapabilityBindingCatalog:
    """Catálogo fixado na composição, que recusa chaves duplicadas."""

    def __init__(self, bindings: Iterable[CapabilityBinding]) -> None:
        self._bindings: dict[CapabilityKey, CapabilityBinding] = {}

        for binding in bindings:
            key = binding.capability_key

            if key in self._bindings:
                raise ValueError(f"Capability {key!r} is already bound.")

            self._bindings[key] = binding

    def get(self, key: CapabilityKey) -> CapabilityBinding | None:
        return self._bindings.get(key)


def _require_text(value: object, label: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{label} must be text.")

    if not value.strip():
        raise ValueError(f"{label} cannot be empty.")
