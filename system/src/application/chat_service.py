"""Fronteira da Application Layer para solicitações de chat (ADR-035)."""

from abc import ABC, abstractmethod

from core.application.orchestrator import Orchestrator
from core.domain.conversation import ConversationId
from core.domain.message import Message
from core.domain.request import Request
from core.domain.response import Response


class IChatService(ABC):
    """Entrada usada pelos Adapters, que não conhecem o Orchestrator."""

    @abstractmethod
    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        """Processa a mensagem normalizada e devolve a resposta do Core.

        Sem `conversation_id`, a execução não usa memória conversacional. Exceções
        inesperadas se propagam.
        """


class ChatService(IChatService):
    """Prepara o Request e aciona o Orchestrator."""

    def __init__(self, orchestrator: Orchestrator) -> None:
        self._orchestrator = orchestrator

    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        return await self._orchestrator.process(
            Request(message=message), conversation_id
        )
