import logging
from dataclasses import FrozenInstanceError, replace
from itertools import permutations

import pytest

from core.knowledge.knowledge_retriever import KnowledgeEvidence
from infrastructure.knowledge import knowledge_index
from infrastructure.knowledge.knowledge_index import KnowledgeIndex


def evidence(content: str, document: str = "a.md", position: int = 0, **changes):
    item = KnowledgeEvidence(
        chunk_id=f"{document}#{position}",
        document_id=document,
        title=document,
        source=document,
        content=content,
        position=position,
    )
    return replace(item, **changes)


def search(query: str, *contents: str) -> list[str]:
    index = KnowledgeIndex(
        tuple(evidence(text, position=number) for number, text in enumerate(contents))
    )
    return [item.content for item in index.search(query)]


REFUND = "O prazo de reembolso é de 30 dias."
SERVICE = "O atendimento funciona durante o dia."


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        # Exemplos da ADR-033.
        ("Bom dia", []),
        ("Reembolso?", [REFUND]),
        ("Qual o prazo de reembolso?", [REFUND]),
        ("Como funciona o reembolso?", [REFUND]),
        ("Comprei um produto com defeito, qual o prazo de reembolso?", [REFUND]),
        ("O que é isso?", []),
        ("prazos de reembolso", []),
        # Um termo ausente da base também conta para o mínimo.
        ("reembolso inexistente", []),
        ("inexistente", []),
        # Repetir um termo não o torna dois.
        ("reembolso Reembolso REEMBOLSO", [REFUND]),
        ("dia dia", [SERVICE]),
        ("?!", []),
    ],
)
def test_minimum_match(query, expected):
    assert search(query, REFUND, SERVICE) == expected


def test_two_terms_are_enough_for_a_longer_query():
    assert search("alfa beta gama delta", "alfa delta", "alfa", "gama beta") == [
        "alfa delta",
        "gama beta",
    ]


def test_terms_in_different_chunks_are_not_added():
    assert search("prazo reembolso", "prazo", "reembolso") == []


def test_repeated_term_in_the_chunk_does_not_reach_the_minimum():
    assert search("prazo reembolso", "prazo prazo prazo") == []


def test_repeated_term_in_the_query_does_not_reach_the_minimum():
    assert search("prazo prazo reembolso", "prazo") == []


def test_tie_between_different_terms_follows_the_position():
    # Nenhuma ordem de leitura dos termos produz esta sequência sem o desempate.
    contents = ["alfa beta", "gama delta", "alfa gama", "beta delta"]

    assert search("alfa beta gama delta", *contents) == contents


def test_distinct_terms_rank_above_occurrences():
    assert search(
        "alfa beta gama", "alfa beta alfa beta alfa", "alfa beta gama"
    ) == ["alfa beta gama", "alfa beta alfa beta alfa"]


def test_occurrences_of_all_matched_terms_break_the_first_tie():
    assert search(
        "alfa beta", "alfa beta", "alfa beta beta beta", "alfa alfa beta"
    ) == ["alfa beta beta beta", "alfa alfa beta", "alfa beta"]


def test_other_terms_of_the_chunk_do_not_affect_the_order():
    assert search("alfa", "alfa beta beta beta", "alfa alfa") == [
        "alfa alfa",
        "alfa beta beta beta",
    ]


def test_ties_and_construction_do_not_depend_on_the_input_order():
    # O chunk_id deriva dos dois primeiros critérios do desempate; por isso, o
    # terceiro nunca decide a ordem entre evidências válidas.
    items = (
        evidence("alfa beta", "a.md", 2),
        # A posição é numérica: 10 vem depois de 2.
        evidence("beta alfa", "a.md", 10),
        evidence("gama alfa beta", "b.md", 0),
        evidence("beta gama alfa", "b.md", 1),
    )
    indexes = [KnowledgeIndex(order) for order in permutations(items)]

    for index in indexes:
        assert index == indexes[0]
        assert index.evidences == items
        # Compara também a ordem em que os termos foram inseridos.
        assert list(index._postings.items()) == list(indexes[0]._postings.items())
        for query in ("alfa beta", "beta alfa"):
            assert index.search(query) == items


@pytest.mark.parametrize(
    ("document", "position"),
    [("a.md", 0), ("a.md", 10), ("rh/férias.md", 1), ("a.md#0.md", 0)],
)
def test_canonical_identity_is_accepted(document, position):
    item = evidence("alfa", document, position)

    assert item.chunk_id == f"{document}#{position}"
    assert KnowledgeIndex((item,)).search("alfa") == (item,)


@pytest.mark.parametrize(
    "chunk_id",
    [
        # Posição incorreta.
        "SEGREDO.md#0",
        "SEGREDO.md#01",
        "SEGREDO.md#1b",
        # Documento incorreto.
        "SEGREDO-outro.md#1",
        "segredo.md#1",
        # Outro formato.
        "SEGREDO.md",
        "SEGREDO.md:1",
        " SEGREDO.md#1",
    ],
)
def test_divergent_identity_is_rejected_without_exposing_data(chunk_id, caplog):
    valid = evidence("alfa", "a.md")
    divergent = evidence(
        "SEGREDO do conteúdo",
        "SEGREDO.md",
        1,
        chunk_id=chunk_id,
        title="SEGREDO do título",
        source="SEGREDO da origem",
    )

    # A posição da evidência divergente na entrada não importa.
    for evidences in ((divergent, valid), (valid, divergent)):
        with caplog.at_level(logging.DEBUG), pytest.raises(ValueError) as caught:
            KnowledgeIndex(evidences)

        assert str(caught.value) == (
            "KnowledgeIndex evidences must have the chunk_id derived from "
            "document_id and position."
        )

    # O índice não chega a ser publicado.
    assert not caplog.records


def test_only_the_content_is_searched():
    index = KnowledgeIndex((evidence("alfa", "reembolso.md"),))

    assert index.search("reembolso") == ()


def test_evidences_are_returned_unchanged():
    item = evidence("  Férias\n\tANUAIS ", title="Título", source="Origem")

    assert KnowledgeIndex((item,)).search("ferias anuais") == (item,)


def test_query_is_never_interpreted_as_a_pattern():
    assert search(".*", "alfa", "beta") == []
    assert search("[a-z]+ (", "alfa", "beta") == []


@pytest.mark.parametrize("content", ["--- 🙂", "o que é isso"])
def test_evidences_without_searchable_terms_are_valid(content, caplog):
    with caplog.at_level(logging.DEBUG):
        index = KnowledgeIndex((evidence(content),))

    assert index.search(content) == index.search("reembolso") == ()
    assert caplog.messages == ["Knowledge index built: chunks=1 terms=0"]


def test_index_without_evidences_is_rejected():
    with pytest.raises(ValueError, match="at least one"):
        KnowledgeIndex(())


@pytest.mark.parametrize(
    ("evidences", "error"),
    [
        (None, TypeError),
        (("texto",), TypeError),
        ((evidence("a"), None), TypeError),
        ((evidence("SEGREDO"), evidence("outro")), ValueError),
        ((evidence("a"), evidence("b", position=1, title="SEGREDO")), ValueError),
        ((evidence("a"), evidence("b", position=1, source="SEGREDO")), ValueError),
    ],
)
def test_inconsistent_evidences_are_rejected(evidences, error, caplog):
    with caplog.at_level(logging.DEBUG), pytest.raises(error) as caught:
        KnowledgeIndex(evidences)

    assert "SEGREDO" not in str(caught.value)
    assert not caplog.records


def test_index_is_immutable():
    source = [evidence("alfa")]
    index = KnowledgeIndex(source)
    source.append(evidence("alfa", position=1))

    assert len(index.search("alfa")) == 1
    assert isinstance(index.evidences, tuple)
    assert all(isinstance(items, tuple) for items in index._postings.values())
    with pytest.raises(FrozenInstanceError):
        index.evidences = ()
    with pytest.raises(FrozenInstanceError):
        index._postings = {}
    with pytest.raises(TypeError):
        index._postings["alfa"] = ()


def test_representation_and_log_expose_only_quantities(caplog):
    with caplog.at_level(logging.DEBUG):
        index = KnowledgeIndex(
            (
                evidence("SEGREDO alfa alfa", "SEGREDO.md"),
                evidence("alfa beta", "SEGREDO.md", 1),
            )
        )
        index.search("SEGREDO alfa")

    assert "segredo" not in repr(index).casefold()
    assert [(record.levelname, record.getMessage()) for record in caplog.records] == [
        ("INFO", "Knowledge index built: chunks=2 terms=3")
    ]


def test_logging_failure_does_not_interrupt_the_construction(monkeypatch):
    def failing(*args):
        raise RuntimeError

    monkeypatch.setattr(knowledge_index.logger, "info", failing)

    assert KnowledgeIndex((evidence("alfa"),)).search("alfa")
