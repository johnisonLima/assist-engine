from abc import ABC, abstractmethod

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry


class IMemoryProvider(ABC):
    """Porta do Core para a memória conversacional (ADR-005 e ADR-027).

    Falhas conhecidas do armazenamento são expostas como `MemoryProviderError`.
    Argumentos inválidos não são falhas do armazenamento: levantam `TypeError` ou
    `ValueError`. Texto sem representação em UTF-8 é uma falha do armazenamento.
    """

    @abstractmethod
    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        """Retorna, no máximo, as `limit` entradas mais recentes da conversa.

        O resultado segue a ordem cronológica crescente: da mais antiga para a
        mais recente dentro do recorte, com `sequence` atribuída. `limit` é
        positivo e sempre explícito; não há consulta ilimitada. Zero e valores
        negativos levantam `ValueError`.

        Uma conversa sem histórico resulta em uma tupla vazia.
        """
        ...

    @abstractmethod
    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        """Acrescenta as entradas à conversa, na ordem recebida.

        A operação é atômica: todas as entradas são gravadas ou nenhuma é.
        Uma tupla vazia não tem efeito.

        A sequência é responsabilidade do provider: cada entrada recebe uma nova,
        crescente na conversa, e o `sequence` recebido é ignorado. Regravar uma
        entrada lida anteriormente acrescenta outra entrada.
        """
        ...
