from typing import Protocol, TypeVar

from core.domain.capability import CapabilityIntent
from core.domain.context import Context
from core.domain.request import Request


T_co = TypeVar("T_co", covariant=True)


class CapabilityRecognizer(Protocol[T_co]):
    """Reconhecimento síncrono e sem efeitos colaterais (ADR-018).

    Implementado pelo módulo que conhece o tipo do payload. Retorna `None`
    quando a solicitação não corresponde à capacidade.
    """

    def recognize(
        self, request: Request, context: Context
    ) -> CapabilityIntent[T_co] | None:
        ...
