from core.application.decision_engine import IDecisionEngine
from core.domain.conversation import ConversationId
from core.domain.request import Request
from core.domain.response import Response
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.response_builder import ResponseBuilder


class Orchestrator:
    def __init__(
        self,
        context_builder: ContextBuilder,
        pipeline: Pipeline,
        decision_engine: IDecisionEngine,
        response_builder: ResponseBuilder,
    ) -> None:
        self._context_builder = context_builder
        self._pipeline = pipeline
        self._decision_engine = decision_engine
        self._response_builder = response_builder

    async def process(
        self, request: Request, conversation_id: ConversationId | None = None
    ) -> Response:
        initial_context = self._context_builder.build(conversation_id)
        context = await self._pipeline.execute(initial_context)

        selection = self._decision_engine.select_executor(request, context)
        result = await selection.executor.execute(request, selection.context)

        return self._response_builder.build(result)
