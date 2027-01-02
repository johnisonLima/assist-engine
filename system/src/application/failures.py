from core.pipeline.exceptions import PipelineStepError


def has_primary_record(exc: Exception) -> bool:
    """Informa se a falha já foi registrada por quem a tratou.

    O registro do Pipeline é o principal da falha de uma etapa, e a fronteira externa
    não o repete (Core Execution Contracts).
    """
    return isinstance(exc, PipelineStepError)
