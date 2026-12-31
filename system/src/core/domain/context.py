from dataclasses import dataclass, field

from core.domain.capability import CapabilityIntent
from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry


@dataclass(frozen=True)
class Context:
    """Contexto imutável de uma execução (ADR-012).

    `conversation_id` e `memory_entries` são dados transitórios da execução; o
    histórico persistente pertence ao Memory Provider (ADR-027).
    """

    # Somente nomeados: preservam subclasses que declaram campos obrigatórios.
    capability_intent: CapabilityIntent[object] | None = field(
        default=None, kw_only=True
    )
    conversation_id: ConversationId | None = field(default=None, kw_only=True)
    memory_entries: tuple[MemoryEntry, ...] = field(default=(), kw_only=True)

    def __post_init__(self) -> None:
        # Uma lista recebida não pode permitir mutação posterior do Context.
        object.__setattr__(self, "memory_entries", tuple(self.memory_entries))
