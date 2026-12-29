import asyncio
import logging
from dataclasses import dataclass

import pytest

from core.application.decision_engine import ExecutorSelection, IDecisionEngine
from core.application.executor import Executor
from core.application.orchestrator import Orchestrator
from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.response import Response
from core.domain.result import ControlledFailureResult, Result, SuccessResult
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep
from core.pipeline.response_builder import ResponseBuilder


@dataclass(frozen=True)
class NamedContext(Context):
    """Permite distinguir o Context inicial do final sem depender de campos."""

    name: str


class Recorder:
    """Dependências controladas que registram a ordem e os argumentos recebidos."""

    def __init__(self, result: Result | Exception) -> None:
        self.calls: list[tuple[object, ...]] = []
        self.result = result
        self.initial = NamedContext("inicial")
        self.final = NamedContext("final")
        self.selected = NamedContext("selecionado")
        recorder = self

        class StubContextBuilder(ContextBuilder):
            def build(
                self, conversation_id: ConversationId | None = None
            ) -> Context:
                recorder.calls.append(("build_context", conversation_id))
                return recorder.initial

        class EnrichingStep(PipelineStep):
            async def execute(self, context: Context) -> Context:
                recorder.calls.append(("pipeline", context))
                await asyncio.sleep(0)
                recorder.calls.append(("pipeline_completed",))
                return recorder.final

        class StubExecutor(Executor):
            async def execute(self, request: Request, context: Context) -> Result:
                recorder.calls.append(("execute", request, context))
                await asyncio.sleep(0)
                recorder.calls.append(("executed",))
                if isinstance(recorder.result, Exception):
                    raise recorder.result
                return recorder.result

        class StubDecisionEngine(IDecisionEngine):
            def select_executor(
                self, request: Request, context: Context
            ) -> ExecutorSelection:
                recorder.calls.append(("select", request, context))
                return ExecutorSelection(StubExecutor(), recorder.selected)

        class RecordingResponseBuilder(ResponseBuilder):
            def build(self, result: Result) -> Response:
                recorder.calls.append(("build_response", result))
                return super().build(result)

        self.steps: list[PipelineStep] = [EnrichingStep()]
        self.context_builder = StubContextBuilder()
        self.decision_engine = StubDecisionEngine()
        self.response_builder = RecordingResponseBuilder()

    def process(self, request: Request, *identity: ConversationId) -> Response:
        orchestrator = Orchestrator(
            context_builder=self.context_builder,
            pipeline=Pipeline(self.steps),
            decision_engine=self.decision_engine,
            response_builder=self.response_builder,
        )
        return asyncio.run(orchestrator.process(request, *identity))


class FailingStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        raise ValueError("Something went wrong")


@pytest.fixture
def request_() -> Request:
    return Request(message=Message(content="Olá, Assist!", role=MessageRole.USER))


def test_orchestrator_coordinates_components_in_order(request_):
    result = SuccessResult(content="Resposta")
    recorder = Recorder(result)

    response = recorder.process(request_)

    assert response.content == "Resposta"
    assert recorder.calls == [
        ("build_context", None),
        ("pipeline", recorder.initial),
        ("pipeline_completed",),
        ("select", request_, recorder.final),
        ("execute", request_, recorder.selected),
        ("executed",),
        ("build_response", result),
    ]


def test_orchestrator_forwards_conversation_identity_only_to_context_builder(request_):
    recorder = Recorder(SuccessResult(content="Resposta"))
    conversation_id = ConversationId("conversa")

    recorder.process(request_, conversation_id)

    assert recorder.calls[0] == ("build_context", conversation_id)
    assert not any(conversation_id in call for call in recorder.calls[1:])


def test_orchestrator_does_not_interpret_result_variant(request_):
    recorder = Recorder(ControlledFailureResult(content="Falha", code="known"))

    assert recorder.process(request_).content == "Falha"


def test_orchestrator_propagates_unexpected_executor_failure(request_):
    error = RuntimeError("inesperado")
    recorder = Recorder(error)

    with pytest.raises(RuntimeError) as raised:
        recorder.process(request_)

    assert raised.value is error
    assert recorder.calls[-1] == ("executed",)


def test_orchestrator_propagates_pipeline_failure_without_logging_again(
    request_, caplog
):
    recorder = Recorder(SuccessResult(content="Resposta"))
    recorder.steps = [FailingStep()]

    with pytest.raises(PipelineStepError) as error:
        recorder.process(request_)

    assert isinstance(error.value.__cause__, ValueError)
    assert len([r for r in caplog.records if r.levelno >= logging.ERROR]) == 1
    # Sem Context final não há seleção nem execução.
    assert recorder.calls == [("build_context", None)]
