from dataclasses import dataclass

from core.domain.message import MessageRole


@dataclass(frozen=True)
class MemoryEntry:
    """Mensagem textual do histórico de uma conversa (ADR-027).

    `sequence` ordena as entradas de uma mesma conversa. É atribuída pelo
    armazenamento na gravação (ADR-019); antes dela, é `None`.
    """

    role: MessageRole
    content: str
    sequence: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.role, MessageRole):
            raise TypeError("MemoryEntry role must be a MessageRole.")

        if not isinstance(self.content, str):
            raise TypeError("MemoryEntry content must be text.")

        if not self.content.strip():
            raise ValueError("MemoryEntry content cannot be empty.")

        # bool é subclasse de int, mas não representa uma posição.
        if self.sequence is not None and (
            isinstance(self.sequence, bool) or not isinstance(self.sequence, int)
        ):
            raise TypeError("MemoryEntry sequence must be an integer or None.")
