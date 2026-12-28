import ast
import asyncio
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import AsyncMock, call, create_autospec

import pytest

from core.tools import flows
from core.tools.contracts import (
    ParameterSpec,
    RetryPolicy,
    ToolFailureResult,
    ToolSuccessResult,
)
from core.tools.flows import (
    FromInput,
    FromStep,
    ToolFlow,
    ToolFlowRunner,
    ToolFlowStep,
)
from core.tools.metadata import ToolContractError
from core.tools.registry import InMemoryToolRegistry
from core.tools.runner import ToolRunner


RESOLUTION_FAILED = "tool_flow.parameter_resolution_failed"
RETRYABLE = ToolFailureResult("tool.busy", "Ocupada.", retryable=True)
INVALID_TEXT = [("", ValueError), ("  ", ValueError), (None, TypeError), (1, TypeError)]


def step(step_id, retry_policy=None, **mapping):
    return ToolFlowStep(step_id, f"tool.{step_id}", mapping, retry_policy)


def flow(*steps, output=None):
    return ToolFlow("test.flow", steps, output)


def success(**data):
    return ToolSuccessResult(data)


def run(definition, parameters, *outcomes):
    """Executa sobre um ToolRunner substituto e devolve também suas chamadas."""
    runner = create_autospec(ToolRunner, instance=True)
    runner.run = AsyncMock(side_effect=outcomes)
    result = asyncio.run(ToolFlowRunner(runner).run(definition, parameters))
    return result, runner.run.await_args_list


# Contratos


@pytest.mark.parametrize("value, error", INVALID_TEXT)
@pytest.mark.parametrize(
    "build",
    [
        lambda value: FromInput(value),
        lambda value: FromStep(value, "key"),
        lambda value: FromStep("step", value),
        lambda value: ToolFlowStep(value, "tool", {}),
        lambda value: ToolFlowStep("step", value, {}),
        lambda value: ToolFlowStep("step", "tool", {value: FromInput("key")}),
        lambda value: ToolFlow(value, (step("a"),)),
    ],
    ids=[
        "input-key",
        "source-step",
        "source-key",
        "step-id",
        "tool-id",
        "parameter-name",
        "flow-id",
    ],
)
def test_contracts_reject_invalid_text(build, value, error):
    with pytest.raises(error):
        build(value)


@pytest.mark.parametrize(
    "mapping", [None, [], "a", {"a": "key"}, {"a": None}, {"a": ("step", "key")}]
)
def test_step_rejects_invalid_mapping(mapping):
    with pytest.raises(TypeError):
        ToolFlowStep("step", "tool", mapping)


@pytest.mark.parametrize("policy", [False, 3, {"enabled": True}])
def test_step_rejects_invalid_retry_policy(policy):
    with pytest.raises(TypeError):
        ToolFlowStep("step", "tool", {}, policy)


def test_step_mapping_is_copied_and_read_only():
    mapping = {"a": FromInput("a")}
    created = ToolFlowStep("step", "tool", mapping)

    mapping["b"] = FromInput("b")

    assert dict(created.parameter_mapping) == {"a": FromInput("a")}
    with pytest.raises(TypeError):
        created.parameter_mapping["b"] = FromInput("b")


@pytest.mark.parametrize(
    "instance, field",
    [
        (FromInput("a"), "key"),
        (FromStep("a", "b"), "key"),
        (step("a"), "parameter_mapping"),
        (flow(step("a")), "steps"),
    ],
)
def test_contracts_are_immutable(instance, field):
    with pytest.raises(FrozenInstanceError):
        setattr(instance, field, "outro")


def test_valid_flow_keeps_its_definition():
    first = step("a", x=FromInput("x"))
    second = step("b", y=FromStep("a", "y"))
    # A referência pode ser a qualquer etapa anterior, não só à imediata.
    third = step("c", y=FromStep("a", "y"), z=FromStep("b", "z"))

    definition = flow(first, second, third, output="b")

    assert definition.flow_id == "test.flow"
    assert definition.steps == (first, second, third)
    assert definition.output_step_id == "b"


@pytest.mark.parametrize(
    "steps, output",
    [
        ((), None),
        ((step("a"), step("a")), None),
        ((step("a", x=FromStep("missing", "x")),), None),
        ((step("a", x=FromStep("b", "x")), step("b")), None),
        ((step("a", x=FromStep("a", "x")),), None),
        ((step("a"),), "missing"),
        ((step("a"),), ""),
    ],
    ids=[
        "empty",
        "duplicated",
        "missing-step",
        "future-step",
        "itself",
        "missing-output",
        "empty-output",
    ],
)
def test_flow_rejects_invalid_structure(steps, output):
    with pytest.raises(ValueError):
        ToolFlow("test.flow", steps, output)


@pytest.mark.parametrize(
    "steps",
    [None, [step("a")], ("a",), (flow(step("a")),)],
    ids=["none", "list", "text", "nested-flow"],
)
def test_flow_rejects_steps_of_invalid_type(steps):
    with pytest.raises(TypeError):
        ToolFlow("test.flow", steps)


# Execução


def test_runner_executes_single_step_with_input():
    expected = success(value=1)

    result, calls = run(flow(step("a", text=FromInput("t"))), {"t": "olá"}, expected)

    assert result is expected
    assert calls == [call("tool.a", {"text": "olá"}, None)]


def test_runner_resolves_parameters_across_sequential_steps():
    definition = flow(
        step("a", number=FromInput("order")),
        step("b", customer=FromStep("a", "customer")),
        step(
            "c",
            total=FromStep("a", "total"),
            email=FromStep("b", "email"),
            number=FromInput("order"),
        ),
    )
    last = success(sent=True)

    result, calls = run(
        definition,
        {"order": 7, "ignored": True},
        success(customer="c1", total=10),
        success(email="a@example.com"),
        last,
    )

    assert result is last
    assert calls == [
        call("tool.a", {"number": 7}, None),
        call("tool.b", {"customer": "c1"}, None),
        call("tool.c", {"total": 10, "email": "a@example.com", "number": 7}, None),
    ]


@pytest.mark.parametrize("output, index", [("a", 0), ("b", 1), ("c", 2), (None, 2)])
def test_runner_returns_configured_output_after_running_every_step(output, index):
    outcomes = [success(value=1), success(value=2), success(value=3)]

    result, calls = run(
        flow(step("a"), step("b"), step("c"), output=output), {}, *outcomes
    )

    assert result is outcomes[index]
    assert len(calls) == 3


@pytest.mark.parametrize("output", [None, "a"])
def test_runner_stops_at_failed_step_and_returns_its_failure(output):
    # Mesmo elegível, a falha não é repetida aqui: retry pertence ao ToolRunner.
    result, calls = run(
        flow(step("a"), step("b"), step("c"), output=output),
        {},
        success(value=1),
        RETRYABLE,
        success(value=3),
    )

    assert result is RETRYABLE
    assert [item.args[0] for item in calls] == ["tool.a", "tool.b"]


def test_runner_forwards_the_retry_policy_of_each_step():
    policy = RetryPolicy(enabled=True, max_attempts=2)

    _, calls = run(flow(step("a", policy), step("b")), {}, success(), success())

    assert calls == [call("tool.a", {}, policy), call("tool.b", {}, None)]


@pytest.mark.parametrize("parameters", [{}, {"other": 1}, None, [("t", 1)]])
def test_runner_reports_unresolved_input_without_executing(parameters):
    result, calls = run(flow(step("a", text=FromInput("t"))), parameters)

    assert isinstance(result, ToolFailureResult)
    assert result.code == RESOLUTION_FAILED
    assert result.retryable is False
    assert calls == []


@pytest.mark.parametrize("data", [None, {}, {"other": 1}, ["x"], "x", 1])
def test_runner_reports_unresolved_step_data_and_stops(data):
    definition = flow(step("a"), step("b", x=FromStep("a", "x")), step("c"))

    result, calls = run(definition, {}, ToolSuccessResult(data))

    assert isinstance(result, ToolFailureResult)
    assert result.code == RESOLUTION_FAILED
    assert result.retryable is False
    assert [item.args[0] for item in calls] == ["tool.a"]


def test_runner_forwards_present_none_values():
    definition = flow(step("a", x=FromInput("x")), step("b", x=FromStep("a", "x")))

    _, calls = run(definition, {"x": None}, success(x=None), success())

    assert [item.args[1] for item in calls] == [{"x": None}, {"x": None}]


def test_flow_input_is_stable_while_steps_are_running():
    parameters = {"x": 1}

    async def change_input(tool_id, arguments, retry_policy):
        parameters["x"] = 2
        return success()

    runner = create_autospec(ToolRunner, instance=True)
    runner.run = AsyncMock(side_effect=change_input)
    definition = flow(step("a", x=FromInput("x")), step("b", x=FromInput("x")))

    asyncio.run(ToolFlowRunner(runner).run(definition, parameters))

    assert [item.args[1] for item in runner.run.await_args_list] == [{"x": 1}] * 2


def test_resolution_failure_message_does_not_expose_values():
    result, _ = run(flow(step("a", text=FromInput("t"))), {"other": "segredo"})

    assert "segredo" not in result.message


@pytest.mark.parametrize("error", [RuntimeError("falha"), ToolContractError("falha")])
def test_runner_propagates_exceptions_and_stops(error):
    runner = create_autospec(ToolRunner, instance=True)
    runner.run = AsyncMock(side_effect=error)

    with pytest.raises(type(error)) as caught:
        asyncio.run(ToolFlowRunner(runner).run(flow(step("a"), step("b")), {}))

    assert caught.value is error
    runner.run.assert_awaited_once()


# Integração com o ToolRunner


class ScriptedTool:
    parameters_spec = (ParameterSpec("value", int),)
    is_retry_safe = True
    retry_policy = RetryPolicy()

    def __init__(self, tool_id, *outcomes):
        self.tool_id = tool_id
        self.outcomes = list(outcomes)
        self.received = []

    async def execute(self, parameters):
        self.received.append(parameters["value"])
        return self.outcomes.pop(0)


def run_with_tools(definition, parameters, *tools):
    async def no_sleep(delay):
        return None

    registry = InMemoryToolRegistry()
    for tool in tools:
        registry.register(tool)
    runner = ToolFlowRunner(ToolRunner(registry, sleep=no_sleep))
    return asyncio.run(runner.run(definition, parameters))


def test_retry_is_limited_to_the_failed_step():
    policy = RetryPolicy(enabled=True, max_attempts=2)
    first = ScriptedTool("tool.a", success(value=2))
    second = ScriptedTool("tool.b", RETRYABLE, success(value=3))
    definition = flow(
        step("a", value=FromInput("v")), step("b", policy, value=FromStep("a", "value"))
    )

    result = run_with_tools(definition, {"v": 1}, first, second)

    assert result == success(value=3)
    assert first.received == [1]
    assert second.received == [2, 2]


def test_technical_validation_stays_in_the_tool_runner():
    tool = ScriptedTool("tool.a")

    result = run_with_tools(flow(step("a", value=FromInput("v"))), {"v": None}, tool)

    assert result.code == "invocation.invalid_parameters"
    assert tool.received == []


def test_missing_tool_failure_comes_from_the_tool_runner():
    result = run_with_tools(flow(step("a")), {})

    assert result.code == "invocation.tool_not_found"


# Isolamento


def test_flows_depend_only_on_tool_contracts_and_runner():
    tree = ast.parse(Path(flows.__file__).read_text(encoding="utf-8"))
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module.startswith("core")
    }

    assert imports == {"core.tools.contracts", "core.tools.runner"}
