"""Índice textual em memória das evidências ingeridas (ADRs 030 e 033)."""

import logging
from collections import Counter
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from types import MappingProxyType

from core.knowledge.knowledge_retriever import (
    KnowledgeEvidence,
    KnowledgeRetrievalResult,
)
from infrastructure.knowledge.text_terms import extract_terms


logger = logging.getLogger("assist_engine.knowledge")


@dataclass(frozen=True)
class KnowledgeIndex:
    """Índice invertido, imutável e seguro para leitura concorrente.

    A construção falha sem evidências ou com evidências inconsistentes. Evidências
    sem termos pesquisáveis são válidas, mas nunca são encontradas.
    """

    evidences: tuple[KnowledgeEvidence, ...] = field(repr=False)
    # Para cada termo, pares (posição em `evidences`, ocorrências).
    _postings: Mapping[str, tuple[tuple[int, int], ...]] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        # O contrato do Core já rejeita tipos inválidos, chunk_id repetido e origem
        # divergente. Sem isso, a falha só apareceria em alguma consulta.
        evidences = KnowledgeRetrievalResult(self.evidences).evidences

        if not evidences:
            raise ValueError("KnowledgeIndex must have at least one evidence.")

        # Identidade canônica da ADR-030, que o contrato do Core não verifica.
        if any(
            item.chunk_id != f"{item.document_id}#{item.position}"
            for item in evidences
        ):
            raise ValueError(
                "KnowledgeIndex evidences must have the chunk_id derived from "
                "document_id and position."
            )

        # Nesta ordem, a posição na tupla já é o desempate da ADR-030.
        evidences = tuple(
            sorted(
                evidences,
                key=lambda item: (item.document_id, item.position, item.chunk_id),
            )
        )
        postings: dict[str, list[tuple[int, int]]] = {}

        for number, evidence in enumerate(evidences):
            for term, count in Counter(extract_terms(evidence.content)).items():
                postings.setdefault(term, []).append((number, count))

        object.__setattr__(self, "evidences", evidences)
        object.__setattr__(
            self,
            "_postings",
            MappingProxyType({term: tuple(items) for term, items in postings.items()}),
        )

        # Somente quantidades (ADR-032). Falha de logging não interrompe a execução.
        with suppress(Exception):
            logger.info(
                "Knowledge index built: chunks=%d terms=%d",
                len(evidences),
                len(postings),
            )

    def search(self, query: str) -> tuple[KnowledgeEvidence, ...]:
        """Retorna todas as evidências correspondentes, da mais à menos relevante."""
        terms = set(extract_terms(query))
        # Termos ausentes da base também contam para o mínimo exigido.
        required = min(2, len(terms))
        distinct: Counter[int] = Counter()
        occurrences: Counter[int] = Counter()

        for term in terms:
            for number, count in self._postings.get(term, ()):
                distinct[number] += 1
                occurrences[number] += count

        matches = [number for number, found in distinct.items() if found >= required]
        matches.sort(
            key=lambda number: (-distinct[number], -occurrences[number], number)
        )

        return tuple(self.evidences[number] for number in matches)
