"""Conversa completa: memória, AI Engine e gravação, montados pelo Composition Root."""

import asyncio
import logging

import pytest

from composition_root import (
    ConversationMemory,
    compose_application,
    compose_sqlite_memory,
)
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderMessageRole,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.ai.exceptions import AIProviderTimeoutError
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.memory.exceptions import MemoryProviderError
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider


A = ConversationId("conversa-a")
B = ConversationId("conversa-b")
USER = AIProviderMessageRole.USER
ASSISTANT = AIProviderMessageRole.ASSISTANT


class EchoProvider(IAIProvider):
    """Substitui somente a chamada externa e guarda o que o provider receberia."""

    def __init__(self) -> None:
        self.received: list[list[tuple[AIProviderMessageRole, str]]] = []

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        self.received.append([(m.role, m.content) for m in request.messages])
        await asyncio.sleep(0)
        current = request.messages[-1].content
        if current == "timeout":
            raise AIProviderTimeoutError("timeout")
        return AIProviderResponse(
            content=f"re: {current}", finish_reason=AIProviderFinishReason.COMPLETED
        )


def sqlite_memory(path, limit: int) -> ConversationMemory:
    return compose_sqlite_memory(
        {"MEMORY_DATABASE_PATH": str(path), "MEMORY_HISTORY_LIMIT": str(limit)}
    )


@pytest.fixture(params=["in_memory", "sqlite"])
def memory(request, tmp_path) -> ConversationMemory:
    if request.param == "in_memory":
        return ConversationMemory(InMemoryMemoryProvider(), history_limit=4)

    return sqlite_memory(tmp_path / "memory.db", 4)


class Conversation:
    def __init__(self, memory: ConversationMemory | None) -> None:
        self.memory = memory
        self.provider = EchoProvider()
        self.orchestrator = compose_application(
            fallback_executor=AIEngine(self.provider), memory=memory
        ).orchestrator

    async def ask(self, text: str, *identity: ConversationId) -> str:
        request = Request(message=Message(content=text, role=MessageRole.USER))
        return (await self.orchestrator.process(request, *identity)).content

    def say(self, text: str, *identity: ConversationId) -> str:
        return asyncio.run(self.ask(text, *identity))

    def stored(self, conversation_id: ConversationId) -> list[tuple[str, str]]:
        entries = asyncio.run(self.memory.provider.get_entries(conversation_id, 100))
        return [(entry.role.value, entry.content) for entry in entries]


def turn(text: str) -> list[tuple[AIProviderMessageRole, str]]:
    return [(USER, text), (ASSISTANT, f"re: {text}")]


def test_first_message_is_sent_alone_and_the_turn_is_recorded(memory):
    conversation = Conversation(memory)

    assert conversation.say("p1", A) == "re: p1"

    assert conversation.provider.received == [[(USER, "p1")]]
    assert conversation.stored(A) == [("user", "p1"), ("assistant", "re: p1")]


def test_next_messages_include_the_previous_turns(memory):
    conversation = Conversation(memory)

    for text in ("p1", "p2", "p3", "p4"):
        conversation.say(text, A)

    assert conversation.provider.received == [
        [(USER, "p1")],
        [*turn("p1"), (USER, "p2")],
        [*turn("p1"), *turn("p2"), (USER, "p3")],
        # O limite mantém os turnos mais recentes.
        [*turn("p2"), *turn("p3"), (USER, "p4")],
    ]
    assert len(conversation.stored(A)) == 8


def test_each_conversation_receives_only_its_own_history(memory):
    conversation = Conversation(memory)

    for text, id_ in (("a1", A), ("b1", B), ("a2", A), ("b2", B)):
        conversation.say(text, id_)

    assert conversation.provider.received[2:] == [
        [*turn("a1"), (USER, "a2")],
        [*turn("b1"), (USER, "b2")],
    ]


def test_simultaneous_conversations_do_not_mix_histories(memory):
    conversation = Conversation(memory)

    async def talk(name: str, id_: ConversationId) -> None:
        for number in range(4):
            await conversation.ask(f"{name}{number}", id_)

    async def run() -> None:
        await asyncio.gather(
            *(talk(name, ConversationId(name)) for name in ("a", "b", "c"))
        )

    asyncio.run(run())

    for name in ("a", "b", "c"):
        own = [r for r in conversation.provider.received if r[-1][1].startswith(name)]
        assert own == [
            [(USER, f"{name}0")],
            [*turn(f"{name}0"), (USER, f"{name}1")],
            [*turn(f"{name}0"), *turn(f"{name}1"), (USER, f"{name}2")],
            [*turn(f"{name}1"), *turn(f"{name}2"), (USER, f"{name}3")],
        ]


def test_execution_without_identity_neither_uses_nor_records_history(memory):
    conversation = Conversation(memory)
    conversation.say("p1", A)

    assert conversation.say("avulsa") == "re: avulsa"
    conversation.say("p2", A)

    assert conversation.provider.received[1:] == [
        [(USER, "avulsa")],
        [*turn("p1"), (USER, "p2")],
    ]


def test_retrieval_failure_falls_back_to_the_current_message(
    memory, monkeypatch, caplog
):
    conversation = Conversation(memory)
    conversation.say("p1", A)

    async def fail(conversation_id, limit):
        raise MemoryProviderError("indisponível")

    with monkeypatch.context() as patch:
        patch.setattr(memory.provider, "get_entries", fail)
        assert conversation.say("p2", A) == "re: p2"

    assert conversation.provider.received[-1] == [(USER, "p2")]
    assert "Memory retrieval failure" in caplog.text
    # Só a leitura falhou: o turno é gravado e a conversa continua depois.
    conversation.say("p3", A)
    assert conversation.provider.received[-1] == [
        *turn("p1"),
        *turn("p2"),
        (USER, "p3"),
    ]


def test_failed_generation_does_not_enter_the_history(memory):
    conversation = Conversation(memory)

    for text in ("p1", "timeout", "p2"):
        conversation.say(text, A)

    assert conversation.provider.received[-1] == [*turn("p1"), (USER, "p2")]


def test_history_survives_a_new_composition(tmp_path):
    path = tmp_path / "memory.db"
    Conversation(sqlite_memory(path, 4)).say("p1", A)

    restarted = Conversation(sqlite_memory(path, 4))
    restarted.say("p2", A)

    assert restarted.provider.received == [[*turn("p1"), (USER, "p2")]]


def test_messages_do_not_reach_the_logs(memory, caplog):
    # DEBUG inclui os registros das bibliotecas usadas pelos providers de memória.
    caplog.set_level(logging.DEBUG)
    conversation = Conversation(memory)

    for text in ("sigilo-1", "sigilo-2", "timeout"):
        conversation.say(text, A)

    assert "sigilo" not in caplog.text
    assert A.value not in caplog.text
