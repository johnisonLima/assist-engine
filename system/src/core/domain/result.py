from abc import ABC
from dataclasses import dataclass


@dataclass(frozen=True)
class Result(ABC):
    """Resultado controlado de uma estratégia de execução (ADR-023).

    `data` ainda não é declarado: sua obrigatoriedade e seu valor padrão
    permanecem pendentes de definição arquitetural.
    """

    content: str

    def __post_init__(self) -> None:
        if type(self) is Result:
            raise TypeError("Result is abstract; use one of its variants.")

        if not self.content.strip():
            raise ValueError("Result content cannot be empty.")


@dataclass(frozen=True)
class SuccessResult(Result):
    pass


@dataclass(frozen=True)
class NegativeResult(Result):
    pass


@dataclass(frozen=True)
class NeedsInputResult(Result):
    pass


@dataclass(frozen=True)
class ControlledFailureResult(Result):
    code: str
