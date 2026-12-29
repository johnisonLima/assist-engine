import asyncio
import logging

import pytest

from core.domain.context import Context
from core.pipeline.pipeline_step import PipelineStep
from core.pipeline.pipeline import Pipeline
from core.pipeline.exceptions import PipelineStepError


def test_pipeline_executes_steps_in_order():
    execution_order = []

    class First(PipelineStep):
        async def execute(self, context: Context) -> Context:
            execution_order.append("first")
            return context

    class Second(PipelineStep):
        async def execute(self, context: Context) -> Context:
            execution_order.append("second")
            return context

    pipeline = Pipeline([First(), Second()])
    context = Context()

    result = asyncio.run(pipeline.execute(context))

    assert execution_order == ["first", "second"]
    assert result is context


class ReplacingPipelineStep(PipelineStep):
    def __init__(self):
        self.received = None
        self.returned = Context()

    async def execute(self, context: Context) -> Context:
        self.received = context
        return self.returned


def test_pipeline_forwards_the_exact_instance_returned_by_each_step():
    # Contexts vazios são iguais entre si; por isso a verificação é por identidade.
    first = ReplacingPipelineStep()
    second = ReplacingPipelineStep()
    context = Context()

    result = asyncio.run(Pipeline([first, second]).execute(context))

    assert first.received is context
    assert second.received is first.returned
    assert result is second.returned


def test_pipeline_order_is_defined_by_composition():
    first = ReplacingPipelineStep()
    second = ReplacingPipelineStep()
    context = Context()

    result = asyncio.run(Pipeline([second, first]).execute(context))

    assert second.received is context
    assert first.received is second.returned
    assert result is first.returned


def test_pipeline_without_steps_returns_received_context():
    context = Context()

    assert asyncio.run(Pipeline([]).execute(context)) is context


def test_pipeline_is_not_affected_by_changes_to_the_given_list():
    original = ReplacingPipelineStep()
    added_later = ReplacingPipelineStep()
    steps = [original]
    pipeline = Pipeline(steps)

    steps.clear()
    steps.append(added_later)
    context = Context()
    result = asyncio.run(pipeline.execute(context))

    assert original.received is context
    assert added_later.received is None
    assert result is original.returned


class FailingPipelineStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        raise ValueError("Something went wrong")


class PipelineStepAfterFailure(PipelineStep):
    def __init__(self, executed: list[bool]):
        self.executed = executed

    async def execute(self, context: Context) -> Context:
        self.executed.append(True)
        return context


def test_pipeline_raises_pipeline_step_error_when_step_fails():
    pipeline = Pipeline([FailingPipelineStep()])
    context = Context()

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(pipeline.execute(context))

    assert "FailingPipelineStep" in str(error.value)
    assert isinstance(error.value.__cause__, ValueError)


def test_pipeline_stops_execution_after_step_failure():
    executed = []

    pipeline = Pipeline(
        [
            FailingPipelineStep(),
            PipelineStepAfterFailure(executed),
        ]
    )

    context = Context()

    with pytest.raises(PipelineStepError):
        asyncio.run(pipeline.execute(context))

    assert executed == []


class InvalidReturnPipelineStep(PipelineStep):
    def __init__(self, returned: object):
        self.returned = returned

    async def execute(self, context: Context) -> Context:
        return self.returned


@pytest.mark.parametrize("returned", [None, "context", object(), Context])
def test_pipeline_rejects_step_that_does_not_return_context(returned, caplog):
    executed = []
    pipeline = Pipeline(
        [
            InvalidReturnPipelineStep(returned),
            PipelineStepAfterFailure(executed),
        ]
    )

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(pipeline.execute(Context()))

    assert "InvalidReturnPipelineStep" in str(error.value)
    assert isinstance(error.value.__cause__, TypeError)
    assert executed == []

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]

    assert len(errors) == 1
    assert "InvalidReturnPipelineStep" in errors[0].getMessage()

# python -m pytest
