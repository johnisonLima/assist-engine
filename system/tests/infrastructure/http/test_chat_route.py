"""Endpoint sobre um serviço de chat simulado."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from application.chat_service import IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.response import Response
from infrastructure.http.app import create_app
from infrastructure.http.schemas import MAX_CONVERSATION_ID_LENGTH, MAX_MESSAGE_LENGTH


SECRET = "SEGREDO"


class SpyChatService(IChatService):
    def __init__(self, behavior: Callable[[], Awaitable[None]] | None = None) -> None:
        self.behavior = behavior
        self.received: list[tuple[Message, ConversationId | None]] = []
        self.responses: list[Response] = []

    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        self.received.append((message, conversation_id))
        if self.behavior is not None:
            await self.behavior()
        self.responses.append(Response(content=f"re: {message.content}"))
        return self.responses[-1]


@asynccontextmanager
async def _opened(service: IChatService) -> AsyncIterator[IChatService]:
    yield service


def post(service: IChatService, payload: object, **options: float):
    with TestClient(create_app(lambda: _opened(service), **options)) as client:
        return client.post(
            "/v1/chat",
            content=json.dumps(payload),
            headers={"content-type": "application/json"},
        )


@pytest.mark.parametrize(
    "text", ["Olá, tudo bem?", "  日本語 👨‍👩‍👧\n", "😀" * MAX_MESSAGE_LENGTH]
)
@pytest.mark.parametrize(
    "identity", ["conversation-123", "ç" * MAX_CONVERSATION_ID_LENGTH]
)
def test_valid_request_is_translated_in_both_directions(text, identity):
    service = SpyChatService()

    response = post(service, {"message": text, "conversation_id": identity})

    ((message, conversation_id),) = service.received
    assert (message.content, message.role) == (text, MessageRole.USER)
    assert conversation_id == ConversationId(identity)
    assert response.status_code == 200
    assert response.json() == {
        "id": str(service.responses[0].id),
        "content": f"re: {text}",
    }


@pytest.mark.parametrize("extra", [{}, {"conversation_id": None}])
def test_conversation_is_optional(extra):
    service = SpyChatService()

    assert post(service, {"message": "Oi", **extra}).status_code == 200
    assert service.received[0][1] is None


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": " "},
        {"message": "a" * (MAX_MESSAGE_LENGTH + 1)},
        {"message": "Oi", "conversation_id": ""},
        {"message": "Oi", "interaction_id": "i"},
    ],
)
def test_invalid_request_does_not_reach_the_service(payload):
    service = SpyChatService()

    response = post(service, payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert service.received == []


def test_only_post_is_allowed():
    with TestClient(create_app(lambda: _opened(SpyChatService()))) as client:
        response = client.get("/v1/chat")

    assert response.status_code == 405
    assert response.headers["allow"] == "POST"


def test_timeout_is_504_cancels_the_processing_and_is_recorded_once(caplog):
    events: list[str] = []

    async def hang() -> None:
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            events.append("cancelado")
            raise

    started = time.monotonic()
    response = post(
        SpyChatService(hang),
        {"message": SECRET, "conversation_id": SECRET},
        request_timeout=0.02,
    )

    assert time.monotonic() - started < 5
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "processing_timeout"
    assert events == ["cancelado"]
    (record,) = [r for r in caplog.records if r.levelname in ("WARNING", "ERROR")]
    assert record.name == "assist_engine.http"
    assert SECRET not in caplog.text + response.text


def test_timeout_raised_by_the_service_is_an_unexpected_failure(caplog):
    async def fail() -> None:
        raise TimeoutError(SECRET)

    response = post(SpyChatService(fail), {"message": "Oi"})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert SECRET not in caplog.text + response.text
