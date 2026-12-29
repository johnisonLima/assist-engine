from dataclasses import replace
from threading import Lock

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.memory.memory_provider import IMemoryProvider
from infrastructure.memory.validation import validate_append, validate_read


class InMemoryMemoryProvider(IMemoryProvider):
    """Memória volátil, restrita à instância e ao processo (ADR-027)."""

    def __init__(self) -> None:
        self._histories: dict[ConversationId, tuple[MemoryEntry, ...]] = {}
        # Protege numeração e gravação também entre threads. Nunca é mantido
        # durante um `await`; portanto, não bloqueia o event loop.
        self._lock = Lock()

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        validate_read(conversation_id, limit)

        return self._histories.get(conversation_id, ())[-limit:]

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        validate_append(conversation_id, entries)

        if not entries:
            return

        with self._lock:
            history = self._histories.get(conversation_id, ())
            stored = tuple(
                replace(entry, sequence=sequence)
                for sequence, entry in enumerate(entries, start=len(history) + 1)
            )
            # Substituição única: uma falha anterior não altera o histórico.
            self._histories[conversation_id] = history + stored
