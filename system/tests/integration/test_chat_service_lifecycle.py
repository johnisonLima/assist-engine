"""Composição de produção e encerramento, com o AI Provider simulado."""

import asyncio
from collections.abc import Mapping

import pytest
from fastapi.testclient import TestClient

import composition_root
from application.chat_service import IChatService
from composition_root import open_chat_service
from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from infrastructure.ai.openai_provider import OpenAIProviderConfig
from infrastructure.http.app import create_app


OPENAI = {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"}
CONVERSATION = ConversationId("conversa")


class FakeProvider(IAIProvider):
    created: list["FakeProvider"] = []

    def __init__(self, config: OpenAIProviderConfig) -> None:
        self.config = config
        self.closed = 0
        self.received: list[list[str]] = []
        self.created.append(self)

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        assert not self.closed
        self.received.append([message.content for message in request.messages])
        return AIProviderResponse(
            content="Oi", finish_reason=AIProviderFinishReason.COMPLETED
        )

    async def aclose(self) -> None:
        self.closed += 1


@pytest.fixture
def providers(monkeypatch) -> list[FakeProvider]:
    monkeypatch.setattr(FakeProvider, "created", [])
    monkeypatch.setattr(composition_root, "OpenAIProvider", FakeProvider)
    return FakeProvider.created


@pytest.fixture
def memory(tmp_path) -> dict[str, str]:
    return {
        "MEMORY_DATABASE_PATH": str(tmp_path / "memory.db"),
        "MEMORY_HISTORY_LIMIT": "4",
    }


@pytest.fixture
def knowledge(tmp_path) -> dict[str, str]:
    root = tmp_path / "docs"
    root.mkdir()
    (root / "prazo.md").write_text("O prazo de entrega é de dez dias.", "utf-8")
    return {
        "KNOWLEDGE_ROOT": str(root),
        "KNOWLEDGE_CHUNK_SIZE": "100",
        "KNOWLEDGE_CHUNK_OVERLAP": "0",
        "KNOWLEDGE_MODE": "STRICT_GROUNDED",
        "KNOWLEDGE_RETRIEVAL_LIMIT": "3",
        "KNOWLEDGE_MAX_CONTENT_LENGTH": "1000",
        "KNOWLEDGE_MAX_SOURCES_LENGTH": "1000",
    }


async def ask(service: IChatService, text: str) -> str:
    message = Message(content=text, role=MessageRole.USER)
    return (await service.send(message, CONVERSATION)).content


def talk(environ: Mapping[str, str], *texts: str) -> list[str]:
    async def run() -> list[str]:
        async with open_chat_service(environ) as service:
            return [await ask(service, text) for text in texts]

    return asyncio.run(run())


@pytest.mark.parametrize("blank", [{}, {"MEMORY_HISTORY_LIMIT": " ", "KNOWLEDGE_ROOT": ""}])
def test_only_openai_is_required(providers, blank):
    assert talk({**OPENAI, **blank}, "um", "dois") == ["Oi", "Oi"]

    (provider,) = providers
    assert provider.config == OpenAIProviderConfig("test-key", "test-model")
    # Sem memória, a segunda mensagem não leva histórico.
    assert provider.received == [["um"], ["dois"]]
    assert provider.closed == 1


def test_memory_is_enabled_by_its_configuration(providers, memory):
    talk({**OPENAI, **memory}, "um", "dois")

    assert providers[0].received == [["um"], ["um", "Oi", "dois"]]


def test_knowledge_is_enabled_by_its_configuration(providers, knowledge):
    (answer,) = talk({**OPENAI, **knowledge}, "Qual é o prazo de entrega?")

    assert "prazo.md" in answer
    assert any("dez dias" in text for text in providers[0].received[0])


@pytest.mark.parametrize("missing", OPENAI)
def test_missing_openai_configuration_prevents_startup(providers, missing):
    with pytest.raises(ValueError, match=missing):
        talk({**OPENAI, missing: ""})

    assert providers == []


@pytest.mark.parametrize("group", ["memory", "knowledge"])
def test_partial_configuration_is_refused_without_opening_resources(
    providers, request, group
):
    configuration = request.getfixturevalue(group)

    # Qualquer variável, sozinha, indica a intenção de habilitar a capacidade.
    for name, value in configuration.items():
        with pytest.raises(ValueError, match="Environment variable"):
            talk({**OPENAI, name: value})

    assert providers == []


def test_failure_after_the_provider_is_created_closes_it(providers, monkeypatch):
    def fail(**_: object) -> None:
        raise RuntimeError("falha na composição")

    monkeypatch.setattr(composition_root, "compose_application", fail)

    with pytest.raises(RuntimeError, match="falha na composição"):
        talk(OPENAI)

    assert [provider.closed for provider in providers] == [1]


def test_cancellation_closes_the_provider(providers):
    async def run() -> None:
        started = asyncio.Event()

        async def serve() -> None:
            async with open_chat_service(OPENAI):
                started.set()
                await asyncio.Event().wait()

        task = asyncio.create_task(serve())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())

    assert providers[0].closed == 1


def test_http_application_owns_the_lifetime_of_the_composition(providers):
    app = create_app(lambda: open_chat_service(OPENAI))
    assert providers == []

    with TestClient(app):
        assert [provider.closed for provider in providers] == [0]

    assert [provider.closed for provider in providers] == [1]


@pytest.mark.parametrize(
    "url", ["http://remote.example/v1", "https://user:SEGREDO@remote.example/v1"]
)
def test_unsafe_openai_url_is_refused_before_the_provider_exists(providers, url):
    environ = {**OPENAI, "OPENAI_BASE_URL": url, "OPENAI_ALLOW_INSECURE_BASE_URL": "1"}

    with pytest.raises(ValueError, match="OpenAI base_url") as caught:
        with TestClient(create_app(lambda: open_chat_service(environ))):
            pytest.fail("a aplicação não deveria iniciar")

    assert providers == []
    assert "SEGREDO" not in str(caught.value)


def test_invalid_configuration_prevents_the_http_application_from_starting(providers):
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        with TestClient(create_app(lambda: open_chat_service({}))):
            pytest.fail("a aplicação não deveria iniciar")

    assert providers == []
