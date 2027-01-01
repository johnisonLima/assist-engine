import asyncio
from collections import Counter

import pytest

from core.tools.contracts import (
    ParameterConstraint,
    ParameterSpec,
    RetryPolicy,
    ToolFailureResult,
    ToolSuccessResult,
)
from core.tools.metadata import ToolContractError
from core.tools.registry import InMemoryToolRegistry
from core.tools.runner import ToolRunner


SUCCESS = ToolSuccessResult(data="ok")
RETRYABLE = ToolFailureResult("tool.busy", "Ocupada.", retryable=True)
NOT_RETRYABLE = ToolFailureResult("tool.denied", "Negada.", retryable=False)


class StubTool:
    """Devolve as saídas em ordem, repetindo a última; exceções são lançadas."""

    tool_id = "test.tool"

    def __init__(self, *outcomes, spec=(), safe=True, policy=RetryPolicy()):
        self.outcomes = outcomes or (SUCCESS,)
        self.parameters_spec = spec
        self.is_retry_safe = safe
        self.retry_policy = policy
        self.calls = []

    async def execute(self, parameters):
        self.calls.append(parameters)
        outcome = self.outcomes[min(len(self.calls), len(self.outcomes)) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class SleepRecorder:
    def __init__(self):
        self.delays = []

    async def __call__(self, delay):
        self.delays.append(delay)


def run(tool, parameters=None, *, tool_id="test.tool", override=None, sleep=None):
    registry = InMemoryToolRegistry()
    registry.register(tool)
    runner = ToolRunner(registry, sleep=sleep or SleepRecorder())
    return asyncio.run(
        runner.run(tool_id, {} if parameters is None else parameters, override)
    )


def retries(max_attempts, **values):
    return RetryPolicy(enabled=True, max_attempts=max_attempts, **values)


def assert_not_executed(result, tool, code):
    assert isinstance(result, ToolFailureResult)
    assert result.code == code
    assert result.retryable is False
    assert tool.calls == []


# Execução


def test_runner_executes_tool_and_returns_its_result():
    tool = StubTool(spec=(ParameterSpec("text", str),))

    assert run(tool, {"text": "olá"}) is SUCCESS
    assert tool.calls == [{"text": "olá"}]


@pytest.mark.parametrize("tool_id", ["", "   ", None, 123, True, []])
def test_runner_rejects_invalid_tool_id_as_invalid_parameters(tool_id):
    tool = StubTool()

    result = run(tool, tool_id=tool_id)

    assert_not_executed(result, tool, "invocation.invalid_parameters")


def test_runner_reports_unregistered_tool_as_not_found():
    tool = StubTool()

    result = run(tool, tool_id="missing")

    assert_not_executed(result, tool, "invocation.tool_not_found")


@pytest.mark.parametrize(
    "field, value",
    [
        ("tool_id", "another"),
        ("tool_id", ""),
        ("parameters_spec", None),
        ("is_retry_safe", 1),
        ("retry_policy", None),
    ],
)
def test_runner_rejects_metadata_changed_after_registration(field, value):
    tool = StubTool()
    registry = InMemoryToolRegistry()
    registry.register(tool)
    setattr(tool, field, value)

    with pytest.raises(ToolContractError):
        asyncio.run(ToolRunner(registry).run("test.tool", {}))

    assert tool.calls == []


def test_runner_reads_metadata_once_per_invocation():
    reads = Counter()

    class CountingTool(StubTool):
        def __getattribute__(self, name):
            reads[name] += 1
            return super().__getattribute__(name)

    tool = CountingTool(RETRYABLE, policy=retries(3))
    registry = InMemoryToolRegistry()
    registry.register(tool)
    reads.clear()

    asyncio.run(ToolRunner(registry, sleep=SleepRecorder()).run("test.tool", {}))

    for name in ("tool_id", "parameters_spec", "is_retry_safe", "retry_policy"):
        assert reads[name] == 1


@pytest.mark.parametrize("outcome", [None, "ok", {"data": 1}, True])
def test_runner_rejects_invalid_return(outcome):
    tool = StubTool(outcome, policy=retries(3))

    with pytest.raises(ToolContractError):
        run(tool)

    assert len(tool.calls) == 1


def test_runner_rejects_synchronous_execute():
    tool = StubTool()
    tool.execute = lambda parameters: SUCCESS

    with pytest.raises(ToolContractError):
        run(tool)


# Parâmetros


@pytest.mark.parametrize("parameters", [[], [("text", "a")], "text", 1])
def test_runner_rejects_parameters_that_are_not_a_mapping(parameters):
    tool = StubTool()

    result = run(tool, parameters)

    assert_not_executed(result, tool, "invocation.invalid_parameters")


def test_runner_rejects_none_as_parameters():
    tool = StubTool()
    registry = InMemoryToolRegistry()
    registry.register(tool)

    result = asyncio.run(ToolRunner(registry).run("test.tool", None))

    assert_not_executed(result, tool, "invocation.invalid_parameters")


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {"text": "a", "extra": 1},
        {"text": "a", "": 1},
        {"text": "a", "  ": 1},
        {"text": "a", 1: 1},
        {"text": "a", None: 1, 2: 1},
        {"text": 1},
        {"text": None},
        {"text": "a", "limit": "1"},
        {"text": "a", "limit": True},
        {"text": "a", "limit": False},
        {"text": "a", "limit": None},
        {"text": "a", "limit": 1.0},
    ],
)
def test_runner_rejects_invalid_parameters(parameters):
    tool = StubTool(
        RETRYABLE,
        spec=(ParameterSpec("text", str), ParameterSpec("limit", int, required=False)),
        policy=retries(3),
    )

    result = run(tool, parameters)

    assert_not_executed(result, tool, "invocation.invalid_parameters")


@pytest.mark.parametrize(
    "expected_type, value",
    [
        (int, 0),
        (bool, False),
        (object, True),
        (object, None),
        (type(None), None),
        (list, [1, "a"]),
    ],
)
def test_runner_accepts_values_of_the_expected_type(expected_type, value):
    tool = StubTool(spec=(ParameterSpec("value", expected_type),))

    assert run(tool, {"value": value}) is SUCCESS
    assert tool.calls == [{"value": value}]


def test_runner_does_not_fill_in_absent_optional_parameter():
    tool = StubTool(spec=(ParameterSpec("limit", int, required=False),))

    assert run(tool, {}) is SUCCESS
    assert tool.calls == [{}]


def test_runner_failure_message_does_not_expose_values():
    tool = StubTool(spec=(ParameterSpec("limit", int),))

    result = run(tool, {"limit": "segredo"})

    assert "limit" in result.message
    assert "segredo" not in result.message


def test_runner_isolates_parameters_between_attempts_and_from_the_caller():
    class MutatingTool(StubTool):
        async def execute(self, parameters):
            result = await super().execute(dict(parameters))
            parameters.clear()
            return result

    tool = MutatingTool(
        RETRYABLE, SUCCESS, spec=(ParameterSpec("text", str),), policy=retries(2)
    )
    parameters = {"text": "olá"}

    assert run(tool, parameters) is SUCCESS
    assert tool.calls == [{"text": "olá"}, {"text": "olá"}]
    assert parameters == {"text": "olá"}


# Restrições de valor


POSITIVE = ParameterConstraint("must be positive", lambda value: value > 0)
EVEN = ParameterConstraint("must be even", lambda value: value % 2 == 0)
LIMIT = ParameterSpec("limit", int, required=False, constraints=(POSITIVE, EVEN))


@pytest.mark.parametrize("override", [None, retries(3)], ids=["tool", "override"])
@pytest.mark.parametrize(
    "value, message",
    [
        (-1, "Parameter limit must be positive."),
        (3, "Parameter limit must be even."),
    ],
)
def test_runner_refuses_a_constraint_violation_without_executing_or_retrying(
    value, message, override
):
    tool = StubTool(RETRYABLE, spec=(LIMIT,), policy=retries(3))
    sleep = SleepRecorder()

    result = run(tool, {"limit": value}, override=override, sleep=sleep)

    assert_not_executed(result, tool, "invocation.invalid_parameters")
    assert result.message == message
    assert sleep.delays == []


def test_runner_passes_a_constrained_value_unchanged():
    value = [2, 1]
    ordered = ParameterConstraint("must not be empty", lambda items: len(items) > 0)
    tool = StubTool(spec=(ParameterSpec("items", list, constraints=(ordered,)),))

    assert run(tool, {"items": value}) is SUCCESS
    assert tool.calls == [{"items": [2, 1]}]
    assert tool.calls[0]["items"] is value


@pytest.mark.parametrize("parameters", [{}, {"limit": "2"}, {"limit": True}])
def test_runner_checks_constraints_only_on_present_values_of_the_type(parameters):
    checked = []
    spy = ParameterConstraint("must be seen", lambda value: not checked.append(value))
    spec = ParameterSpec("limit", int, required=False, constraints=(spy,))

    run(StubTool(spec=(spec,)), parameters)

    assert checked == []


def test_runner_checks_the_constraints_once_per_invocation():
    checked = []
    spy = ParameterConstraint("must be seen", lambda value: not checked.append(value))
    tool = StubTool(
        RETRYABLE,
        spec=(ParameterSpec("limit", int, constraints=(spy,)),),
        policy=retries(3),
    )

    run(tool, {"limit": 2})

    assert len(tool.calls) == 3
    assert checked == [2]


@pytest.mark.parametrize("answer", [None, 1, 0, "", "ok"])
def test_runner_rejects_a_constraint_that_does_not_return_a_boolean(answer):
    vague = ParameterConstraint("must be clear", lambda value: answer)
    tool = StubTool(spec=(ParameterSpec("text", str, constraints=(vague,)),))

    with pytest.raises(ToolContractError) as error:
        run(tool, {"text": "segredo"})

    assert "segredo" not in str(error.value)
    assert tool.calls == []


def test_runner_propagates_an_unexpected_exception_of_a_constraint():
    failure = RuntimeError("falha")

    def broken(value):
        raise failure

    constraint = ParameterConstraint("must work", broken)
    tool = StubTool(spec=(ParameterSpec("text", str, constraints=(constraint,)),))

    with pytest.raises(RuntimeError) as caught:
        run(tool, {"text": "a"})

    assert caught.value is failure
    assert tool.calls == []


# Retry


@pytest.mark.parametrize(
    "outcome, safe, policy",
    [
        (RETRYABLE, True, RetryPolicy()),
        (RETRYABLE, True, RetryPolicy(enabled=False, max_attempts=5)),
        (RETRYABLE, True, retries(1)),
        (RETRYABLE, False, retries(5)),
        (NOT_RETRYABLE, True, retries(5)),
        (SUCCESS, True, retries(5)),
    ],
    ids=["default", "disabled", "one-attempt", "unsafe", "not-retryable", "success"],
)
def test_runner_does_not_retry_unless_every_condition_holds(outcome, safe, policy):
    tool = StubTool(outcome, safe=safe, policy=policy)
    sleep = SleepRecorder()

    assert run(tool, sleep=sleep) is outcome
    assert len(tool.calls) == 1
    assert sleep.delays == []


def test_runner_max_attempts_includes_the_first_and_returns_the_last_failure():
    last = ToolFailureResult("tool.busy", "Última.", retryable=True)
    tool = StubTool(RETRYABLE, RETRYABLE, last, SUCCESS, policy=retries(3))
    sleep = SleepRecorder()

    assert run(tool, sleep=sleep) is last
    assert len(tool.calls) == 3
    assert len(sleep.delays) == 2


@pytest.mark.parametrize("final", [SUCCESS, NOT_RETRYABLE])
def test_runner_stops_retrying_on_final_result(final):
    tool = StubTool(RETRYABLE, final, RETRYABLE, policy=retries(5))

    assert run(tool) is final
    assert len(tool.calls) == 2


def test_runner_applies_exponential_backoff():
    policy = retries(4, interval_seconds=0.5, backoff_multiplier=3)
    sleep = SleepRecorder()

    run(StubTool(RETRYABLE, policy=policy), sleep=sleep)

    assert sleep.delays == [0.5, 1.5, 4.5]


@pytest.mark.parametrize(
    "tool_policy, override, calls",
    [
        (RetryPolicy(), retries(3), 3),
        (retries(5), RetryPolicy(), 1),
        (retries(5), retries(2), 2),
        (retries(4), None, 4),
    ],
)
def test_runner_override_replaces_tool_policy(tool_policy, override, calls):
    tool = StubTool(RETRYABLE, policy=tool_policy)

    run(tool, override=override)

    assert len(tool.calls) == calls


def test_runner_override_does_not_make_unsafe_tool_retryable():
    tool = StubTool(RETRYABLE, safe=False)

    assert run(tool, override=retries(3)) is RETRYABLE
    assert len(tool.calls) == 1


@pytest.mark.parametrize("override", [False, 3, {"enabled": True}])
def test_runner_rejects_invalid_override(override):
    tool = StubTool()

    with pytest.raises(ToolContractError):
        run(tool, override=override)

    assert tool.calls == []


@pytest.mark.parametrize(
    "interval, multiplier, max_attempts, calls",
    [(1.0, 1e200, 5, 3), (1e200, 1e200, 5, 2)],
    ids=["power-overflow", "infinite-product"],
)
def test_runner_rejects_delay_overflow(interval, multiplier, max_attempts, calls):
    policy = retries(
        max_attempts, interval_seconds=interval, backoff_multiplier=multiplier
    )
    tool = StubTool(RETRYABLE, policy=policy)

    with pytest.raises(ToolContractError):
        run(tool)

    assert len(tool.calls) == calls


@pytest.mark.parametrize(
    "error", [RuntimeError("falha"), TimeoutError(), KeyError("x")]
)
def test_runner_propagates_unexpected_exception_without_retry(error):
    tool = StubTool(error, policy=retries(3))
    sleep = SleepRecorder()

    with pytest.raises(type(error)) as caught:
        run(tool, sleep=sleep)

    assert caught.value is error
    assert len(tool.calls) == 1
    assert sleep.delays == []


def test_runner_propagates_exception_raised_during_a_retry():
    error = RuntimeError("falha")
    tool = StubTool(RETRYABLE, error, SUCCESS, policy=retries(5))

    with pytest.raises(RuntimeError) as caught:
        run(tool)

    assert caught.value is error
    assert len(tool.calls) == 2
