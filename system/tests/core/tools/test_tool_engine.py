import ast
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, create_autospec

import pytest

from core.application.executor import Executor
from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.context import Context
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, SuccessResult
from core.tools import tool_engine
from core.tools.capabilities import (
    CapabilityBinding,
    InMemoryCapabilityBindingCatalog,
    ToolFlowTarget,
    ToolTarget,
)
from core.tools.contracts import ToolFailureResult, ToolSuccessResult
from core.tools.flows import FromInput, ToolFlow, ToolFlowRunner, ToolFlowStep
from core.tools.metadata import ToolContractError
from core.tools.runner import ToolRunner
from core.tools.tool_engine import ToolEngine


KEY = CapabilityKey("orders.lookup")
REQUEST = Request(message=Message(content="Olá", role=MessageRole.USER))
FLOW = ToolFlow(
    "orders.flow", (ToolFlowStep("get", "orders.get", {"number": FromInput("n")}),)
)
TARGETS = [ToolTarget("orders.get"), ToolFlowTarget(FLOW)]
TARGET_IDS = ["tool", "flow"]
SUCCESS = ToolSuccessResult({"status": "enviado"})
FAILURE = ToolFailureResult("tool.busy", "Detalhe técnico.", retryable=True)
ADAPTATION_FAILURE = ToolFailureResult(
    "invocation.invalid_parameters", "Payload incompatível.", retryable=False
)


class Adapter:
    def __init__(self, outcome):
        self.outcome = outcome
        self.payloads = []

    def adapt(self, payload):
        self.payloads.append(payload)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class Converter:
    def __init__(self, error=None):
        self.error = error
        self.received = []

    def convert(self, result):
        self.received.append(result)
        if self.error is not None:
            raise self.error
        if isinstance(result, ToolFailureResult):
            return ControlledFailureResult("Indisponível.", code=result.code)
        return SuccessResult(f"Pedido {result.data['status']}.")


class Scenario:
    def __init__(self, target=TARGETS[0], outcome=SUCCESS, adapted=None, error=None):
        self.parameters = {"n": 7}
        self.adapter = Adapter(self.parameters if adapted is None else adapted)
        self.converter = Converter(error)
        self.runner = create_autospec(ToolRunner, instance=True)
        self.flow_runner = create_autospec(ToolFlowRunner, instance=True)
        for runner in (self.runner, self.flow_runner):
            runner.run = AsyncMock(side_effect=[outcome])
        self.engine = ToolEngine(
            bindings=InMemoryCapabilityBindingCatalog(
                [CapabilityBinding(KEY, target, self.adapter, self.converter)]
            ),
            runner=self.runner,
            flow_runner=self.flow_runner,
        )

    def execute(self, intent=CapabilityIntent(KEY, "payload")):
        context = Context(capability_intent=intent)
        return asyncio.run(self.engine.execute(REQUEST, context))

    def assert_nothing_ran(self):
        self.runner.run.assert_not_called()
        self.flow_runner.run.assert_not_called()


def test_tool_engine_is_an_executor():
    assert isinstance(Scenario().engine, Executor)


# Falhas anteriores a um ToolResult


@pytest.mark.parametrize(
    "intent, code",
    [
        (None, "capability.intent_missing"),
        ("orders.lookup", "capability.invalid_intent"),
        (CapabilityIntent("", "payload"), "capability.invalid_intent"),
        (CapabilityIntent("  ", "payload"), "capability.invalid_intent"),
        (CapabilityIntent(None, "payload"), "capability.invalid_intent"),
        (CapabilityIntent([], "payload"), "capability.invalid_intent"),
        (CapabilityIntent("missing", "payload"), "capability.binding_not_found"),
    ],
)
def test_failures_before_a_tool_result_skip_the_binding(intent, code):
    scenario = Scenario()

    result = scenario.execute(intent)

    assert isinstance(result, ControlledFailureResult)
    assert result.code == code
    assert scenario.adapter.payloads == []
    assert scenario.converter.received == []
    scenario.assert_nothing_ran()


# Despacho e conversão


def test_tool_target_is_dispatched_to_the_tool_runner():
    scenario = Scenario(ToolTarget("orders.get"))
    payload = object()

    result = scenario.execute(CapabilityIntent(KEY, payload))

    assert result == SuccessResult("Pedido enviado.")
    assert scenario.adapter.payloads == [payload]
    scenario.runner.run.assert_awaited_once_with("orders.get", scenario.parameters)
    scenario.flow_runner.run.assert_not_called()


def test_flow_target_is_dispatched_to_the_flow_runner():
    scenario = Scenario(ToolFlowTarget(FLOW))

    result = scenario.execute()

    assert result == SuccessResult("Pedido enviado.")
    scenario.flow_runner.run.assert_awaited_once_with(FLOW, scenario.parameters)
    scenario.runner.run.assert_not_called()


@pytest.mark.parametrize("outcome", [SUCCESS, FAILURE], ids=["success", "failure"])
@pytest.mark.parametrize("target", TARGETS, ids=TARGET_IDS)
def test_every_tool_result_goes_through_the_converter(target, outcome):
    scenario = Scenario(target, outcome)

    scenario.execute()

    assert len(scenario.converter.received) == 1
    assert scenario.converter.received[0] is outcome


@pytest.mark.parametrize(
    "code",
    [
        "tool.busy",
        "invocation.tool_not_found",
        "tool_flow.parameter_resolution_failed",
    ],
)
def test_failure_code_is_preserved_by_the_conversion(code):
    scenario = Scenario(outcome=ToolFailureResult(code, "Detalhe.", retryable=False))

    assert scenario.execute() == ControlledFailureResult("Indisponível.", code=code)


@pytest.mark.parametrize("target", TARGETS, ids=TARGET_IDS)
def test_adaptation_failure_is_converted_without_execution(target):
    scenario = Scenario(target, adapted=ADAPTATION_FAILURE)

    result = scenario.execute()

    assert result == ControlledFailureResult(
        "Indisponível.", code="invocation.invalid_parameters"
    )
    assert scenario.converter.received == [ADAPTATION_FAILURE]
    scenario.assert_nothing_ran()


# Exceções


@pytest.mark.parametrize("error", [RuntimeError("falha"), ToolContractError("falha")])
@pytest.mark.parametrize("target", TARGETS, ids=TARGET_IDS)
def test_execution_exception_propagates_without_conversion(target, error):
    scenario = Scenario(target, outcome=error)

    with pytest.raises(type(error)) as caught:
        scenario.execute()

    assert caught.value is error
    assert scenario.converter.received == []


def test_adapter_exception_propagates():
    error = RuntimeError("falha")
    scenario = Scenario(adapted=error)

    with pytest.raises(RuntimeError) as caught:
        scenario.execute()

    assert caught.value is error
    scenario.assert_nothing_ran()


def test_converter_exception_propagates():
    error = RuntimeError("falha")

    with pytest.raises(RuntimeError) as caught:
        Scenario(error=error).execute()

    assert caught.value is error


# Isolamento


def test_tool_engine_depends_only_on_approved_contracts():
    tree = ast.parse(Path(tool_engine.__file__).read_text(encoding="utf-8"))
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module.startswith("core")
    }

    # A matriz reserva ToolInvocationPort aos Business Modules.
    assert imports == {
        "core.application.executor",
        "core.domain.capability",
        "core.domain.context",
        "core.domain.request",
        "core.domain.result",
        "core.tools.capabilities",
        "core.tools.contracts",
        "core.tools.flows",
        "core.tools.runner",
    }
    assert not hasattr(tool_engine, "ToolInvocationPort")
