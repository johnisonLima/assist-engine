import asyncio
import inspect
from dataclasses import FrozenInstanceError, fields, replace
from typing import get_type_hints

import pytest

from core.knowledge.exceptions import KnowledgeRetrievalError
from core.knowledge.knowledge_retriever import (
    IKnowledgeRetriever,
    KnowledgeEvidence,
    KnowledgeRetrievalRequest,
    KnowledgeRetrievalResult,
)


EVIDENCE = KnowledgeEvidence(
    chunk_id="guia.md#0",
    document_id="guia.md",
    title="Guia",
    source="guia.md",
    content="Conteúdo do guia.",
    position=0,
)
REQUEST = KnowledgeRetrievalRequest(
    query="Como configurar?", limit=3, max_content_length=1000
)
RESULT = KnowledgeRetrievalResult(evidences=(EVIDENCE,))

TEXT_FIELDS = ["chunk_id", "document_id", "title", "source", "content"]
LIMIT_FIELDS = ["limit", "max_content_length"]


class StubRetriever(IKnowledgeRetriever):
    async def retrieve(
        self, request: KnowledgeRetrievalRequest
    ) -> KnowledgeRetrievalResult:
        return RESULT


@pytest.mark.parametrize(
    "model, expected",
    [
        (KnowledgeEvidence, [*TEXT_FIELDS, "position"]),
        (KnowledgeRetrievalRequest, ["query", *LIMIT_FIELDS]),
        (KnowledgeRetrievalResult, ["evidences"]),
    ],
)
def test_models_have_only_the_approved_required_fields(model, expected):
    assert [field.name for field in fields(model)] == expected

    with pytest.raises(TypeError):
        model()


def test_evidence_preserves_its_values():
    assert EVIDENCE.chunk_id == "guia.md#0"
    assert EVIDENCE.document_id == "guia.md"
    assert EVIDENCE.title == "Guia"
    assert EVIDENCE.source == "guia.md"
    assert EVIDENCE.content == "Conteúdo do guia."
    assert EVIDENCE.position == 0


@pytest.mark.parametrize("name", TEXT_FIELDS)
@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_evidence_rejects_empty_text(name, value):
    with pytest.raises(ValueError, match=name):
        replace(EVIDENCE, **{name: value})


@pytest.mark.parametrize("name", TEXT_FIELDS)
@pytest.mark.parametrize("value", [None, b"bytes", 1])
def test_evidence_rejects_non_textual_values(name, value):
    with pytest.raises(TypeError, match=name):
        replace(EVIDENCE, **{name: value})


def test_evidence_rejects_negative_position():
    with pytest.raises(ValueError):
        replace(EVIDENCE, position=-1)


@pytest.mark.parametrize("position", [True, False, None, 1.0, "1"])
def test_evidence_rejects_non_integer_position(position):
    with pytest.raises(TypeError):
        replace(EVIDENCE, position=position)


@pytest.mark.parametrize(
    "instance, name",
    [(EVIDENCE, "content"), (REQUEST, "query"), (RESULT, "evidences")],
)
def test_models_are_immutable(instance, name):
    with pytest.raises(FrozenInstanceError):
        setattr(instance, name, getattr(instance, name))


@pytest.mark.parametrize("limit", [1, 10])
def test_request_preserves_query_and_accepts_positive_limits(limit):
    request = KnowledgeRetrievalRequest(
        query="  ação 🚀 ", limit=limit, max_content_length=limit
    )

    assert request.query == "  ação 🚀 "
    assert request.limit == limit
    assert request.max_content_length == limit


@pytest.mark.parametrize("query", ["", "   ", "\n\t"])
def test_request_rejects_empty_query(query):
    with pytest.raises(ValueError):
        replace(REQUEST, query=query)


@pytest.mark.parametrize("query", [None, b"bytes", 1])
def test_request_rejects_non_textual_query(query):
    with pytest.raises(TypeError):
        replace(REQUEST, query=query)


def test_request_rejects_query_without_utf8_representation_and_does_not_expose_it():
    with pytest.raises(ValueError) as error:
        replace(REQUEST, query="segredo \ud800")

    # A UnicodeEncodeError original carrega a consulta completa.
    assert type(error.value) is ValueError
    assert "segredo" not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__context__ is None


@pytest.mark.parametrize("name", LIMIT_FIELDS)
@pytest.mark.parametrize("value", [0, -1])
def test_request_rejects_non_positive_limits(name, value):
    with pytest.raises(ValueError, match=name):
        replace(REQUEST, **{name: value})


@pytest.mark.parametrize("name", LIMIT_FIELDS)
@pytest.mark.parametrize("value", [True, False, None, 1.0, "1"])
def test_request_rejects_non_integer_limits(name, value):
    with pytest.raises(TypeError, match=name):
        replace(REQUEST, **{name: value})


def test_result_preserves_order_and_is_isolated_from_the_source_list():
    second = replace(EVIDENCE, chunk_id="guia.md#1", position=1)
    source = [second, EVIDENCE]

    result = KnowledgeRetrievalResult(evidences=source)
    source.clear()

    assert result.evidences == (second, EVIDENCE)
    assert isinstance(result.evidences, tuple)


@pytest.mark.parametrize("evidences", [(), []])
def test_result_accepts_absence_of_evidences(evidences):
    assert KnowledgeRetrievalResult(evidences=evidences).evidences == ()


@pytest.mark.parametrize("evidences", [None, "texto", (None,), (EVIDENCE, {})])
def test_result_rejects_items_outside_contract(evidences):
    with pytest.raises(TypeError):
        KnowledgeRetrievalResult(evidences=evidences)


@pytest.mark.parametrize("name", ["title", "source"])
def test_result_rejects_divergent_origin_for_the_same_document(name):
    other = replace(EVIDENCE, chunk_id="outro.md#0", document_id="outro.md")
    divergent = replace(EVIDENCE, chunk_id="guia.md#1", **{name: "divergente"})

    with pytest.raises(ValueError, match="same title and source"):
        KnowledgeRetrievalResult(evidences=(EVIDENCE, other, divergent))


def test_result_accepts_different_origins_for_different_documents():
    other = replace(
        EVIDENCE,
        chunk_id="outro.md#0",
        document_id="outro.md",
        title="Outro",
        source="outro.md",
    )

    assert KnowledgeRetrievalResult(evidences=(EVIDENCE, other)).evidences == (
        EVIDENCE,
        other,
    )


def test_result_accepts_unique_chunk_ids_in_the_original_order():
    first, second, third = (
        replace(EVIDENCE, chunk_id=f"guia.md#{position}", position=position)
        for position in range(3)
    )

    # A unicidade é do `chunk_id`: o conteúdo pode se repetir entre trechos.
    result = KnowledgeRetrievalResult(evidences=[third, first, second])

    assert result.evidences == (third, first, second)


@pytest.mark.parametrize(
    "chunk_ids",
    [
        ("guia.md#0", "guia.md#0"),
        ("guia.md#0", "guia.md#1", "guia.md#0"),
    ],
    ids=["consecutive", "non_consecutive"],
)
def test_result_rejects_duplicate_chunk_ids(chunk_ids):
    evidences = [
        replace(EVIDENCE, chunk_id=chunk_id, position=position)
        for position, chunk_id in enumerate(chunk_ids)
    ]

    with pytest.raises(ValueError, match="unique chunk_id"):
        KnowledgeRetrievalResult(evidences=evidences)


def test_result_rejects_duplicate_chunk_id_across_documents():
    other = replace(EVIDENCE, document_id="outro.md")

    with pytest.raises(ValueError, match="unique chunk_id"):
        KnowledgeRetrievalResult(evidences=(EVIDENCE, other))


def test_port_exposes_only_an_asynchronous_typed_retrieval():
    operation = IKnowledgeRetriever.retrieve

    assert IKnowledgeRetriever.__abstractmethods__ == {"retrieve"}
    assert inspect.iscoroutinefunction(operation)
    assert list(inspect.signature(operation).parameters) == ["self", "request"]
    assert get_type_hints(operation) == {
        "request": KnowledgeRetrievalRequest,
        "return": KnowledgeRetrievalResult,
    }


def test_port_requires_the_operation():
    with pytest.raises(TypeError):
        type("IncompleteRetriever", (IKnowledgeRetriever,), {})()


def test_compatible_implementation_can_be_awaited():
    assert asyncio.run(StubRetriever().retrieve(REQUEST)) is RESULT


def test_retrieval_error_preserves_the_original_cause():
    cause = OSError("indisponível")

    # Direta de `Exception`: não se confunde com falhas de Memory ou AI Provider.
    assert KnowledgeRetrievalError.__bases__ == (Exception,)

    with pytest.raises(KnowledgeRetrievalError) as error:
        raise KnowledgeRetrievalError("Knowledge retrieval failed") from cause

    assert error.value.__cause__ is cause
