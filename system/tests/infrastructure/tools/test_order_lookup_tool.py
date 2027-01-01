import asyncio
from dataclasses import FrozenInstanceError

import pytest

from core.tools.contracts import (
    ParameterSpec,
    RetryPolicy,
    ToolFailureResult,
    ToolSuccessResult,
)
from core.tools.metadata import read_tool_metadata
from core.tools.registry import InMemoryToolRegistry
from core.tools.runner import ToolRunner
from infrastructure.tools.order_lookup_tool import (
    NON_BLANK_TEXT,
    OrderLookupData,
    OrderLookupTool,
)
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


ORDER = Order(order_id="pedido-sigiloso", status="status-sigiloso")
RETRY = RetryPolicy(enabled=True, max_attempts=3)


class FakeRepository(IOrderRepository):
    def __init__(self, outcome: Order | BaseException | None) -> None:
        self.outcome = outcome
        self.received: list[object] = []

    async def find_by_id(self, order_id: str) -> Order | None:
        self.received.append(order_id)
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def execute(repository, order_id=ORDER.order_id):
    return asyncio.run(OrderLookupTool(repository).execute({"order_id": order_id}))


def run(repository, parameters, policy=None):
    """Executa pelo ToolRunner real, como nos dois caminhos do subsistema."""
    registry = InMemoryToolRegistry()
    registry.register(OrderLookupTool(repository))
    return asyncio.run(ToolRunner(registry).run("orders.lookup", parameters, policy))


def test_found_order_is_returned_in_the_data():
    assert execute(FakeRepository(ORDER)) == ToolSuccessResult(OrderLookupData(ORDER))


def test_absent_order_is_an_explicit_success():
    result = execute(FakeRepository(None))

    assert result == ToolSuccessResult(OrderLookupData(order=None))
    # `data=None` significaria ausência de dados estruturados.
    assert result != ToolSuccessResult(None)


@pytest.mark.parametrize("order_id", ["7", " 7 ", "Ação-É", "'; DROP TABLE orders"])
def test_identifier_reaches_the_repository_unchanged(order_id):
    repository = FakeRepository(None)

    execute(repository, order_id)

    assert repository.received == [order_id]


def test_tool_does_not_repeat_the_validation_of_the_runner():
    # `execute` pressupõe parâmetros validados: a regra existe só no contrato.
    repository = FakeRepository(None)

    execute(repository, "")

    assert repository.received == [""]


def test_known_failure_is_controlled_and_carries_no_details():
    cause = RuntimeError("/dados/sigiloso.db")
    error = OrderRepositoryError("pedido-sigiloso status-sigiloso")
    error.__cause__ = cause

    result = execute(FakeRepository(error))

    assert result == ToolFailureResult(
        code="orders.lookup_failed", message="Order lookup failed.", retryable=False
    )
    assert "sigiloso" not in repr(result)


@pytest.mark.parametrize(
    "error",
    [RuntimeError("x"), ValueError("x"), TypeError("x"), asyncio.CancelledError()],
    ids=lambda error: type(error).__name__,
)
def test_unexpected_exceptions_propagate_unchanged(error):
    async def scenario():
        # Capturada dentro do loop: `asyncio.run` recria o cancelamento.
        with pytest.raises(type(error)) as raised:
            await OrderLookupTool(FakeRepository(error)).execute({"order_id": "7"})
        return raised.value

    assert asyncio.run(scenario()) is error


def test_declared_metadata():
    metadata = read_tool_metadata(OrderLookupTool(FakeRepository(None)))

    assert metadata.tool_id == "orders.lookup"
    assert metadata.parameters_spec == (
        ParameterSpec("order_id", str, required=True, constraints=(NON_BLANK_TEXT,)),
    )
    assert metadata.is_retry_safe is True
    assert metadata.retry_policy == RetryPolicy()
    assert metadata.retry_policy.enabled is False


@pytest.mark.parametrize("policy", [None, RETRY], ids=["default", "enabled"])
def test_known_failure_is_never_repeated(policy):
    repository = FakeRepository(OrderRepositoryError("x"))

    result = run(repository, {"order_id": "7"}, policy)

    assert result.code == "orders.lookup_failed"
    assert repository.received == ["7"]


@pytest.mark.parametrize(
    "parameters",
    [
        {},
        {"order_id": 7},
        {"order_id": None},
        {"order_id": b"sigiloso"},
        {"order_id": "7", "status": "x"},
        {"order_id": ""},
        {"order_id": "   "},
        {"order_id": "\n\t"},
    ],
    ids=repr,
)
def test_invalid_parameters_are_refused_before_the_tool(monkeypatch, parameters):
    repository = FakeRepository(ORDER)
    executions = []

    async def unreachable(self, received):
        executions.append(received)

    monkeypatch.setattr(OrderLookupTool, "execute", unreachable)

    result = run(repository, parameters, RETRY)

    assert result.code == "invocation.invalid_parameters"
    assert result.retryable is False
    assert "sigiloso" not in result.message
    assert executions == []
    assert repository.received == []


@pytest.mark.parametrize("order_id", ["7", " 7 ", "Ação-É"])
def test_valid_identifier_passes_the_contract_unchanged(order_id):
    repository = FakeRepository(ORDER)

    result = run(repository, {"order_id": order_id})

    assert result == ToolSuccessResult(OrderLookupData(ORDER))
    assert repository.received == [order_id]


def test_data_is_immutable_and_requires_an_explicit_absence():
    with pytest.raises(FrozenInstanceError):
        OrderLookupData(ORDER).order = None
    with pytest.raises(TypeError):
        OrderLookupData()
