from dataclasses import FrozenInstanceError

import pytest

from core.domain.result import (
    ControlledFailureResult,
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)


VARIANTS = [
    (SuccessResult, {}),
    (NegativeResult, {}),
    (NeedsInputResult, {}),
    (ControlledFailureResult, {"code": "known_failure"}),
]


@pytest.mark.parametrize("variant, extra", VARIANTS)
def test_result_variants_carry_content(variant, extra):
    result = variant(content="Conteúdo", **extra)

    assert isinstance(result, Result)
    assert result.content == "Conteúdo"


@pytest.mark.parametrize("content", ["", "   "])
@pytest.mark.parametrize("variant, extra", VARIANTS)
def test_result_variants_reject_empty_content(variant, extra, content):
    with pytest.raises(ValueError):
        variant(content=content, **extra)


def test_result_is_abstract():
    with pytest.raises(TypeError):
        Result(content="Conteúdo")


def test_result_is_immutable():
    result = SuccessResult(content="Conteúdo")

    with pytest.raises(FrozenInstanceError):
        result.content = "Outro"


def test_controlled_failure_result_requires_code():
    with pytest.raises(TypeError):
        ControlledFailureResult(content="Conteúdo")

    result = ControlledFailureResult(content="Conteúdo", code="known_failure")

    assert result.code == "known_failure"
