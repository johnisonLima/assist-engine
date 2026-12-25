from abc import ABC, abstractmethod

from core.domain.context import Context
from core.domain.request import Request
from core.domain.result import Result


class Executor(ABC):
    """Estratégia de execução selecionada pelo Decision Engine (ADR-024)."""

    @abstractmethod
    async def execute(self, request: Request, context: Context) -> Result:
        ...
