import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

import pytest

from core.knowledge.exceptions import KnowledgeRetrievalError
from core.knowledge.knowledge_retriever import (
    IKnowledgeRetriever,
    KnowledgeEvidence,
    KnowledgeRetrievalRequest,
    KnowledgeRetrievalResult,
)
from infrastructure.knowledge import in_memory_retriever
from infrastructure.knowledge.in_memory_retriever import InMemoryKnowledgeRetriever
from infrastructure.knowledge.knowledge_index import KnowledgeIndex


def retriever(*contents: str) -> InMemoryKnowledgeRetriever:
    return InMemoryKnowledgeRetriever(
        KnowledgeIndex(
            tuple(
                KnowledgeEvidence(
                    chunk_id=f"SEGREDO.md#{position}",
                    document_id="SEGREDO.md",
                    title="SEGREDO",
                    source="SEGREDO.md",
                    content=content,
                    position=position,
                )
                for position, content in enumerate(contents)
            )
        )
    )


def retrieve(
    source: IKnowledgeRetriever, query: str, limit: int = 10, budget: int = 1000
) -> list[str]:
    result = asyncio.run(
        source.retrieve(KnowledgeRetrievalRequest(query, limit, budget))
    )
    assert isinstance(result, KnowledgeRetrievalResult)
    return [item.content for item in result.evidences]


def test_implements_the_core_port():
    assert isinstance(retriever("alfa"), IKnowledgeRetriever)


def test_returns_the_matches_by_relevance():
    source = retriever("alfa beta", "alfa", "alfa beta gama", "beta beta alfa")

    assert retrieve(source, "alfa beta gama") == [
        "alfa beta gama",
        "beta beta alfa",
        "alfa beta",
    ]


@pytest.mark.parametrize("limit", [1, 2, 3, 4])
def test_limit_keeps_the_most_relevant(limit):
    source = retriever("alfa", "alfa alfa", "alfa alfa alfa")

    assert retrieve(source, "alfa", limit) == [
        "alfa alfa alfa",
        "alfa alfa",
        "alfa",
    ][:limit]


@pytest.mark.parametrize(
    ("budget", "expected"),
    [
        # Em ordem de relevância, os conteúdos têm 14, 9 e 4 caracteres.
        (27, ["alfa alfa alfa", "alfa alfa", "alfa"]),
        (26, ["alfa alfa alfa", "alfa alfa"]),
        (22, ["alfa alfa alfa", "alfa"]),
        (18, ["alfa alfa alfa", "alfa"]),
        (17, ["alfa alfa alfa"]),
        (13, ["alfa alfa", "alfa"]),
        (4, ["alfa"]),
        (3, []),
    ],
)
def test_budget_skips_what_does_not_fit_and_continues(budget, expected):
    source = retriever("alfa", "alfa alfa", "alfa alfa alfa")

    assert retrieve(source, "alfa", budget=budget) == expected


def test_skipped_evidences_do_not_count_for_the_limit():
    source = retriever("alfa", "alfa alfa", "alfa alfa alfa")

    assert retrieve(source, "alfa", limit=1, budget=5) == ["alfa"]


def test_budget_counts_characters_not_bytes():
    assert retrieve(retriever("ação 🙂"), "ação", budget=6) == ["ação 🙂"]


def test_nothing_fits_is_an_empty_result_with_a_safe_warning(caplog):
    source = retriever("SEGREDO alfa", "alfa SEGREDO SEGREDO")

    with caplog.at_level(logging.DEBUG):
        caplog.clear()
        assert retrieve(source, "SEGREDO alfa", budget=5) == []

    records = [item for item in caplog.records if item.name.startswith("assist_engine")]
    assert [(item.levelname, item.getMessage()) for item in records] == [
        (
            "WARNING",
            "Knowledge matches exceed the content budget: "
            "matches=2 max_content_length=5",
        )
    ]
    # Handlers estruturados também têm acesso aos argumentos do registro.
    assert records[0].args == (2, 5)


@pytest.mark.parametrize(
    ("content", "query"),
    [
        ("alfa", "inexistente"),
        ("alfa", "alfa inexistente"),
        ("alfa", "o que é isso?"),
        ("--- 🙂", "alfa"),
        # Houve seleção: o orçamento não impediu a resposta.
        ("alfa", "alfa"),
    ],
)
def test_other_results_do_not_log(content, query, caplog):
    source = retriever(content)

    with caplog.at_level(logging.DEBUG, logger="assist_engine"):
        caplog.clear()
        assert retrieve(source, query) == ([content] if query == content else [])

    assert not [r for r in caplog.records if r.name.startswith("assist_engine")]


def test_partial_selection_does_not_log(caplog):
    source = retriever("alfa", "alfa alfa")

    with caplog.at_level(logging.DEBUG, logger="assist_engine"):
        caplog.clear()
        assert retrieve(source, "alfa", budget=4) == ["alfa"]

    assert not [r for r in caplog.records if r.name.startswith("assist_engine")]


def test_logging_failure_does_not_interrupt_the_retrieval(monkeypatch):
    source = retriever("alfa")

    def failing(*args):
        raise RuntimeError

    monkeypatch.setattr(in_memory_retriever.logger, "warning", failing)

    assert retrieve(source, "alfa", budget=1) == []


@pytest.mark.parametrize("error", [RuntimeError("x"), KnowledgeRetrievalError("x")])
def test_errors_propagate_without_conversion(error):
    class FailingIndex:
        def search(self, query):
            raise error

    with pytest.raises(type(error)) as caught:
        retrieve(InMemoryKnowledgeRetriever(FailingIndex()), "alfa")

    assert caught.value is error


def test_concurrent_reads_return_the_same_results():
    source = retriever(*(f"alfa {'beta ' * (n % 7)}gama{n}" for n in range(200)))
    queries = ["alfa", "alfa beta", "beta", "gama7 alfa", "inexistente"] * 20
    expected = [retrieve(source, query) for query in queries]

    async def gather():
        return await asyncio.gather(
            *(
                source.retrieve(KnowledgeRetrievalRequest(query, 10, 1000))
                for query in queries
            )
        )

    results = asyncio.run(gather())
    assert [[e.content for e in r.evidences] for r in results] == expected

    with ThreadPoolExecutor(8) as pool:
        threaded = list(pool.map(lambda query: retrieve(source, query), queries))

    assert threaded == expected
