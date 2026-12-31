from dataclasses import replace

from core.domain.context import Context
from core.memory.exceptions import MemoryProviderError
from core.memory.logging import log_provider_failure
from core.memory.memory_provider import IMemoryProvider
from core.pipeline.pipeline_step import PipelineStep


class MemoryRetrievalStep(PipelineStep):
    """Enriquece o Context com o histórico recente da conversa (ADR-019, ADR-027).

    `limit` é a quantidade máxima de entradas recuperadas. É definido na composição
    e não possui valor padrão.
    """

    def __init__(self, provider: IMemoryProvider, limit: int) -> None:
        # bool é subclasse de int, mas não representa uma quantidade.
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("MemoryRetrievalStep limit must be an integer.")

        if limit < 1:
            raise ValueError("MemoryRetrievalStep limit must be at least 1.")

        self._provider = provider
        self._limit = limit

    async def execute(self, context: Context) -> Context:
        if context.conversation_id is None:
            return context

        try:
            entries = await self._provider.get_entries(
                context.conversation_id, self._limit
            )
        except MemoryProviderError as exc:
            log_provider_failure("retrieval", exc)
            # Degradação graciosa: a execução prossegue sem histórico.
            entries = ()

        return replace(context, memory_entries=entries)
