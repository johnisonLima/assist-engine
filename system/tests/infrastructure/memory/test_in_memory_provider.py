import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from infrastructure.memory import in_memory_provider
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider


CONVERSATION = ConversationId("conversa")
ENTRY = MemoryEntry(role=MessageRole.USER, content="Olá")


def test_append_is_synchronized_between_threads(monkeypatch):
    def slow_replace(entry: MemoryEntry, **changes: object) -> MemoryEntry:
        # Força a troca de thread entre a leitura do histórico e a gravação.
        time.sleep(0.005)
        return replace(entry, **changes)

    monkeypatch.setattr(in_memory_provider, "replace", slow_replace)
    provider = InMemoryMemoryProvider()

    with ThreadPoolExecutor(max_workers=8) as executor:
        for _ in range(8):
            executor.submit(
                asyncio.run, provider.append_entries(CONVERSATION, (ENTRY,))
            )

    entries = asyncio.run(provider.get_entries(CONVERSATION, 100))

    assert [entry.sequence for entry in entries] == list(range(1, 9))
