import logging
from contextlib import suppress

from core.memory.exceptions import MemoryProviderError


logger = logging.getLogger("assist_engine.memory")


def log_provider_failure(operation: str, exc: MemoryProviderError) -> None:
    # Somente tipos: as mensagens das exceções e a identidade da conversa podem
    # conter dados pessoais. Falha de logging não interrompe a execução.
    with suppress(Exception):
        logger.error(
            "Memory %s failure: error=%s cause=%s",
            operation,
            type(exc).__name__,
            type(exc.__cause__).__name__ if exc.__cause__ else None,
        )
