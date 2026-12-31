import asyncio
import inspect
from typing import get_type_hints

import pytest

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider


CONVERSATION_ID = ConversationId("conversa")
ENTRIES = (MemoryEntry(role=MessageRole.USER, content="Olá"),)


class StubMemoryProvider(IMemoryProvider):
    """Satisfaz o contrato sem armazenar; apenas registra as chamadas."""

    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        self.calls.append(("get", conversation_id, limit))
        return ENTRIES

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        self.calls.append(("append", conversation_id, entries))


@pytest.mark.parametrize(
    "method, hints",
    [
        (
            "get_entries",
            {
                "conversation_id": ConversationId,
                "limit": int,
                "return": tuple[MemoryEntry, ...],
            },
        ),
        (
            "append_entries",
            {
                "conversation_id": ConversationId,
                "entries": tuple[MemoryEntry, ...],
                "return": type(None),
            },
        ),
    ],
)
def test_contract_operations_are_asynchronous_and_typed(method, hints):
    operation = getattr(IMemoryProvider, method)
    parameters = list(inspect.signature(operation).parameters.values())[1:]

    assert inspect.iscoroutinefunction(operation)
    assert get_type_hints(operation) == hints
    assert [p.name for p in parameters] == [name for name in hints if name != "return"]
    # Sem valores padrão: não há conversa implícita nem consulta ilimitada.
    assert all(p.default is inspect.Parameter.empty for p in parameters)


@pytest.mark.parametrize("missing", ["get_entries", "append_entries"])
def test_contract_requires_both_operations(missing):
    operations = {
        name: getattr(StubMemoryProvider, name)
        for name in ("get_entries", "append_entries")
        if name != missing
    }
    incomplete = type("IncompleteProvider", (IMemoryProvider,), operations)

    with pytest.raises(TypeError):
        incomplete()


def test_compatible_implementation_can_be_awaited():
    async def scenario(provider: IMemoryProvider) -> tuple[MemoryEntry, ...]:
        assert await provider.append_entries(CONVERSATION_ID, ENTRIES) is None
        return await provider.get_entries(CONVERSATION_ID, limit=10)

    provider = StubMemoryProvider()

    assert asyncio.run(scenario(provider)) == ENTRIES
    assert provider.calls == [
        ("append", CONVERSATION_ID, ENTRIES),
        ("get", CONVERSATION_ID, 10),
    ]


def test_provider_error_preserves_the_original_cause():
    cause = OSError("indisponível")

    # Precisa ser alcançada por tratadores de `Exception`.
    assert issubclass(MemoryProviderError, Exception)

    with pytest.raises(MemoryProviderError) as error:
        raise MemoryProviderError("Memory provider failed") from cause

    assert error.value.__cause__ is cause
