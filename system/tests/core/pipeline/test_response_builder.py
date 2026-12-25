from dataclasses import dataclass, fields

import pytest

from core.domain.response import Response
from core.domain.result import (
    ControlledFailureResult,
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.pipeline.response_builder import ResponseBuilder


@dataclass(frozen=True)
class UnknownResult(Result):
    """Variante desconhecida pelo ResponseBuilder."""


@pytest.mark.parametrize(
    "result",
    [
        SuccessResult(content="Conteúdo"),
        NegativeResult(content="Conteúdo"),
        NeedsInputResult(content="Conteúdo"),
        ControlledFailureResult(content="Conteúdo", code="known_failure"),
        UnknownResult(content="Conteúdo"),
    ],
    ids=lambda result: type(result).__name__,
)
def test_response_builder_builds_response_only_from_content(result):
    response = ResponseBuilder().build(result)

    assert type(response) is Response
    assert response.content == "Conteúdo"
    # Nenhuma classificação interna de Result chega à Response.
    assert {field.name for field in fields(response)} == {"id", "content"}
