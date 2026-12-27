from dataclasses import dataclass
from typing import Generic, NewType, TypeVar


T_co = TypeVar("T_co", covariant=True)

CapabilityKey = NewType("CapabilityKey", str)


@dataclass(frozen=True)
class CapabilityIntent(Generic[T_co]):
    """Intenção de capacidade reconhecida para a execução (ADR-010 e ADR-018).

    `payload` é opaco ao Core: não é validado, interpretado nem copiado.
    """

    capability_key: CapabilityKey
    payload: T_co
