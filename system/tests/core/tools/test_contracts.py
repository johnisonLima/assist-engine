import asyncio
import inspect
from collections.abc import Mapping
from dataclasses import FrozenInstanceError
from typing import Any, Optional, Union, get_args, get_type_hints

import pytest

from core.domain.result import Result
from core.tools.contracts import (
    ParameterConstraint,
    ParameterSpec,
    RetryPolicy,
    Tool,
    ToolFailureResult,
    ToolResult,
    ToolSuccessResult,
)


FAILURE = {"code": "tool.failed", "message": "Falha conhecida.", "retryable": True}
NOT_STRICT_BOOLEANS = [1, 0, "true", None]


class CustomType:
    pass


# ToolResult


def test_success_result_data_is_optional_and_not_copied():
    data = {"items": []}

    assert ToolSuccessResult().data is None
    assert ToolSuccessResult(data=data).data is data


def test_failure_result_keeps_fields():
    failure = ToolFailureResult(**FAILURE)

    assert failure.code == "tool.failed"
    assert failure.message == "Falha conhecida."
    assert failure.retryable is True


@pytest.mark.parametrize("field", ["code", "message", "retryable"])
def test_failure_result_requires_every_field(field):
    values = {name: value for name, value in FAILURE.items() if name != field}

    with pytest.raises(TypeError):
        ToolFailureResult(**values)


@pytest.mark.parametrize("field", ["code", "message"])
@pytest.mark.parametrize(
    "value, error",
    [("", ValueError), ("   ", ValueError), (None, TypeError), (1, TypeError)],
)
def test_failure_result_rejects_invalid_text(field, value, error):
    with pytest.raises(error):
        ToolFailureResult(**{**FAILURE, field: value})


@pytest.mark.parametrize("value", NOT_STRICT_BOOLEANS)
def test_failure_result_requires_strict_boolean(value):
    with pytest.raises(TypeError):
        ToolFailureResult(**{**FAILURE, "retryable": value})


@pytest.mark.parametrize(
    "result, field",
    [(ToolSuccessResult(data=1), "data"), (ToolFailureResult(**FAILURE), "code")],
)
def test_tool_results_are_immutable_and_independent_of_result(result, field):
    assert not isinstance(result, Result)

    with pytest.raises(FrozenInstanceError):
        setattr(result, field, "outro")


def test_tool_result_alias_can_be_parameterized():
    assert get_args(ToolResult[object]) == (
        ToolSuccessResult[object],
        ToolFailureResult,
    )


# ParameterSpec


@pytest.mark.parametrize("expected_type", [str, int, bool, list, dict, CustomType])
def test_parameter_spec_accepts_classes(expected_type):
    spec = ParameterSpec(name="cep", expected_type=expected_type)

    assert spec.name == "cep"
    assert spec.expected_type is expected_type
    assert spec.required is True


def test_parameter_spec_can_be_optional():
    assert ParameterSpec("cep", str, required=False).required is False


@pytest.mark.parametrize(
    "expected_type",
    [
        list[str],
        dict[str, int],
        ToolSuccessResult[int],
        Optional[int],
        Union[int, str],
        int | str,
        Any,
        None,
        "str",
        1,
        (int, str),
    ],
)
def test_parameter_spec_rejects_non_class_types(expected_type):
    with pytest.raises(TypeError):
        ParameterSpec(name="cep", expected_type=expected_type)


@pytest.mark.parametrize(
    "name, error",
    [("", ValueError), ("   ", ValueError), (None, TypeError), (1, TypeError)],
)
def test_parameter_spec_rejects_invalid_name(name, error):
    with pytest.raises(error):
        ParameterSpec(name=name, expected_type=str)


@pytest.mark.parametrize("required", NOT_STRICT_BOOLEANS)
def test_parameter_spec_requires_strict_boolean(required):
    with pytest.raises(TypeError):
        ParameterSpec(name="cep", expected_type=str, required=required)


def test_parameter_spec_is_immutable():
    with pytest.raises(FrozenInstanceError):
        ParameterSpec("cep", str).name = "outro"


# ParameterConstraint


POSITIVE = ParameterConstraint("must be positive", lambda value: value > 0)


def test_parameter_spec_has_no_constraints_by_default():
    assert ParameterSpec("limit", int).constraints == ()


def test_parameter_spec_keeps_the_declared_constraints():
    assert ParameterSpec("limit", int, constraints=(POSITIVE,)).constraints == (
        POSITIVE,
    )


@pytest.mark.parametrize("constraints", [None, POSITIVE, [POSITIVE], (len,), ("x",)])
def test_parameter_spec_rejects_invalid_constraints(constraints):
    with pytest.raises(TypeError):
        ParameterSpec("limit", int, constraints=constraints)


@pytest.mark.parametrize(
    "description, error",
    [("", ValueError), ("   ", ValueError), (None, TypeError), (1, TypeError)],
)
def test_parameter_constraint_rejects_invalid_description(description, error):
    with pytest.raises(error):
        ParameterConstraint(description, bool)


@pytest.mark.parametrize("predicate", [None, True, "bool"])
def test_parameter_constraint_requires_a_callable(predicate):
    with pytest.raises(TypeError):
        ParameterConstraint("must be positive", predicate)


def test_parameter_constraint_is_immutable():
    with pytest.raises(FrozenInstanceError):
        POSITIVE.description = "outra"


# RetryPolicy


def test_retry_policy_defaults_to_disabled():
    policy = RetryPolicy()

    assert policy.enabled is False
    assert policy.max_attempts == 1
    assert policy.interval_seconds == 0.0
    assert policy.backoff_multiplier == 1.0


@pytest.mark.parametrize(
    "values",
    [
        {"enabled": True, "max_attempts": 3},
        {"enabled": False, "max_attempts": 3},
        {"max_attempts": 1, "interval_seconds": 0, "backoff_multiplier": 1},
        {"interval_seconds": 0.5, "backoff_multiplier": 2.5},
    ],
)
def test_retry_policy_accepts_valid_values(values):
    policy = RetryPolicy(**values)

    assert {name: getattr(policy, name) for name in values} == values


@pytest.mark.parametrize("enabled", NOT_STRICT_BOOLEANS)
def test_retry_policy_requires_strict_boolean(enabled):
    with pytest.raises(TypeError):
        RetryPolicy(enabled=enabled)


@pytest.mark.parametrize("value", [True, False, 1.0, "1", None])
def test_retry_policy_rejects_non_integer_attempts(value):
    with pytest.raises(TypeError):
        RetryPolicy(max_attempts=value)


@pytest.mark.parametrize("value", [0, -1])
def test_retry_policy_rejects_attempts_below_one(value):
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=value)


@pytest.mark.parametrize("field", ["interval_seconds", "backoff_multiplier"])
@pytest.mark.parametrize("value", [True, False, "1", None, 1j])
def test_retry_policy_rejects_non_numeric_values(field, value):
    with pytest.raises(TypeError):
        RetryPolicy(**{field: value})


@pytest.mark.parametrize("field", ["interval_seconds", "backoff_multiplier"])
@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf"), 10**400],
    ids=["nan", "inf", "-inf", "huge-int"],
)
def test_retry_policy_rejects_non_finite_values(field, value):
    with pytest.raises(ValueError):
        RetryPolicy(**{field: value})


def test_retry_policy_rejects_negative_interval():
    with pytest.raises(ValueError):
        RetryPolicy(interval_seconds=-0.1)


@pytest.mark.parametrize("value", [0.99, 0, -1])
def test_retry_policy_rejects_multiplier_below_one(value):
    with pytest.raises(ValueError):
        RetryPolicy(backoff_multiplier=value)


def test_retry_policy_is_immutable():
    with pytest.raises(FrozenInstanceError):
        RetryPolicy().enabled = True


# Tool


class EchoTool:
    """Tool de teste: satisfaz o Protocol sem herdar dele."""

    tool_id = "test.echo"
    parameters_spec = (ParameterSpec("text", str),)
    is_retry_safe = True
    retry_policy = RetryPolicy()

    async def execute(self, parameters: Mapping[str, object]) -> ToolResult[object]:
        return ToolSuccessResult(data=parameters["text"])


def test_tool_contract_is_satisfied_structurally():
    tool: Tool = EchoTool()

    result = asyncio.run(tool.execute({"text": "olá"}))

    assert result == ToolSuccessResult(data="olá")


def test_tool_contract_declares_approved_members():
    members = {name for name in vars(Tool) if not name.startswith("_")}

    assert members == {
        "tool_id",
        "parameters_spec",
        "is_retry_safe",
        "retry_policy",
        "execute",
    }
    assert inspect.iscoroutinefunction(Tool.execute)
    assert get_type_hints(Tool.execute)["return"] == ToolResult[object]


def test_tool_contract_cannot_be_instantiated():
    with pytest.raises(TypeError):
        Tool()
