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
from core.domain.result import (
    ControlledFailureResult,
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_recorder import IMemoryRecorder
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep
from core.pipeline.response_builder import ResponseBuilder


CONVERSATION = ConversationId("conversa")


@dataclass(frozen=True)
class NamedContext(Context):
    """Permite distinguir o Context inicial do final sem depender de campos."""

    name: str


class Recorder:
    """Dependências controladas que registram a ordem e os argumentos recebidos."""

    def __init__(self, result: Result | Exception) -> None:
        self.calls: list[tuple[object, ...]] = []
        self.result = result
        self.recording_failure: BaseException | None = None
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

        class StubMemoryRecorder(IMemoryRecorder):
            async def record(
                self, conversation_id: ConversationId, request: Request, result: Result
            ) -> None:
                recorder.calls.append(("record", conversation_id, request, result))
                await asyncio.sleep(0)
                if recorder.recording_failure is not None:
                    raise recorder.recording_failure
                recorder.calls.append(("recorded",))

        self.steps: list[PipelineStep] = [EnrichingStep()]
        self.context_builder = StubContextBuilder()
        self.decision_engine = StubDecisionEngine()
        self.response_builder = RecordingResponseBuilder()
        self.memory_recorder: IMemoryRecorder | None = StubMemoryRecorder()

    def process(self, request: Request, *identity: ConversationId) -> Response:
        orchestrator = Orchestrator(
            context_builder=self.context_builder,
            pipeline=Pipeline(self.steps),
            decision_engine=self.decision_engine,
            response_builder=self.response_builder,
            memory_recorder=self.memory_recorder,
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


@pytest.mark.parametrize(
    "result",
    [
        SuccessResult(content="Resposta"),
        NegativeResult(content="Resposta"),
        NeedsInputResult(content="Resposta"),
        # A política por variante pertence ao Recorder, não ao Orchestrator.
        ControlledFailureResult(content="Resposta", code="known"),
    ],
)
def test_orchestrator_records_every_variant_after_the_response(request_, result):
    recorder = Recorder(result)

    response = recorder.process(request_, CONVERSATION)

    assert response.content == "Resposta"
    assert recorder.calls[0] == ("build_context", CONVERSATION)
    assert recorder.calls[-3:] == [
        ("build_response", result),
        ("record", CONVERSATION, request_, result),
        ("recorded",),
    ]
    assert recorder.calls[-2][2] is request_
    assert recorder.calls[-2][3] is result
    # A identidade não chega às demais etapas como argumento.
    assert not any(CONVERSATION in call for call in recorder.calls[1:-2])


def test_orchestrator_without_recorder_still_answers(request_):
    recorder = Recorder(SuccessResult(content="Resposta"))
    recorder.memory_recorder = None

    assert recorder.process(request_, CONVERSATION).content == "Resposta"


def test_recorder_must_be_explicitly_composed():
    with pytest.raises(TypeError, match="memory_recorder"):
        Orchestrator(
            context_builder=ContextBuilder(),
            pipeline=Pipeline([]),
            decision_engine=None,
            response_builder=ResponseBuilder(),
        )


def test_memory_failure_does_not_discard_the_response(request_, caplog):
    recorder = Recorder(SuccessResult(content="Resposta"))
    failure = MemoryProviderError("detalhe sigiloso")
    failure.__cause__ = OSError("causa sigilosa")
    recorder.recording_failure = failure

    response = recorder.process(request_, ConversationId("conversa-sigilosa"))

    assert response.content == "Resposta"
    # Uma única tentativa: o turno pode já estar gravado.
    assert [call[0] for call in recorder.calls].count("record") == 1
    (record,) = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert record.getMessage() == (
        "Memory recording failure: error=MemoryProviderError cause=OSError"
    )
    assert "sigilos" not in caplog.text
    assert request_.message.content not in caplog.text


@pytest.mark.parametrize("failure", [RuntimeError("x"), asyncio.CancelledError()])
def test_other_recording_interruptions_are_propagated(request_, failure, caplog):
    recorder = Recorder(SuccessResult(content="Resposta"))
    recorder.recording_failure = failure

    with pytest.raises(type(failure)):
        recorder.process(request_, CONVERSATION)

    assert "Memory recording failure" not in caplog.text


def test_cancellation_reaches_the_recording_in_progress(request_):
    recorder = Recorder(SuccessResult(content="Resposta"))
    interrupted = []

    async def run() -> None:
        started = asyncio.Event()

        class WaitingMemoryRecorder(IMemoryRecorder):
            async def record(self, conversation_id, request, result) -> None:
                started.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    interrupted.append(True)
                    raise

        orchestrator = Orchestrator(
            context_builder=recorder.context_builder,
            pipeline=Pipeline(recorder.steps),
            decision_engine=recorder.decision_engine,
            response_builder=recorder.response_builder,
            memory_recorder=WaitingMemoryRecorder(),
        )
        execution = asyncio.create_task(orchestrator.process(request_, CONVERSATION))
        await asyncio.wait_for(started.wait(), 5)
        execution.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(execution, 5)

        # A gravação não prossegue em segundo plano.
        assert interrupted == [True]

    asyncio.run(run())


def test_orchestrator_propagates_unexpected_executor_failure(request_):
    error = RuntimeError("inesperado")
    recorder = Recorder(error)

    with pytest.raises(RuntimeError) as raised:
        recorder.process(request_, CONVERSATION)

    assert raised.value is error
    assert recorder.calls[-1] == ("executed",)


def test_failure_while_building_the_response_records_nothing(request_):
    recorder = Recorder(SuccessResult(content="Resposta"))

    class FailingResponseBuilder(ResponseBuilder):
        def build(self, result: Result) -> Response:
            raise RuntimeError("inesperado")

    recorder.response_builder = FailingResponseBuilder()

    with pytest.raises(RuntimeError):
        recorder.process(request_, CONVERSATION)

    assert recorder.calls[-1] == ("executed",)


def test_orchestrator_propagates_pipeline_failure_without_logging_again(
    request_, caplog
):
    recorder = Recorder(SuccessResult(content="Resposta"))
    recorder.steps = [FailingStep()]

    with pytest.raises(PipelineStepError) as error:
        recorder.process(request_, CONVERSATION)

    assert isinstance(error.value.__cause__, ValueError)
    assert len([r for r in caplog.records if r.levelno >= logging.ERROR]) == 1
    # Sem Context final não há seleção nem execução.
    assert recorder.calls == [("build_context", CONVERSATION)]
