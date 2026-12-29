"""Recuperação de memória no fluxo montado pelo Composition Root."""

import asyncio

import pytest

from composition_root import (
    ConversationMemory,
    compose_application,
    compose_orchestrator,
    compose_sqlite_memory,
)
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import Result, SuccessResult
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider


A = ConversationId("a")
B = ConversationId("b")
REQUEST = Request(message=Message(content="Olá", role=MessageRole.USER))


class SpyExecutor(Executor):
    """Consumidor posterior ao Pipeline: registra o Context recebido."""

    def __init__(self) -> None:
        self.contexts: list[Context] = []

    async def execute(self, request: Request, context: Context) -> Result:
        assert request is REQUEST
        self.contexts.append(context)
        return SuccessResult("Resposta")


def entries(*contents: str) -> tuple[MemoryEntry, ...]:
    return tuple(MemoryEntry(role=MessageRole.USER, content=c) for c in contents)


def contents(context: Context) -> list[str]:
    return [entry.content for entry in context.memory_entries]


@pytest.fixture(params=["in_memory", "sqlite"])
def memory(request, tmp_path) -> ConversationMemory:
    if request.param == "in_memory":
        return ConversationMemory(InMemoryMemoryProvider(), history_limit=2)

    return compose_sqlite_memory(
        {
            "MEMORY_DATABASE_PATH": str(tmp_path / "memory.db"),
            "MEMORY_HISTORY_LIMIT": "2",
        }
    )


def test_executor_receives_the_history_of_its_own_conversation(memory):
    executor = SpyExecutor()
    application = compose_application(fallback_executor=executor, memory=memory)

    async def run() -> None:
        await memory.provider.append_entries(A, entries("a1", "a2", "a3"))
        await memory.provider.append_entries(B, entries("b1"))
        for conversation_id in (A, B, ConversationId("nova")):
            await application.orchestrator.process(REQUEST, conversation_id)
        await application.orchestrator.process(REQUEST)

    asyncio.run(run())

    assert [context.conversation_id for context in executor.contexts] == [
        A,
        B,
        ConversationId("nova"),
        None,
    ]
    assert [contents(context) for context in executor.contexts] == [
        ["a2", "a3"],
        ["b1"],
        [],
        [],
    ]


def test_simultaneous_conversations_do_not_share_history(memory):
    executor = SpyExecutor()
    application = compose_application(fallback_executor=executor, memory=memory)

    async def run() -> None:
        await memory.provider.append_entries(A, entries("a1"))
        await memory.provider.append_entries(B, entries("b1"))
        await asyncio.gather(
            *(application.orchestrator.process(REQUEST, id_) for id_ in (A, B) * 5)
        )

    asyncio.run(run())

    assert len(executor.contexts) == 10
    for context in executor.contexts:
        assert contents(context) == [f"{context.conversation_id.value}1"]


def test_processing_does_not_store_entries(memory):
    application = compose_application(fallback_executor=SpyExecutor(), memory=memory)

    asyncio.run(application.orchestrator.process(REQUEST, A))

    assert asyncio.run(memory.provider.get_entries(A, 10)) == ()


def test_unavailable_storage_does_not_interrupt_the_answer(tmp_path):
    memory = compose_sqlite_memory(
        {
            "MEMORY_DATABASE_PATH": str(tmp_path / "ausente" / "memory.db"),
            "MEMORY_HISTORY_LIMIT": "2",
        }
    )
    executor = SpyExecutor()
    application = compose_application(fallback_executor=executor, memory=memory)

    response = asyncio.run(application.orchestrator.process(REQUEST, A))

    assert response.content == "Resposta"
    assert executor.contexts == [Context(conversation_id=A)]


def test_memory_is_disabled_unless_composed():
    executor = SpyExecutor()
    application = compose_application(fallback_executor=executor)

    asyncio.run(application.orchestrator.process(REQUEST, A))

    assert executor.contexts == [Context(conversation_id=A)]


# Configuração


def test_configuration_defines_the_database_file(tmp_path):
    path = tmp_path / "memory.db"
    memory = compose_sqlite_memory(
        {"MEMORY_DATABASE_PATH": str(path), "MEMORY_HISTORY_LIMIT": "20"}
    )

    asyncio.run(memory.provider.append_entries(A, entries("a1")))

    assert path.exists()
    assert memory.history_limit == 20


@pytest.mark.parametrize("name", ["MEMORY_DATABASE_PATH", "MEMORY_HISTORY_LIMIT"])
@pytest.mark.parametrize("value", [None, "", "  "])
def test_configuration_is_required(name, value):
    environ = {"MEMORY_DATABASE_PATH": "memory.db", "MEMORY_HISTORY_LIMIT": "20"}
    environ.pop(name)
    if value is not None:
        environ[name] = value

    with pytest.raises(ValueError, match=name):
        compose_sqlite_memory(environ)


@pytest.mark.parametrize("limit", ["0", "-1", "1.5", "²", "vinte"])
def test_configuration_rejects_invalid_limit(limit):
    environ = {"MEMORY_DATABASE_PATH": "memory.db", "MEMORY_HISTORY_LIMIT": limit}

    with pytest.raises(ValueError, match="MEMORY_HISTORY_LIMIT"):
        compose_sqlite_memory(environ)


def test_invalid_limit_is_rejected_during_composition():
    memory = ConversationMemory(InMemoryMemoryProvider(), history_limit=0)

    with pytest.raises(ValueError):
        compose_orchestrator(decision_engine=None, memory=memory)
