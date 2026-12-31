import asyncio
import logging

import pytest

from core.domain.context import Context
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.logging import logger
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep


class FailingStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        raise ValueError("Something went wrong")


def test_pipeline_logs_start_steps_and_completion(caplog):
    records_before_step = []

    class ObservingStep(PipelineStep):
        async def execute(self, context: Context) -> Context:
            records_before_step.extend(caplog.records)
            return context

    with caplog.at_level(logging.INFO, logger=logger.name):
        asyncio.run(Pipeline([ObservingStep()]).execute(Context()))

    # Início do Pipeline e do Step antes da execução; conclusão depois dela.
    pipeline_started, step_started = records_before_step
    assert "ObservingStep" not in pipeline_started.getMessage()
    assert "ObservingStep" in step_started.getMessage()
    assert len(caplog.records) == len(records_before_step) + 1
    assert all(record.levelno == logging.INFO for record in caplog.records)


def test_pipeline_logs_failure_once_with_original_exception(caplog):
    with caplog.at_level(logging.INFO, logger=logger.name):
        with pytest.raises(PipelineStepError):
            asyncio.run(Pipeline([FailingStep()]).execute(Context()))

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]

    assert len(errors) == 1
    assert "FailingStep" in errors[0].getMessage()
    assert errors[0].exc_info[0] is ValueError
    # Nada é registrado após a falha: não há evento de conclusão.
    assert caplog.records[-1] is errors[0]


def test_logging_failure_does_not_mask_step_exception():
    class BrokenHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            raise RuntimeError("Logging unavailable")

    handler = BrokenHandler(level=logging.ERROR)
    logger.addHandler(handler)

    try:
        with pytest.raises(PipelineStepError) as error:
            asyncio.run(Pipeline([FailingStep()]).execute(Context()))
    finally:
        logger.removeHandler(handler)

    assert isinstance(error.value.__cause__, ValueError)
