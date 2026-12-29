from collections.abc import Sequence
from contextlib import suppress

from core.domain.context import Context
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline_step import PipelineStep
from core.pipeline.logging import logger


class Pipeline:
    """Aguarda cada etapa, em sequência estrita, antes da próxima (ADR-024)."""

    def __init__(self, steps: Sequence[PipelineStep]):
        self._steps = tuple(steps)

    async def execute(self, context: Context) -> Context:
        current_context = context

        logger.info("Pipeline started")

        for step in self._steps:
            logger.info(
                "Executing PipelineStep: %s",
                step.__class__.__name__,
            )

            try:
                returned_context = await step.execute(current_context)

                if not isinstance(returned_context, Context):
                    raise TypeError(
                        "PipelineStep must return a Context, got "
                        f"{type(returned_context).__name__}"
                    )

                current_context = returned_context
            except Exception as exc:
                # Uma falha de logging não pode mascarar a exceção original.
                with suppress(Exception):
                    logger.exception(
                        "PipelineStep failed: %s",
                        step.__class__.__name__,
                    )

                raise PipelineStepError(
                    f"PipelineStep '{step.__class__.__name__}' failed"
                ) from exc

        logger.info("Pipeline completed")

        return current_context
