from core.application.executor import Executor
from core.domain.context import Context
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, Result


class AmbiguousIntentExecutor(Executor):
    """Executor terminal para múltiplas intenções reconhecidas (ADR-018)."""

    async def execute(self, request: Request, context: Context) -> Result:
        return ControlledFailureResult(
            content=(
                "Não foi possível identificar com clareza o que você deseja. "
                "Reformule a solicitação."
            ),
            code="decision.ambiguous_intent",
        )
