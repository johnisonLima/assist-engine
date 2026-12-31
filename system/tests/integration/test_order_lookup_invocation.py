"""Consulta de pedido pela ToolInvocationPort real, sobre os dois Providers.

É o caminho dos Business Modules: não passa pelo `ParameterAdapter`.
"""

import asyncio
import sqlite3
from contextlib import closing

import pytest

from composition_root import compose_order_lookup, compose_tools
from core.tools.contracts import RetryPolicy, ToolFailureResult, ToolSuccessResult
from core.tools.invocation import ToolInvocationPortAdapter
from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.data.sqlite_order_repository import SQLiteOrderRepository
from infrastructure.tools.order_lookup_tool import OrderLookupData, OrderLookupTool
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order


ORDERS = (Order("7", "enviado"), Order(" 7 ", "separado"), Order("Ação-É", "entregue"))
BLANK = pytest.mark.parametrize("order_id", ["", "   ", "\n\t"], ids=repr)


def in_memory_repository(tmp_path):
    return InMemoryOrderRepository(ORDERS)


def sqlite_repository(tmp_path):
    path = tmp_path / "orders.db"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "CREATE TABLE orders "
            "(order_id TEXT NOT NULL PRIMARY KEY, status TEXT NOT NULL)"
        )
        connection.executemany(
            "INSERT INTO orders VALUES (?, ?)",
            [(order.order_id, order.status) for order in ORDERS],
        )
    return SQLiteOrderRepository(path)


@pytest.fixture(params=[in_memory_repository, sqlite_repository])
def repository(request, tmp_path):
    return request.param(tmp_path)


@pytest.fixture
def calls(repository, monkeypatch):
    """Identificadores recebidos pelo Repository real, que continua em uso."""
    received = []
    find_by_id = type(repository).find_by_id

    async def spy(self, order_id):
        received.append(order_id)
        return await find_by_id(self, order_id)

    monkeypatch.setattr(type(repository), "find_by_id", spy)
    return received


def fail_with(monkeypatch, repository, error):
    calls = []

    async def broken(self, order_id):
        calls.append(order_id)
        raise error

    monkeypatch.setattr(type(repository), "find_by_id", broken)
    return calls


def invoke(repository, order_id):
    lookup = compose_order_lookup(repository)
    port = compose_tools([lookup.tool], [lookup.binding]).invocation_port
    assert type(port) is ToolInvocationPortAdapter
    return asyncio.run(port.invoke("orders.lookup", {"order_id": order_id}))


@BLANK
def test_blank_identifier_is_an_invocation_failure(repository, calls, order_id):
    assert invoke(repository, order_id) == ToolFailureResult(
        code="invocation.invalid_parameters",
        message="Order identifier must be non-empty text.",
        retryable=False,
    )
    assert calls == []


@BLANK
def test_blank_identifier_is_not_repeated_with_retry_enabled(
    repository, calls, monkeypatch, order_id
):
    attempts = []
    execute = OrderLookupTool.execute

    async def spy(self, parameters):
        attempts.append(parameters)
        return await execute(self, parameters)

    monkeypatch.setattr(OrderLookupTool, "execute", spy)
    monkeypatch.setattr(
        OrderLookupTool, "retry_policy", RetryPolicy(enabled=True, max_attempts=3)
    )

    assert invoke(repository, order_id).code == "invocation.invalid_parameters"
    assert len(attempts) == 1
    assert calls == []


@pytest.mark.parametrize("order", ORDERS, ids=lambda order: repr(order.order_id))
def test_valid_identifier_is_looked_up_unchanged(repository, calls, order):
    result = invoke(repository, order.order_id)

    assert result == ToolSuccessResult(OrderLookupData(order))
    assert calls == [order.order_id]


def test_known_repository_failure_is_controlled(repository, monkeypatch):
    calls = fail_with(monkeypatch, repository, OrderRepositoryError("sigiloso"))

    assert invoke(repository, "7") == ToolFailureResult(
        "orders.lookup_failed", "Order lookup failed.", retryable=False
    )
    assert calls == ["7"]


@pytest.mark.parametrize("error", [RuntimeError("x"), ValueError("x")], ids=repr)
def test_unexpected_exception_propagates(repository, monkeypatch, error):
    # Um `ValueError` do Repository para um identificador válido é inesperado.
    calls = fail_with(monkeypatch, repository, error)

    with pytest.raises(type(error)) as raised:
        invoke(repository, "7")

    assert raised.value is error
    assert calls == ["7"]
