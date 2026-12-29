from abc import ABC, abstractmethod

from core.domain.conversation import ConversationId
from core.domain.request import Request
from core.domain.result import Result


class IMemoryRecorder(ABC):
    """Gravação lógica de um turno, coordenada pelo Orchestrator (ADR-027)."""

    @abstractmethod
    async def record(
        self, conversation_id: ConversationId, request: Request, result: Result
    ) -> None:
        """Grava o turno conforme a política aplicável ao `result` original.

        Um turno que a política não armazena é ignorado sem erro. Falhas conhecidas
        do armazenamento levantam `MemoryProviderError`. O chamador não deve repetir
        a operação: após uma falha ou um cancelamento, o turno pode já estar gravado.
        """
        ...
