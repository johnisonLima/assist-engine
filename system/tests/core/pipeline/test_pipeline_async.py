"""Execução assíncrona e estritamente sequencial do Pipeline (ADR-024)."""

import asyncio
import inspect
import logging
from dataclasses import FrozenInstanceError, dataclass

import pytest

from core.domain.context import Context
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep


# Limita esperas que nunca terminam; não interrompe um event loop bloqueado.
TIMEOUT = 5


@dataclass(frozen=True)
class TracedContext(Context):
    """Context de teste; não representa campos aprovados do domínio."""

    trace: tuple[str, ...] = ()


class SuspendingStep(PipelineStep):
    """Cede o controle ao event loop antes de devolver um novo Context."""

    def __init__(self, name: str, events: list[str], suspensions: int = 1) -> None:
        self.name = name
        self.events = events
        self.suspensions = suspensions

    async def execute(self, context: Context) -> Context:
        self.events.append(f"{self.name}:start")
        for _ in range(self.suspensions):
            await asyncio.sleep(0)
        self.events.append(f"{self.name}:end")
        return TracedContext(trace=(*context.trace, self.name))


class FailingAfterSuspensionStep(PipelineStep):
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def execute(self, context: Context) -> Context:
        await asyncio.sleep(0)
        raise self.error


@pytest.mark.parametrize("contract", [PipelineStep, Pipeline])
def test_execute_contract_is_asynchronous(contract):
    assert inspect.iscoroutinefunction(contract.execute)


def test_step_starts_only_after_the_previous_one_finishes():
    events = []
    # A primeira etapa é a mais lenta: em paralelo, terminaria por último.
    pipeline = Pipeline(
        [
            SuspendingStep("a", events, suspensions=5),
            SuspendingStep("b", events, suspensions=2),
            SuspendingStep("c", events, suspensions=0),
        ]
    )

    result = asyncio.run(pipeline.execute(TracedContext()))

    assert events == ["a:start", "a:end", "b:start", "b:end", "c:start", "c:end"]
    assert result == TracedContext(trace=("a", "b", "c"))


def test_waiting_step_does_not_block_the_event_loop():
    async def scenario() -> tuple[Context, Context]:
        released = asyncio.Event()
        context = Context()

        class WaitingStep(PipelineStep):
            async def execute(self, context: Context) -> Context:
                await released.wait()
                return context

        async def release() -> None:
            released.set()

        # A etapa só termina se outra tarefa puder executar enquanto ela aguarda.
        result, _ = await asyncio.wait_for(
            asyncio.gather(Pipeline([WaitingStep()]).execute(context), release()),
            TIMEOUT,
        )
        return context, result

    context, result = asyncio.run(scenario())

    assert result is context


def test_simultaneous_executions_do_not_share_context():
    async def scenario() -> list[Context]:
        pipeline = Pipeline(
            [SuspendingStep("a", [], suspensions=3), SuspendingStep("b", [])]
        )
        return await asyncio.gather(
            pipeline.execute(TracedContext(trace=("first",))),
            pipeline.execute(TracedContext(trace=("second",))),
        )

    assert asyncio.run(scenario()) == [
        TracedContext(trace=("first", "a", "b")),
        TracedContext(trace=("second", "a", "b")),
    ]


def test_synchronous_step_is_rejected():
    events = []

    class SynchronousStep(PipelineStep):
        def execute(self, context: Context) -> Context:
            return context

    pipeline = Pipeline([SynchronousStep(), SuspendingStep("after", events)])

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(pipeline.execute(TracedContext()))

    assert "SynchronousStep" in str(error.value)
    assert isinstance(error.value.__cause__, TypeError)
    assert events == []


def test_failure_after_suspension_stops_execution_and_preserves_cause():
    events = []
    failure = ValueError("Something went wrong")
    initial = TracedContext()
    pipeline = Pipeline(
        [
            SuspendingStep("before", events),
            FailingAfterSuspensionStep(failure),
            SuspendingStep("after", events),
        ]
    )

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(pipeline.execute(initial))

    assert error.value.__cause__ is failure
    assert events == ["before:start", "before:end"]
    assert initial == TracedContext()


def test_failed_execution_leaves_no_state_for_the_next_one():
    class FailingOnceStep(PipelineStep):
        failed = False

        async def execute(self, context: Context) -> Context:
            if not self.failed:
                self.failed = True
                raise ValueError("Something went wrong")
            return context

    pipeline = Pipeline([SuspendingStep("a", []), FailingOnceStep()])

    with pytest.raises(PipelineStepError):
        asyncio.run(pipeline.execute(TracedContext()))

    # O Context produzido antes da falha não é reaproveitado.
    result = asyncio.run(pipeline.execute(TracedContext()))
    assert result == TracedContext(trace=("a",))


def test_step_cannot_modify_the_received_context():
    class MutatingStep(PipelineStep):
        async def execute(self, context: Context) -> Context:
            context.trace = ("modified",)
            return context

    context = TracedContext()

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(Pipeline([MutatingStep()]).execute(context))

    assert isinstance(error.value.__cause__, FrozenInstanceError)
    assert context == TracedContext()


def test_cancellation_is_not_converted_into_step_failure(caplog):
    events = []

    async def scenario() -> None:
        started = asyncio.Event()

        class NeverEndingStep(PipelineStep):
            async def execute(self, context: Context) -> Context:
                started.set()
                await asyncio.Event().wait()
                return context

        execution = asyncio.create_task(
            Pipeline([NeverEndingStep(), SuspendingStep("after", events)]).execute(
                TracedContext()
            )
        )
        await asyncio.wait_for(started.wait(), TIMEOUT)
        execution.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(execution, TIMEOUT)

    asyncio.run(scenario())

    assert events == []
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
