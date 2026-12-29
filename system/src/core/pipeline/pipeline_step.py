from abc import ABC, abstractmethod

from core.domain.context import Context


class PipelineStep(ABC):
    """Etapa técnica assíncrona do Pipeline (ADR-008, ADR-024)."""

    @abstractmethod
    async def execute(self, context: Context) -> Context:
        ...
