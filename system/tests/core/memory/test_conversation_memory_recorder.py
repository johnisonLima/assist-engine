import ast
import asyncio
from pathlib import Path

import pytest

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import (
    ControlledFailureResult,
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.memory import conversation_memory_recorder
from core.memory.conversation_memory_recorder import ConversationMemoryRecorder
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider
from core.memory.memory_recorder import IMemoryRecorder


class DetailedSuccess(SuccessResult):
    pass


class UnknownResult(Result):
    pass


CONVERSATION = ConversationId("conversa")
REQUEST = Request(
    message=Message(content=" Pergunta\n", role=MessageRole.USER),
    interaction_id="interacao-1",
)


class SpyProvider(IMemoryProvider):
    def __init__(self, failure: BaseException | None = None) -> None:
        self.failure = failure
        self.appended: list[tuple[ConversationId, tuple[MemoryEntry, ...]]] = []

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        raise AssertionError("A gravação não lê o histórico.")

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        self.appended.append((conversation_id, entries))
        await asyncio.sleep(0)
        if self.failure is not None:
            raise self.failure


def record(provider: IMemoryProvider, result: Result) -> None:
    recorder = ConversationMemoryRecorder(provider)
    asyncio.run(recorder.record(CONVERSATION, REQUEST, result))


@pytest.mark.parametrize(
    "variant", [SuccessResult, NegativeResult, NeedsInputResult, DetailedSuccess]
)
def test_dialogue_is_recorded_as_a_single_pair(variant):
    provider = SpyProvider()

    record(provider, variant("Resposta "))

    # Igualdade exata: textos originais, sem sequência nem dados operacionais.
    assert provider.appended == [
        (
            CONVERSATION,
            (
                MemoryEntry(role=MessageRole.USER, content=" Pergunta\n"),
                MemoryEntry(role=MessageRole.ASSISTANT, content="Resposta "),
            ),
        )
    ]


@pytest.mark.parametrize(
    "result",
    [
        ControlledFailureResult("Tente mais tarde.", code="known"),
        # Sem política aprovada para a variante, nada é gravado.
        UnknownResult("Resposta"),
    ],
)
def test_other_results_record_neither_message(result):
    provider = SpyProvider()

    record(provider, result)

    assert provider.appended == []


@pytest.mark.parametrize(
    "failure",
    [MemoryProviderError("x"), RuntimeError("x"), asyncio.CancelledError()],
)
def test_interruptions_are_propagated_without_retry(failure):
    provider = SpyProvider(failure)

    with pytest.raises(type(failure)):
        record(provider, SuccessResult("Resposta"))

    assert len(provider.appended) == 1


def test_recorder_contract_cannot_be_instantiated():
    with pytest.raises(TypeError):
        IMemoryRecorder()


def test_recorder_depends_only_on_memory_contracts_and_domain():
    tree = ast.parse(
        Path(conversation_memory_recorder.__file__).read_text(encoding="utf-8")
    )
    imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}

    assert not any(isinstance(n, ast.Import) for n in ast.walk(tree))
    assert {name for name in imports if not name.startswith("core.domain.")} == {
        "core.memory.memory_provider",
        "core.memory.memory_recorder",
    }
