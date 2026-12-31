"""Recuperação de evidências sobre o índice em memória (ADRs 028 e 030)."""

import logging
from contextlib import suppress

from core.knowledge.knowledge_retriever import (
    IKnowledgeRetriever,
    KnowledgeEvidence,
    KnowledgeRetrievalRequest,
    KnowledgeRetrievalResult,
)
from infrastructure.knowledge.knowledge_index import KnowledgeIndex


logger = logging.getLogger("assist_engine.knowledge")


class InMemoryKnowledgeRetriever(IKnowledgeRetriever):
    """Busca textual sobre um `KnowledgeIndex` já construído.

    A leitura em memória não tem falha operacional conhecida; por isso, nada aqui
    levanta `KnowledgeRetrievalError`. Exceções inesperadas se propagam.
    """

    def __init__(self, index: KnowledgeIndex) -> None:
        self._index = index

    async def retrieve(
        self, request: KnowledgeRetrievalRequest
    ) -> KnowledgeRetrievalResult:
        matches = self._index.search(request.query)
        selected = _select(matches, request.limit, request.max_content_length)

        if matches and not selected:
            # Somente quantidades e orçamento (ADR-032). Falha de logging não
            # interrompe a execução.
            with suppress(Exception):
                logger.warning(
                    "Knowledge matches exceed the content budget: "
                    "matches=%d max_content_length=%d",
                    len(matches),
                    request.max_content_length,
                )

        return KnowledgeRetrievalResult(selected)


def _select(
    matches: tuple[KnowledgeEvidence, ...], limit: int, max_content_length: int
) -> tuple[KnowledgeEvidence, ...]:
    selected: list[KnowledgeEvidence] = []
    remaining = max_content_length

    for evidence in matches:
        if len(selected) == limit:
            break

        # A que não cabe é ignorada inteira; uma seguinte, menor, ainda pode caber.
        if len(evidence.content) <= remaining:
            selected.append(evidence)
            remaining -= len(evidence.content)

    return tuple(selected)
