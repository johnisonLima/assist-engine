from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeEvidence:
    """Trecho de um documento externo recuperado por uma consulta (ADR-028).

    `position` é a posição do trecho no documento, a partir de zero. Todos os
    textos são dados externos não confiáveis.
    """

    chunk_id: str
    document_id: str
    title: str
    source: str
    content: str
    position: int

    def __post_init__(self) -> None:
        for name in ("chunk_id", "document_id", "title", "source", "content"):
            _require_text(f"KnowledgeEvidence {name}", getattr(self, name))

        _require_integer("KnowledgeEvidence position", self.position, minimum=0)


@dataclass(frozen=True)
class KnowledgeRetrievalRequest:
    """Consulta e limites de uma recuperação (ADR-028).

    `limit` é a quantidade máxima de evidências. `max_content_length` é o máximo
    da soma de `len(evidence.content)`; não representa o orçamento do prompt.
    """

    query: str
    limit: int
    max_content_length: int

    def __post_init__(self) -> None:
        _require_text("KnowledgeRetrievalRequest query", self.query)

        # Levantada fora do `except`: a UnicodeEncodeError carrega a consulta
        # completa e não pode ser encadeada como causa ou contexto.
        if not _is_utf8_encodable(self.query):
            raise ValueError(
                "KnowledgeRetrievalRequest query must be encodable as UTF-8."
            )

        _require_integer("KnowledgeRetrievalRequest limit", self.limit, minimum=1)
        _require_integer(
            "KnowledgeRetrievalRequest max_content_length",
            self.max_content_length,
            minimum=1,
        )


@dataclass(frozen=True)
class KnowledgeRetrievalResult:
    """Evidências recuperadas, na ordem definida pelo Retriever (ADR-028).

    Cada `chunk_id` aparece no máximo uma vez.
    Uma tupla vazia não é uma falha: significa que nenhuma evidência pôde ser
    selecionada dentro dos limites da requisição, porque não houve correspondência
    ou porque nenhuma evidência correspondente coube no orçamento.
    """

    evidences: tuple[KnowledgeEvidence, ...]

    def __post_init__(self) -> None:
        # Uma lista recebida não pode permitir mutação posterior do contrato.
        object.__setattr__(self, "evidences", tuple(self.evidences))

        if not all(isinstance(item, KnowledgeEvidence) for item in self.evidences):
            raise TypeError(
                "KnowledgeRetrievalResult evidences must be KnowledgeEvidence."
            )

        if len({item.chunk_id for item in self.evidences}) != len(self.evidences):
            raise ValueError(
                "KnowledgeRetrievalResult evidences must have unique chunk_id."
            )

        documents: dict[str, tuple[str, str]] = {}

        for item in self.evidences:
            origin = (item.title, item.source)

            if documents.setdefault(item.document_id, origin) != origin:
                raise ValueError(
                    "KnowledgeRetrievalResult evidences of the same document must "
                    "have the same title and source."
                )


class IKnowledgeRetriever(ABC):
    """Porta do Core, somente leitura, para recuperar evidências (ADR-028).

    Falhas operacionais conhecidas são expostas como `KnowledgeRetrievalError`.
    """

    @abstractmethod
    async def retrieve(
        self, request: KnowledgeRetrievalRequest
    ) -> KnowledgeRetrievalResult:
        """Retorna as evidências da consulta, dentro dos limites do `request`.

        `evidences` fica vazio quando não há correspondência ou quando nenhuma
        evidência correspondente cabe em `max_content_length`.
        """
        ...


def _require_text(name: str, value: object) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be text.")

    if not value.strip():
        raise ValueError(f"{name} cannot be empty.")


def _require_integer(name: str, value: object, minimum: int) -> None:
    # bool é subclasse de int, mas não representa uma quantidade ou posição.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer.")

    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")


def _is_utf8_encodable(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
