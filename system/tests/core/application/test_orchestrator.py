import logging

import pytest

from core.application.orchestrator import Orchestrator
from core.domain.context import Context
from core.domain.message import Message, MessageRole
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep


class StubContextBuilder(ContextBuilder):
    def __init__(self, context: Context) -> None:
        self.context = context

    def build(self) -> Context:
        return self.context


class RecordingStep(PipelineStep):
    def __init__(self) -> None:
        self.received: list[Context] = []

    def execute(self, context: Context) -> Context:
        self.received.append(context)
        return context


class FailingStep(PipelineStep):
    def execute(self, context: Context) -> Context:
        raise ValueError("Something went wrong")


@pytest.fixture
def message() -> Message:
    return Message(content="Olá, Assist!", role=MessageRole.USER)


def test_orchestrator_processes_message(message):
    orchestrator = Orchestrator(ContextBuilder(), Pipeline([]))

    response = orchestrator.process(message)

    assert response.content == "Mensagem recebida: Olá, Assist!"


def test_orchestrator_runs_pipeline_on_built_context(message):
    context = Context()
    step = RecordingStep()
    orchestrator = Orchestrator(StubContextBuilder(context), Pipeline([step]))

    orchestrator.process(message)

    assert len(step.received) == 1
    assert step.received[0] is context


def test_orchestrator_propagates_pipeline_failure_without_logging_again(
    message, caplog
):
    orchestrator = Orchestrator(ContextBuilder(), Pipeline([FailingStep()]))

    with pytest.raises(PipelineStepError) as error:
        orchestrator.process(message)

    assert isinstance(error.value.__cause__, ValueError)
    assert len([r for r in caplog.records if r.levelno >= logging.ERROR]) == 1
