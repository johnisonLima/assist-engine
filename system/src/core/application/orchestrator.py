from core.application.decision_engine import IDecisionEngine
from core.domain.conversation import ConversationId
from core.domain.request import Request
from core.domain.response import Response
from core.memory.exceptions import MemoryProviderError
from core.memory.logging import log_provider_failure
from core.memory.memory_recorder import IMemoryRecorder
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.response_builder import ResponseBuilder


class Orchestrator:
    """Coordena a execução por contratos (ADR-022).

    `memory_recorder` é sempre informado pela composição: `None` indica que a
    memória conversacional está desabilitada.
    """

    def __init__(
        self,
        context_builder: ContextBuilder,
        pipeline: Pipeline,
        decision_engine: IDecisionEngine,
        response_builder: ResponseBuilder,
        memory_recorder: IMemoryRecorder | None,
    ) -> None:
        self._context_builder = context_builder
        self._pipeline = pipeline
        self._decision_engine = decision_engine
        self._response_builder = response_builder
        self._memory_recorder = memory_recorder

    async def process(
        self, request: Request, conversation_id: ConversationId | None = None
    ) -> Response:
        initial_context = self._context_builder.build(conversation_id)
        context = await self._pipeline.execute(initial_context)

        selection = self._decision_engine.select_executor(request, context)
        result = await selection.executor.execute(request, selection.context)

        response = self._response_builder.build(result)

        if self._memory_recorder is not None and conversation_id is not None:
            try:
                await self._memory_recorder.record(conversation_id, request, result)
            except MemoryProviderError as exc:
                # A Response já existe e é entregue. Não há nova tentativa: o turno
                # pode já estar gravado.
                log_provider_failure("recording", exc)

        return response
