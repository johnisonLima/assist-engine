from abc import ABC, abstractmethod

from core.application.executor import Executor
from core.domain.context import Context
from core.domain.request import Request


class IDecisionEngine(ABC):
    """Contrato síncrono de seleção de Executor (ADR-026)."""

    @abstractmethod
    def select_executor(self, request: Request, context: Context) -> Executor:
        ...
