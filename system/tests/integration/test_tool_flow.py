"""Fluxo completo com Tools, montado pelo Composition Root."""

import asyncio
from dataclasses import dataclass, fields

import pytest

import composition_root
from composition_root import compose_application, compose_tools
from core.application.executor import Executor
from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.response import Response
from core.domain.result import ControlledFailureResult, SuccessResult
from core.tools.capabilities import CapabilityBinding, ToolFlowTarget, ToolTarget
from core.tools.contracts import (
    ParameterSpec,
    RetryPolicy,
    ToolFailureResult,
    ToolSuccessResult,
)
from core.tools.flows import FromInput, FromStep, ToolFlow, ToolFlowStep
from core.tools.metadata import ToolContractError
from core.tools.runner import ToolRunner


@dataclass(frozen=True)
class OrderQuery:
    number: int


class FakeTool:
    is_retry_safe = False
    retry_policy = RetryPolicy()

    def __init__(self, tool_id, parameter, respond):
        self.tool_id = tool_id
        self.parameters_spec = (ParameterSpec(parameter, int),)
        self.parameter = parameter
        self.respond = respond
        self.received = []

    async def execute(self, parameters):
        value = parameters[self.parameter]
        self.received.append(value)
        await asyncio.sleep(0)
        return self.respond(value)


def find_order(number):
    if number == 500:
        return ToolFailureResult("orders.offline", "host=10.0.0.1", retryable=False)
    if number == 404:
        # Sucesso sem o campo exigido pela etapa seguinte do fluxo.
        return ToolSuccessResult({"status": "desconhecido"})
    return ToolSuccessResult({"status": "enviado", "customer": number + 1})


class KeywordRecognizer:
    def __init__(self, keyword, key):
        self.keyword = keyword
        self.key = key

    def recognize(self, request, context):
        words = request.message.content.split()
        if self.keyword not in words:
            return None
        return CapabilityIntent(self.key, OrderQuery(int(words[-1])))


class OrderAdapter:
    def adapt(self, payload):
        return {"number": payload.number}


class Converter:
    def __init__(self, field):
        self.field = field
        self.results = []

    def convert(self, result):
        if isinstance(result, ToolFailureResult):
            converted = ControlledFailureResult("Tente mais tarde.", code=result.code)
        else:
            converted = SuccessResult(f"Resultado: {result.data[self.field]}")
        self.results.append(converted)
        return converted


class FallbackExecutor(Executor):
    async def execute(self, request, context):
        assert context.capability_intent is None
        return SuccessResult("Resposta do fallback")


STATUS = CapabilityKey("orders.status")
CONTACT = CapabilityKey("orders.contact")
CONTACT_FLOW = ToolFlow(
    "orders.contact",
    (
        ToolFlowStep("order", "orders.get", {"number": FromInput("number")}),
        ToolFlowStep(
            "customer", "customers.get", {"id": FromStep("order", "customer")}
        ),
    ),
)


class Scenario:
    def __init__(self):
        self.orders = FakeTool("orders.get", "number", find_order)
        self.customers = FakeTool(
            "customers.get", "id", lambda id_: ToolSuccessResult({"email": f"c{id_}@x"})
        )
        self.status_converter = Converter("status")
        self.contact_converter = Converter("email")
        self.tools = [self.orders, self.customers]
        self.bindings = [
            CapabilityBinding(
                STATUS, ToolTarget("orders.get"), OrderAdapter(), self.status_converter
            ),
            CapabilityBinding(
                CONTACT,
                ToolFlowTarget(CONTACT_FLOW),
                OrderAdapter(),
                self.contact_converter,
            ),
        ]
        self.recognizers = [
            KeywordRecognizer("status", STATUS),
            KeywordRecognizer("contato", CONTACT),
        ]

    def compose(self):
        return compose_application(
            fallback_executor=FallbackExecutor(),
            tools=self.tools,
            bindings=self.bindings,
            recognizers=self.recognizers,
        )

    def process(self, text):
        request = Request(message=Message(content=text, role=MessageRole.USER))
        return asyncio.run(self.compose().orchestrator.process(request))


# Fluxo ponta a ponta


def test_request_is_answered_by_an_individual_tool():
    scenario = Scenario()

    assert scenario.process("status 7").content == "Resultado: enviado"
    assert scenario.orders.received == [7]
    assert scenario.customers.received == []


def test_request_is_answered_by_a_flow_with_multiple_steps():
    scenario = Scenario()

    assert scenario.process("contato 7").content == "Resultado: c8@x"
    assert scenario.orders.received == [7]
    assert scenario.customers.received == [8]


def test_controlled_tool_failure_becomes_a_safe_response():
    scenario = Scenario()

    response = scenario.process("status 500")

    assert response.content == "Tente mais tarde."
    assert scenario.status_converter.results[0].code == "orders.offline"


def test_flow_resolution_failure_stops_the_flow_and_is_converted():
    scenario = Scenario()

    response = scenario.process("contato 404")

    assert response.content == "Tente mais tarde."
    assert scenario.customers.received == []
    assert (
        scenario.contact_converter.results[0].code
        == "tool_flow.parameter_resolution_failed"
    )


def test_request_without_intent_uses_the_fallback():
    scenario = Scenario()

    assert scenario.process("bom dia").content == "Resposta do fallback"
    assert scenario.orders.received == []


def test_multiple_intents_are_ambiguous_and_run_no_tool(monkeypatch):
    executed = []

    class SpyExecutor(composition_root.AmbiguousIntentExecutor):
        async def execute(self, request, context):
            executed.append(await super().execute(request, context))
            return executed[-1]

    monkeypatch.setattr(composition_root, "AmbiguousIntentExecutor", SpyExecutor)
    scenario = Scenario()

    response = scenario.process("status contato 7")

    assert [result.code for result in executed] == ["decision.ambiguous_intent"]
    assert response.content == executed[0].content
    assert scenario.orders.received == []


@pytest.mark.parametrize("text", ["status 7", "status 500", "status contato 7", "oi"])
def test_response_does_not_expose_the_result_classification(text):
    response = Scenario().process(text)

    assert type(response) is Response
    assert {field.name for field in fields(response)} == {"content", "id"}
    for internal in ("orders.offline", "decision.ambiguous_intent", "10.0.0.1"):
        assert internal not in response.content


# Composition Root


def test_every_path_shares_a_single_tool_runner(monkeypatch):
    created = []

    class SpyRunner(ToolRunner):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.tool_ids = []
            created.append(self)

        async def run(self, tool_id, *args, **kwargs):
            self.tool_ids.append(tool_id)
            return await super().run(tool_id, *args, **kwargs)

    monkeypatch.setattr(composition_root, "ToolRunner", SpyRunner)
    application = Scenario().compose()

    async def use_every_path():
        for text in ("status 1", "contato 2"):
            message = Message(content=text, role=MessageRole.USER)
            await application.orchestrator.process(Request(message=message))
        port = application.tool_invocation_port
        return await port.invoke("orders.get", {"number": 3})

    result = asyncio.run(use_every_path())

    assert result == ToolSuccessResult({"status": "enviado", "customer": 4})
    assert len(created) == 1
    assert created[0].tool_ids == [
        "orders.get",
        "orders.get",
        "customers.get",
        "orders.get",
    ]


def test_composition_without_tools_uses_only_the_fallback():
    application = compose_application(fallback_executor=FallbackExecutor())
    request = Request(message=Message(content="oi", role=MessageRole.USER))

    response = asyncio.run(application.orchestrator.process(request))

    assert response.content == "Resposta do fallback"


@pytest.mark.parametrize("missing", ["orders.get", "customers.get"])
def test_composition_rejects_flow_with_unregistered_tool(missing):
    scenario = Scenario()
    tools = [tool for tool in scenario.tools if tool.tool_id != missing]

    with pytest.raises(ValueError, match=missing):
        compose_tools(tools, [scenario.bindings[1]])


def test_composition_rejects_target_with_unregistered_tool():
    with pytest.raises(ValueError, match="orders.get"):
        compose_tools([], [Scenario().bindings[0]])


def test_composition_rejects_duplicates_and_invalid_tools():
    scenario = Scenario()
    invalid = FakeTool("", "number", find_order)

    with pytest.raises(ValueError):
        compose_tools([*scenario.tools, scenario.orders], [])
    with pytest.raises(ValueError):
        compose_tools(scenario.tools, [*scenario.bindings, scenario.bindings[0]])
    with pytest.raises(ToolContractError):
        compose_tools([invalid], [])


def test_composition_accepts_single_use_iterables():
    scenario = Scenario()

    subsystem = compose_tools(iter(scenario.tools), iter(scenario.bindings))

    result = asyncio.run(subsystem.invocation_port.invoke("orders.get", {"number": 1}))
    assert isinstance(result, ToolSuccessResult)
