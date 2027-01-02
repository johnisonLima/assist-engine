"""POST /v1/chat sobre a Application Layer e o Orchestrator reais."""

import asyncio
import sqlite3
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

import composition_root
from application.chat_service import ChatService, IChatService
from composition_root import ConversationMemory, compose_application
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.ai.exceptions import AIProviderTimeoutError
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.request import Request
from core.domain.result import (
    ControlledFailureResult,
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider
from infrastructure.http.app import create_app
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider
from infrastructure.memory.sqlite_provider import SQLiteMemoryProvider


SECRET = "SEGREDO"
OPENAI = {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"}


class FakeProvider(IAIProvider):
    def __init__(self, *_: object) -> None:
        self.received: list[list[str]] = []
        self.closed = False

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        self.received.append([message.content for message in request.messages])
        text = request.messages[-1].content
        if text == "indisponível":
            raise AIProviderTimeoutError(SECRET)
        if text == "defeito":
            raise RuntimeError(SECRET)
        if text == "trave":
            await asyncio.Event().wait()
        return AIProviderResponse(
            content=f"re: {text}", finish_reason=AIProviderFinishReason.COMPLETED
        )

    async def aclose(self) -> None:
        self.closed = True


class Api:
    def __init__(self, client: TestClient) -> None:
        self.client = client

    def post(self, text: str, conversation_id: str | None = None):
        payload = {"message": text}
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        return self.client.post("/v1/chat", json=payload)

    def say(self, text: str, conversation_id: str | None = None) -> str:
        response = self.post(text, conversation_id)
        assert response.status_code == 200
        assert response.json().keys() == {"id", "content"}
        return response.json()["content"]


@pytest.fixture
def start() -> Iterator[Callable[..., Api]]:
    clients: list[TestClient] = []

    def start_api(
        executor: Executor, memory: IMemoryProvider | None = None, **options: float
    ) -> Api:
        @asynccontextmanager
        async def opener() -> AsyncIterator[IChatService]:
            application = compose_application(
                fallback_executor=executor,
                memory=None if memory is None else ConversationMemory(memory, 10),
            )
            yield ChatService(application.orchestrator)

        client = TestClient(create_app(opener, **options))
        client.__enter__()
        clients.append(client)
        return Api(client)

    yield start_api

    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture(params=["in_memory", "sqlite"])
def memory(request, tmp_path) -> IMemoryProvider:
    if request.param == "in_memory":
        return InMemoryMemoryProvider()
    return SQLiteMemoryProvider(tmp_path / "memory.db")


def stored(memory: IMemoryProvider, conversation_id: str) -> list[str]:
    entries = asyncio.run(memory.get_entries(ConversationId(conversation_id), 100))
    return [entry.content for entry in entries]


# Conversação


def test_conversation_continues_and_is_isolated_from_the_others(start, memory):
    provider = FakeProvider()
    api = start(AIEngine(provider), memory)

    api.say("um", "a")
    api.say("outro", "b")
    api.say("sem conversa")
    api.say("dois", "a")

    assert provider.received == [
        ["um"],
        ["outro"],
        ["sem conversa"],
        ["um", "re: um", "dois"],
    ]
    assert stored(memory, "a") == ["um", "re: um", "dois", "re: dois"]
    assert stored(memory, "b") == ["outro", "re: outro"]


def test_conversation_id_has_no_effect_without_memory(start):
    provider = FakeProvider()
    api = start(AIEngine(provider))

    assert api.say("um", "a") == "re: um"
    assert api.say("dois", "a") == "re: dois"
    assert provider.received == [["um"], ["dois"]]


def test_sqlite_conversation_survives_a_restart(start, tmp_path):
    path = tmp_path / "memory.db"
    start(AIEngine(FakeProvider()), SQLiteMemoryProvider(path)).say("um", "a")

    provider = FakeProvider()
    start(AIEngine(provider), SQLiteMemoryProvider(path)).say("dois", "a")

    assert provider.received == [["um", "re: um", "dois"]]


# Semântica dos resultados


class StubExecutor(Executor):
    def __init__(self, result: Result) -> None:
        self.result = result

    async def execute(self, request: Request, context: Context) -> Result:
        return self.result


@pytest.mark.parametrize(
    ("result", "recorded"),
    [
        (SuccessResult("conteúdo"), True),
        (NegativeResult("conteúdo"), True),
        (NeedsInputResult("conteúdo"), True),
        (ControlledFailureResult("conteúdo", code=SECRET), False),
    ],
    ids=lambda value: type(value).__name__,
)
def test_every_result_is_a_200_without_its_classification(start, result, recorded):
    memory = InMemoryMemoryProvider()

    response = start(StubExecutor(result), memory).post("Oi", "a")

    assert response.status_code == 200
    assert response.json() == {"id": response.json()["id"], "content": "conteúdo"}
    assert SECRET not in response.text
    assert stored(memory, "a") == (["Oi", "conteúdo"] if recorded else [])


# Falhas


def test_known_provider_failure_is_a_200_and_is_not_remembered(start, memory, caplog):
    api = start(AIEngine(FakeProvider()), memory)

    assert "demorou demais" in api.say("indisponível", "a")
    assert stored(memory, "a") == []
    assert SECRET not in caplog.text


def test_unexpected_failure_is_a_500_and_is_not_remembered(start, memory, caplog):
    response = start(AIEngine(FakeProvider()), memory).post("defeito", "a")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert stored(memory, "a") == []
    assert SECRET not in caplog.text + response.text


class FailingMemory(IMemoryProvider):
    def __init__(self, operation: str, error: Exception) -> None:
        self.operation = operation
        self.error = error

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        if self.operation == "read":
            raise self.error
        return ()

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        if self.operation == "write":
            raise self.error


@pytest.mark.parametrize("operation", ["read", "write"])
def test_known_memory_failure_does_not_prevent_the_answer(start, operation, caplog):
    memory = FailingMemory(operation, MemoryProviderError(SECRET))

    assert start(AIEngine(FakeProvider()), memory).say("Oi", "a") == "re: Oi"
    assert SECRET not in caplog.text


@pytest.mark.parametrize("operation", ["read", "write"])
def test_unexpected_memory_failure_is_a_500_recorded_once(start, operation, caplog):
    memory = FailingMemory(operation, RuntimeError("falha"))

    response = start(AIEngine(FakeProvider()), memory).post("Oi", "a")

    assert response.status_code == 500
    errors = [record for record in caplog.records if record.levelname == "ERROR"]
    assert [record.name for record in errors] == [
        "assist_engine.pipeline" if operation == "read" else "assist_engine.http"
    ]


# Tempo máximo


def test_timeout_during_the_generation_records_nothing(start, memory):
    api = start(AIEngine(FakeProvider()), memory, request_timeout=0.2)

    assert api.post("trave", "a").status_code == 504
    # A conversa continua utilizável e sem o turno cancelado.
    assert api.say("Oi", "a") == "re: Oi"
    assert stored(memory, "a") == ["Oi", "re: Oi"]


def test_timeout_during_the_recording_never_stores_half_a_turn(
    start, tmp_path, monkeypatch
):
    monkeypatch.setattr("infrastructure.sqlite_connection._BUSY_TIMEOUT_SECONDS", 1)
    path = tmp_path / "memory.db"
    memory = SQLiteMemoryProvider(path)
    api = start(AIEngine(FakeProvider()), memory, request_timeout=0.3)
    api.say("um", "a")

    # Permite a leitura do histórico e bloqueia somente a gravação.
    blocker = sqlite3.connect(path, isolation_level=None)
    blocker.execute("PRAGMA journal_mode = WAL")
    blocker.execute("BEGIN IMMEDIATE")
    try:
        response = api.post("dois", "a")
    finally:
        blocker.execute("ROLLBACK")
        blocker.close()

    # A Response já estava pronta e se perde com o cancelamento (S5-07).
    assert response.status_code == 504
    assert stored(memory, "a") == ["um", "re: um"]


# Composição de produção


@pytest.mark.parametrize("with_knowledge", [False, True])
def test_production_composition_answers_over_http(
    monkeypatch, tmp_path, with_knowledge
):
    provider = FakeProvider()
    monkeypatch.setattr(composition_root, "OpenAIProvider", lambda _: provider)
    environ = {
        **OPENAI,
        "MEMORY_DATABASE_PATH": str(tmp_path / "memory.db"),
        "MEMORY_HISTORY_LIMIT": "4",
    }
    if with_knowledge:
        documents = tmp_path / "docs"
        documents.mkdir()
        (documents / "prazo.md").write_text("O prazo de entrega é dez dias.", "utf-8")
        environ |= {
            "KNOWLEDGE_ROOT": str(documents),
            "KNOWLEDGE_CHUNK_SIZE": "100",
            "KNOWLEDGE_CHUNK_OVERLAP": "0",
            "KNOWLEDGE_MODE": "STRICT_GROUNDED",
            "KNOWLEDGE_RETRIEVAL_LIMIT": "3",
            "KNOWLEDGE_MAX_CONTENT_LENGTH": "1000",
            "KNOWLEDGE_MAX_SOURCES_LENGTH": "1000",
        }

    app = create_app(lambda: composition_root.open_chat_service(environ))
    with TestClient(app) as client:
        api = Api(client)
        first = api.say("Qual é o prazo de entrega?", "a")
        api.say("E o prazo de entrega para o exterior?", "a")
        assert not provider.closed

    assert ("prazo.md" in first) is with_knowledge
    assert "Qual é o prazo de entrega?" in provider.received[1]
    assert provider.closed
