import pytest

from core.pipeline.pipeline_step import PipelineStep


def test_pipeline_step_requires_execute():
    class IncompleteStep(PipelineStep):
        pass

    with pytest.raises(TypeError):
        IncompleteStep()
