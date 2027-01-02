import asyncio

import pytest

from application.failures import has_primary_record
from core.domain.context import Context
from core.pipeline.exceptions import PipelineError, PipelineStepError
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep


class FailingStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        raise RuntimeError("falha")


def test_failure_recorded_by_the_pipeline_is_recognized(caplog):
    with pytest.raises(PipelineStepError) as caught:
        asyncio.run(Pipeline([FailingStep()]).execute(Context()))

    assert has_primary_record(caught.value)
    # O reconhecimento só é correto enquanto o Pipeline de fato registrar a falha.
    errors = [record for record in caplog.records if record.levelname == "ERROR"]
    assert [record.name for record in errors] == ["assist_engine.pipeline"]


@pytest.mark.parametrize("error", [RuntimeError("falha"), PipelineError("falha")])
def test_other_failures_have_no_primary_record(error):
    assert not has_primary_record(error)
