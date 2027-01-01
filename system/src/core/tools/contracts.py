import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeAlias, TypeVar, Union


T = TypeVar("T")
T_co = TypeVar("T_co", covariant=True)


@dataclass(frozen=True)
class ToolSuccessResult(Generic[T_co]):
    """Execução técnica bem-sucedida; `None` representa ausência de dados."""

    data: T_co | None = None


@dataclass(frozen=True)
class ToolFailureResult:
    """Falha técnica controlada.

    `retryable` indica a elegibilidade da falha para nova tentativa, não que
    repetir a operação seja seguro (ADR-016).
    """

    code: str
    message: str
    retryable: bool

    def __post_init__(self) -> None:
        _require_text(self.code, "ToolFailureResult code")
        _require_text(self.message, "ToolFailureResult message")
        _require_bool(self.retryable, "ToolFailureResult retryable")


# `Union` mantém o alias parametrizável, como em `ToolResult[object]`, no 3.10.
ToolResult: TypeAlias = Union[ToolSuccessResult[T], ToolFailureResult]


@dataclass(frozen=True)
class ParameterConstraint:
    """Restrição de valor declarada pela Tool para um parâmetro (ADR-013).

    `is_satisfied_by` recebe o valor já validado quanto ao tipo e retorna um
    booleano. É síncrono, determinístico e sem I/O. `description` completa a
    mensagem da falha, como em "must be positive", e não contém valores recebidos.
    """

    description: str
    is_satisfied_by: Callable[[Any], bool]

    def __post_init__(self) -> None:
        _require_text(self.description, "ParameterConstraint description")

        if not callable(self.is_satisfied_by):
            raise TypeError("ParameterConstraint is_satisfied_by must be callable.")


@dataclass(frozen=True)
class ParameterSpec:
    """Parâmetro aceito por uma Tool.

    `expected_type` é uma classe utilizável em `isinstance`. Tipos
    parametrizados, como `list[str]`, não são aceitos. `constraints` são
    verificadas em ordem pelo ToolRunner, antes de executar a Tool.
    """

    name: str
    expected_type: type
    required: bool = True
    constraints: tuple[ParameterConstraint, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.name, "ParameterSpec name")
        _require_runtime_class(self.expected_type, "ParameterSpec expected_type")
        _require_bool(self.required, "ParameterSpec required")

        if not isinstance(self.constraints, tuple) or not all(
            isinstance(constraint, ParameterConstraint)
            for constraint in self.constraints
        ):
            raise TypeError(
                "ParameterSpec constraints must be a tuple of ParameterConstraint."
            )


@dataclass(frozen=True)
class RetryPolicy:
    """Configuração de retry, desabilitado por padrão (ADR-016).

    `max_attempts` inclui a execução inicial.
    """

    enabled: bool = False
    max_attempts: int = 1
    interval_seconds: float = 0.0
    backoff_multiplier: float = 1.0

    def __post_init__(self) -> None:
        _require_bool(self.enabled, "RetryPolicy enabled")

        # `bool` é subclasse de `int` e não representa uma quantidade.
        if isinstance(self.max_attempts, bool) or not isinstance(
            self.max_attempts, int
        ):
            raise TypeError("RetryPolicy max_attempts must be an integer.")

        if self.max_attempts < 1:
            raise ValueError("RetryPolicy max_attempts must be at least 1.")

        _require_finite_number(self.interval_seconds, "RetryPolicy interval_seconds")

        if self.interval_seconds < 0:
            raise ValueError("RetryPolicy interval_seconds cannot be negative.")

        _require_finite_number(
            self.backoff_multiplier, "RetryPolicy backoff_multiplier"
        )

        if self.backoff_multiplier < 1:
            raise ValueError("RetryPolicy backoff_multiplier must be at least 1.")


class Tool(Protocol):
    """Capacidade técnica executável individualmente (ADR-010)."""

    @property
    def tool_id(self) -> str:
        ...

    @property
    def parameters_spec(self) -> tuple[ParameterSpec, ...]:
        ...

    @property
    def is_retry_safe(self) -> bool:
        ...

    @property
    def retry_policy(self) -> RetryPolicy:
        ...

    async def execute(self, parameters: Mapping[str, object]) -> ToolResult[object]:
        ...


class ToolInvocationPort(Protocol):
    """Porta para invocação técnica de uma Tool individual (ADR-013)."""

    async def invoke(
        self, tool_id: str, parameters: Mapping[str, object]
    ) -> ToolResult[object]:
        ...


def _require_text(value: object, label: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{label} must be text.")

    if not value.strip():
        raise ValueError(f"{label} cannot be empty.")


def _require_bool(value: object, label: str) -> None:
    if not isinstance(value, bool):
        raise TypeError(f"{label} must be a boolean.")


def _require_runtime_class(value: object, label: str) -> None:
    message = f"{label} must be a non-parameterized class."

    if not isinstance(value, type):
        raise TypeError(message)

    # No Python 3.10, `list[str]` é instância de `type`; em versões posteriores,
    # `Any` também é. Ambos são recusados por `isinstance`.
    try:
        isinstance(None, value)
    except TypeError as exc:
        raise TypeError(message) from exc


def _require_finite_number(value: object, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{label} must be a number.")

    try:
        finite = math.isfinite(value)
    except OverflowError:
        # Inteiro grande demais para ser representado como `float`.
        finite = False

    if not finite:
        raise ValueError(f"{label} must be finite.")
