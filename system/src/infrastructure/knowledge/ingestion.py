"""Ingestão de documentos locais como evidências (ADR-030)."""

from dataclasses import dataclass, field
from pathlib import Path

from core.knowledge.knowledge_retriever import KnowledgeEvidence
from infrastructure.knowledge.chunking import split_text, validate_chunking
from infrastructure.knowledge.document_loader import load_documents


@dataclass(frozen=True)
class KnowledgeIngestionConfig:
    """Pasta e limites da ingestão, todos obrigatórios.

    `chunk_size` é o máximo de `len(content)` de cada trecho; `overlap` é o máximo
    de caracteres repetidos entre trechos vizinhos.
    """

    root: Path = field(repr=False)
    chunk_size: int
    overlap: int

    def __post_init__(self) -> None:
        if not isinstance(self.root, Path):
            raise TypeError("Knowledge root must be a Path.")

        # Levantada fora do `except`: a UnicodeEncodeError carrega o caminho.
        if not _is_valid_path(self.root):
            raise ValueError("Knowledge root must be a valid path.")

        validate_chunking(self.chunk_size, self.overlap)


def ingest_documents(config: KnowledgeIngestionConfig) -> tuple[KnowledgeEvidence, ...]:
    """Lê e divide os documentos, ordenados por `document_id` e `position`.

    Não há resultado parcial: falhas conhecidas levantam `KnowledgeIngestionError`.
    """
    return tuple(
        KnowledgeEvidence(
            chunk_id=f"{document.document_id}#{position}",
            document_id=document.document_id,
            title=document.title,
            source=document.source,
            content=content,
            position=position,
        )
        for document in load_documents(config.root)
        for position, content in enumerate(
            split_text(document.content, config.chunk_size, config.overlap)
        )
    )


def _is_valid_path(path: Path) -> bool:
    try:
        return b"\0" not in str(path).encode("utf-8")
    except UnicodeEncodeError:
        return False
