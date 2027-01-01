"""Consulta de pedido, da mensagem à resposta, sobre os dois Providers."""

import asyncio
import logging
import sqlite3
from contextlib import closing

import pytest

import composition_root
from composition_root import (
    ConversationMemory,
    compose_application,
    compose_order_lookup,
    compose_tools,
)
from core.application.executor import Executor
from core.domain.capability import CapabilityIntent
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import (
    ControlledFailureResult,
    NegativeResult,
    SuccessResult,
)
from core.pipeline.response_builder import ResponseBuilder
from core.tools.capabilities import ToolTarget
from core.tools.contracts import ToolFailureResult, ToolSuccessResult
from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.data.sqlite_order_repository import SQLiteOrderRepository
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider
from infrastructure.tools.order_lookup_capability import (
    ORDER_LOOKUP,
    OrderLookupParameterAdapter,
    OrderLookupPayload,
    OrderLookupResultConverter,
)
from infrastructure.tools.order_lookup_tool import OrderLookupData, OrderLookupTool
from modules.orders.order import Order


ORDERS = (
    Order("7", "enviado"),
    Order("Ação-8", "em separação"),
    # Repetido: falha conhecida real, igual nos dois Providers.
    Order("repetido", "status-sigiloso"),
    Order("repetido", "outro-sigiloso"),
)
FAILURE = "Não foi possível consultar o pedido."


def in_memory_repository(tmp_path):
    return InMemoryOrderRepository(ORDERS)


def sqlite_repository(tmp_path):
    path = tmp_path / "orders.db"
    with closing(sqlite3.connect(path)) as connection, connection:
        # Sem chave primária, para admitir o registro repetido.
        connection.execute("CREATE TABLE orders (order_id TEXT, status TEXT)")
        connection.executemany(
            "INSERT INTO orders VALUES (?, ?)",
            [(order.order_id, order.status) for order in ORDERS],
        )
    return SQLiteOrderRepository(path)


@pytest.fixture(params=[in_memory_repository, sqlite_repository])
def repository(request, tmp_path):
    return request.param(tmp_path)


class PrefixRecognizer:
    """Substituto determinístico: não há reconhecedor de produção."""

    def recognize(self, request, context):
        prefix, separator, order_id = request.message.content.partition(":")
        if prefix != "pedido" or not separator:
            return None
        return CapabilityIntent(ORDER_LOOKUP, OrderLookupPayload(order_id))


class FallbackExecutor(Executor):
    async def execute(self, request, context):
        return SuccessResult("Resposta do fallback")


@pytest.fixture
def results(monkeypatch):
    """Results entregues ao ResponseBuilder real."""
    received = []

    class SpyResponseBuilder(ResponseBuilder):
        def build(self, result):
            received.append(result)
            return super().build(result)

    monkeypatch.setattr(composition_root, "ResponseBuilder", SpyResponseBuilder)
    return received


def compose(repository, memory=None):
    lookup = compose_order_lookup(repository)
    return compose_application(
        fallback_executor=FallbackExecutor(),
        tools=[lookup.tool],
        bindings=[lookup.binding],
        recognizers=[PrefixRecognizer()],
        memory=memory,
    )


async def ask(application, text, conversation_id=None):
    request = Request(message=Message(content=text, role=MessageRole.USER))
    response = await application.orchestrator.process(request, conversation_id)
    return response.content


# Fluxo ponta a ponta


@pytest.mark.parametrize(
    ("order_id", "content"),
    [("7", "Pedido 7: enviado"), ("Ação-8", "Pedido Ação-8: em separação")],
)
def test_found_order_is_answered(repository, results, order_id, content):
    assert asyncio.run(ask(compose(repository), f"pedido:{order_id}")) == content
    assert results == [SuccessResult(content)]


@pytest.mark.parametrize("order_id", ["8", " 7", "ação-8"])
def test_absent_order_is_answered_without_failure(repository, results, order_id):
    content = asyncio.run(ask(compose(repository), f"pedido:{order_id}"))

    assert content == "Pedido não encontrado."
    assert results == [NegativeResult(content)]


@pytest.mark.parametrize("order_id", ["repetido", "\ud800"], ids=["repeated", "utf-8"])
def test_known_repository_failure_is_controlled(
    repository, results, caplog, order_id
):
    caplog.set_level(logging.DEBUG)

    assert asyncio.run(ask(compose(repository), f"pedido:{order_id}")) == FAILURE
    assert results == [ControlledFailureResult(FAILURE, code="orders.lookup_failed")]
    assert "sigiloso" not in caplog.text


def test_missing_database_is_controlled_and_not_created(tmp_path, results):
    path = tmp_path / "ausente.db"

    content = asyncio.run(ask(compose(SQLiteOrderRepository(path)), "pedido:7"))

    assert content == FAILURE
    assert results == [ControlledFailureResult(FAILURE, code="orders.lookup_failed")]
    assert not path.exists()


def test_unexpected_exception_propagates(repository, results, monkeypatch):
    error = RuntimeError("inesperada")

    async def broken(self, order_id):
        raise error

    monkeypatch.setattr(type(repository), "find_by_id", broken)

    with pytest.raises(RuntimeError) as raised:
        asyncio.run(ask(compose(repository), "pedido:7"))

    assert raised.value is error
    assert results == []


@pytest.mark.parametrize("order_id", ["", "  "], ids=["empty", "blank"])
def test_invalid_identifier_never_reaches_the_repository(
    repository, results, monkeypatch, order_id
):
    async def unreachable(self, order_id):
        raise AssertionError("the repository must not be called")

    monkeypatch.setattr(type(repository), "find_by_id", unreachable)

    assert asyncio.run(ask(compose(repository), f"pedido:{order_id}")) == FAILURE
    assert [result.code for result in results] == ["invocation.invalid_parameters"]


@pytest.mark.parametrize("order_id", ["", "   ", "\n\t"], ids=repr)
def test_tool_engine_refuses_the_identifier_without_executing_the_tool(
    repository, results, monkeypatch, order_id
):
    """O adapter converte o payload; quem recusa é o ToolRunner."""
    adapted, executions = [], []
    adapt = OrderLookupParameterAdapter.adapt

    def spy(self, payload):
        adapted.append(adapt(self, payload))
        return adapted[-1]

    async def unreachable(self, parameters):
        executions.append(parameters)

    monkeypatch.setattr(OrderLookupParameterAdapter, "adapt", spy)
    monkeypatch.setattr(OrderLookupTool, "execute", unreachable)

    assert asyncio.run(ask(compose(repository), f"pedido:{order_id}")) == FAILURE
    assert adapted == [{"order_id": order_id}]
    assert executions == []
    assert results == [
        ControlledFailureResult(FAILURE, code="invocation.invalid_parameters")
    ]


def test_other_messages_use_the_fallback(repository):
    assert asyncio.run(ask(compose(repository), "bom dia")) == "Resposta do fallback"


def test_providers_are_interchangeable(tmp_path, results):
    """O mesmo roteiro tem os mesmos resultados, trocando apenas o Provider."""
    script = ["7", "Ação-8", "ausente", "repetido", "", "\ud800"]
    outcomes = []

    for create in (in_memory_repository, sqlite_repository):
        application = compose(create(tmp_path))
        for order_id in script:
            asyncio.run(ask(application, f"pedido:{order_id}"))
        outcomes.append(results.copy())
        results.clear()

    assert len(outcomes[0]) == len(script)
    assert outcomes[0] == outcomes[1]


def test_invocation_port_uses_the_same_tool(repository):
    port = compose(repository).tool_invocation_port

    async def scenario():
        return [
            await port.invoke("orders.lookup", {"order_id": order_id})
            for order_id in ("7", "ausente", "repetido")
        ]

    assert asyncio.run(scenario()) == [
        ToolSuccessResult(OrderLookupData(ORDERS[0])),
        ToolSuccessResult(OrderLookupData(None)),
        ToolFailureResult(
            "orders.lookup_failed", "Order lookup failed.", retryable=False
        ),
    ]


def test_conversation_memory_is_independent_from_the_orders(repository):
    """Com memória, respostas válidas são gravadas e a falha não."""
    provider = InMemoryMemoryProvider()
    conversation = ConversationId("c1")
    application = compose(repository, ConversationMemory(provider, history_limit=10))

    async def scenario():
        for order_id in ("7", "ausente", "repetido"):
            await ask(application, f"pedido:{order_id}", conversation)
        return await provider.get_entries(conversation, 10)

    assert [entry.content for entry in asyncio.run(scenario())] == [
        "pedido:7",
        "Pedido 7: enviado",
        "pedido:ausente",
        "Pedido não encontrado.",
    ]


# Composition Root


def test_binding_references_the_composed_tool(repository):
    lookup = compose_order_lookup(repository)

    assert isinstance(lookup.tool, OrderLookupTool)
    assert lookup.binding.capability_key == ORDER_LOOKUP == "orders.lookup"
    assert lookup.binding.execution_target == ToolTarget(lookup.tool.tool_id)
    assert isinstance(lookup.binding.parameter_adapter, OrderLookupParameterAdapter)
    assert isinstance(lookup.binding.result_converter, OrderLookupResultConverter)


@pytest.mark.parametrize("invalid", [None, "orders.db", InMemoryOrderRepository])
def test_composition_rejects_what_is_not_a_repository(invalid):
    with pytest.raises(TypeError, match="IOrderRepository"):
        compose_order_lookup(invalid)


def test_composition_keeps_the_existing_validations(repository):
    lookup = compose_order_lookup(repository)

    with pytest.raises(ValueError, match="unregistered Tool"):
        compose_tools([], [lookup.binding])
    with pytest.raises(ValueError, match="already registered"):
        compose_tools([lookup.tool, lookup.tool], [lookup.binding])
    with pytest.raises(ValueError, match="already bound"):
        compose_tools([lookup.tool], [lookup.binding, lookup.binding])
