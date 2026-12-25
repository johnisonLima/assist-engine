from core.domain.message import Message
from core.domain.response import Response
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline


class Orchestrator:
    def __init__(
        self,
        context_builder: ContextBuilder,
        pipeline: Pipeline,
    ) -> None:
        self._context_builder = context_builder
        self._pipeline = pipeline

    def process(self, message: Message) -> Response:
        initial_context = self._context_builder.build()
        self._pipeline.execute(initial_context)

        # O Context final será entregue ao Executor, que produzirá o Result
        # consumido pelo ResponseBuilder (ADR-023). Enquanto não houver
        # Executor, a confirmação da Sprint 1 é preservada.
        return Response(
            content=f"Mensagem recebida: {message.content}"
        )
