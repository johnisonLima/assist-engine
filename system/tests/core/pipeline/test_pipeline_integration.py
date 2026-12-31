import asyncio
from dataclasses import dataclass

from core.domain.context import Context
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep


@dataclass(frozen=True)
class EnrichedContext(Context):
    """Context de teste; não representa campos aprovados do domínio."""

    value: str


class EnrichingStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        return EnrichedContext(value="enriched")


class PassThroughStep(PipelineStep):
    async def execute(self, context: Context) -> Context:
        return context


def test_built_context_flows_through_pipeline():
    initial_context = ContextBuilder().build()

    pipeline = Pipeline([PassThroughStep(), EnrichingStep(), PassThroughStep()])

    final_context = asyncio.run(pipeline.execute(initial_context))

    assert final_context == EnrichedContext(value="enriched")
    assert initial_context == Context()
