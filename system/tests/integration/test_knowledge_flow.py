"""Ingestão de arquivos reais, índice e recuperação pela porta do Core."""

import asyncio
import sys

import pytest

from core.knowledge.knowledge_retriever import (
    IKnowledgeRetriever,
    KnowledgeRetrievalRequest,
)
from infrastructure.knowledge.in_memory_retriever import InMemoryKnowledgeRetriever
from infrastructure.knowledge.ingestion import (
    KnowledgeIngestionConfig,
    ingest_documents,
)
from infrastructure.knowledge.knowledge_index import KnowledgeIndex


CHUNK_SIZE = 80


@pytest.fixture
def retriever(tmp_path) -> IKnowledgeRetriever:
    if sys.platform != "linux":
        pytest.skip("a abertura segura da ingestão é suportada somente em Linux")

    (tmp_path / "rh").mkdir()
    (tmp_path / "rh" / "ferias.md").write_text(
        "# Férias\n\nAs férias anuais são de 30 dias corridos.\n\n"
        "O pedido de férias deve ser feito com 60 dias de antecedência ao gestor.\n",
        encoding="utf-8",
    )
    (tmp_path / "reembolso.txt").write_text(
        "O prazo de reembolso é de 10 dias úteis após a aprovação da compra.\n",
        encoding="utf-8",
    )
    config = KnowledgeIngestionConfig(tmp_path, chunk_size=CHUNK_SIZE, overlap=20)

    return InMemoryKnowledgeRetriever(KnowledgeIndex(ingest_documents(config)))


def retrieve(retriever, query, limit=5, max_content_length=1000):
    request = KnowledgeRetrievalRequest(query, limit, max_content_length)
    return asyncio.run(retriever.retrieve(request)).evidences


def test_question_retrieves_the_right_document(retriever):
    (evidence,) = retrieve(retriever, "Qual é o PRAZO de reembolso?")

    assert evidence.chunk_id == "reembolso.txt#0"
    assert evidence.title == "reembolso"
    assert evidence.source == "reembolso.txt"
    assert "10 dias úteis" in evidence.content


def test_accents_do_not_matter_and_origin_is_kept(retriever):
    evidences = retrieve(retriever, "quantos dias de antecedencia")

    assert evidences[0].document_id == "rh/ferias.md"
    assert "antecedência" in evidences[0].content


def test_greeting_and_unknown_subject_have_no_evidence(retriever):
    assert retrieve(retriever, "Bom dia") == ()
    assert retrieve(retriever, "Como funciona o estacionamento?") == ()


@pytest.mark.parametrize("query", ["ferias", "reembolso", "dias"])
def test_a_match_always_fits_a_budget_of_one_chunk(retriever, query):
    # Relação entre os limites que a composição deverá garantir (ADR-030).
    assert retrieve(retriever, query, max_content_length=CHUNK_SIZE)
