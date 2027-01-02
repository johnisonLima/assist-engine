import asyncio

import pytest

from application.chat_service import ChatService, IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.response import Response


MESSAGE = Message(content="Olá", role=MessageRole.USER)
RESPONSE = Response(content="Oi")


class FakeOrchestrator:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.received: list[tuple[Request, ConversationId | None]] = []

    async def process(
        self, request: Request, conversation_id: ConversationId | None = None
    ) -> Response:
        self.received.append((request, conversation_id))
        if self.error is not None:
            raise self.error
        return RESPONSE


@pytest.mark.parametrize("identity", [(), (ConversationId("conversa"),)])
def test_request_is_prepared_and_identity_is_sent_separately(identity):
    orchestrator = FakeOrchestrator()

    response = asyncio.run(ChatService(orchestrator).send(MESSAGE, *identity))

    assert response is RESPONSE
    ((request, conversation_id),) = orchestrator.received
    assert request.message is MESSAGE
    assert request.interaction_id is None
    assert conversation_id is (identity[0] if identity else None)


def test_unexpected_exception_propagates_unchanged():
    error = RuntimeError("inesperada")

    with pytest.raises(RuntimeError) as caught:
        asyncio.run(ChatService(FakeOrchestrator(error)).send(MESSAGE))

    assert caught.value is error


def test_contract_cannot_be_instantiated():
    with pytest.raises(TypeError):
        IChatService()
