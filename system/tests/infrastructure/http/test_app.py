from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from application.chat_service import IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message
from core.domain.response import Response
from infrastructure.http.app import create_app


class FakeChatService(IChatService):
    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        return Response(content="Oi")


class Opener:
    """Abre um serviço novo por inicialização e registra a ordem dos eventos."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.services: list[IChatService] = []

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[IChatService]:
        self.events.append("open")
        self.services.append(FakeChatService())
        try:
            yield self.services[-1]
        finally:
            self.events.append("close")


def expose_service(app: FastAPI) -> list[object]:
    """Acrescenta uma rota, somente do teste, que revela o serviço recebido."""
    seen: list[object] = []

    @app.get("/probe")
    async def probe(request: Request) -> None:
        seen.append(request.state.chat_service)

    return seen


def test_creation_returns_an_application_and_opens_nothing():
    opener = Opener()

    assert isinstance(create_app(opener), FastAPI)
    assert opener.events == []


def test_dependencies_are_required():
    with pytest.raises(TypeError):
        create_app()


@pytest.mark.parametrize("path", ["/", "/docs", "/redoc", "/openapi.json", "/health"])
def test_no_other_route_is_exposed(path):
    app = create_app(Opener())

    with TestClient(app) as client:
        assert client.get(path).status_code == 404
        assert client.post(path).status_code == 404


def test_injected_service_is_available_only_between_startup_and_shutdown():
    opener = Opener()
    app = create_app(opener)
    seen = expose_service(app)

    with TestClient(app) as client:
        assert opener.events == ["open"]
        client.get("/probe")
        client.get("/probe")
        # Nenhum recurso é aberto ou encerrado por requisição.
        assert opener.events == ["open"]

    assert opener.events == ["open", "close"]
    assert seen == [opener.services[0]] * 2


def test_applications_do_not_share_state():
    openers = Opener(), Opener()
    apps = [create_app(opener) for opener in openers]
    seen = [expose_service(app) for app in apps]

    with TestClient(apps[0]) as first, TestClient(apps[1]) as second:
        first.get("/probe")
        second.get("/probe")

    assert seen[0] == openers[0].services
    assert seen[1] == openers[1].services
    assert seen[0][0] is not seen[1][0]


def test_restart_opens_a_new_service():
    opener = Opener()
    app = create_app(opener)
    seen = expose_service(app)

    for _ in range(2):
        with TestClient(app) as client:
            client.get("/probe")

    assert opener.events == ["open", "close"] * 2
    assert seen == opener.services
    assert seen[0] is not seen[1]


def test_startup_failure_prevents_the_application_from_starting():
    error = ValueError("configuração inválida")

    @asynccontextmanager
    async def failing() -> AsyncIterator[IChatService]:
        raise error
        yield

    with pytest.raises(ValueError) as caught:
        with TestClient(create_app(failing)):
            pytest.fail("a aplicação não deveria iniciar")

    assert caught.value is error


def test_shutdown_failure_is_not_hidden():
    @asynccontextmanager
    async def failing() -> AsyncIterator[IChatService]:
        yield FakeChatService()
        raise RuntimeError("falha ao encerrar")

    with pytest.raises(RuntimeError, match="falha ao encerrar"):
        with TestClient(create_app(failing)):
            pass


def test_unexpected_failure_does_not_expose_details():
    opener = Opener()
    app = create_app(opener)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("detalhe interno")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")
        assert response.status_code == 500
        assert "detalhe interno" not in response.text
        # Uma requisição com falha não encerra os recursos da aplicação.
        assert opener.events == ["open"]
