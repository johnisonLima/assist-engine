"""Validação de argumentos comum aos Memory Providers."""

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.memory.exceptions import MemoryProviderError


def validate_read(conversation_id: object, limit: object) -> None:
    _validate_conversation_id(conversation_id)

    # bool é subclasse de int, mas não representa uma quantidade.
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise TypeError("Memory limit must be an integer.")

    if limit < 1:
        raise ValueError("Memory limit must be at least 1.")


def validate_append(conversation_id: object, entries: object) -> None:
    _validate_conversation_id(conversation_id)

    if not isinstance(entries, tuple) or not all(
        isinstance(entry, MemoryEntry) for entry in entries
    ):
        raise TypeError("Memory entries must be a tuple of MemoryEntry.")

    for entry in entries:
        _require_storable(entry.content)


def _validate_conversation_id(conversation_id: object) -> None:
    if not isinstance(conversation_id, ConversationId):
        raise TypeError("Memory conversation_id must be a ConversationId.")

    _require_storable(conversation_id.value)


def _require_storable(text: str) -> None:
    # Levantada fora do `except`: a UnicodeEncodeError carrega o texto completo e
    # não pode ser encadeada como causa ou contexto.
    if not _is_utf8_encodable(text):
        raise MemoryProviderError("Memory text cannot be stored as UTF-8.")


def _is_utf8_encodable(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
