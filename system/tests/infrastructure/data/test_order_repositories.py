"""Comportamento observável exigido de todo `IOrderRepository` (ADR-034)."""

import asyncio
import sqlite3
from contextlib import closing

import pytest

from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.data.sqlite_order_repository import SQLiteOrderRepository
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


ORDERS = (
    Order(order_id="A-10", status="enviado"),
    Order(order_id="a-11", status=" Em trânsito ☃ "),
    Order(order_id="007", status="entregue"),
    Order(order_id=" 8 ", status="pago"),
    Order(order_id="ação", status="enviado"),
    Order(order_id="com\0nulo", status="linha 1\nlinha 2"),
    Order(order_id="' OR 1=1 --", status="cancelado"),
)


@pytest.fixture(params=["in_memory", "sqlite"])
def repository(request, tmp_path) -> IOrderRepository:
    if request.param == "in_memory":
        return InMemoryOrderRepository(ORDERS)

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


def find(repository: IOrderRepository, order_id: object) -> Order | None:
    return asyncio.run(repository.find_by_id(order_id))


def test_provider_implements_the_domain_contract(repository):
    assert isinstance(repository, IOrderRepository)


@pytest.mark.parametrize("order", ORDERS, ids=lambda order: ascii(order.order_id))
def test_existing_order_is_returned_without_changes(repository, order):
    found = find(repository, order.order_id)

    assert type(found) is Order
    assert found == order


@pytest.mark.parametrize(
    "order_id",
    ["ausente", "a-10", "A-11", "A-1", "A-10 ", "7", "8", "com", "A-1_", "%", "*"],
)
def test_absent_order_is_none_and_the_comparison_is_exact(repository, order_id):
    assert find(repository, order_id) is None


def test_composed_and_decomposed_text_are_different_identifiers(repository):
    assert find(repository, "ac\u0327a\u0303o") is None


@pytest.mark.parametrize("order_id", [None, 7, b"A-10", ["A-10"]])
def test_non_textual_identifier_is_an_invalid_argument(repository, order_id):
    with pytest.raises(TypeError):
        find(repository, order_id)


@pytest.mark.parametrize("order_id", ["", "   ", "\n\t"])
def test_empty_identifier_is_an_invalid_argument(repository, order_id):
    with pytest.raises(ValueError):
        find(repository, order_id)


def test_identifier_without_utf8_representation_is_a_failure(repository):
    with pytest.raises(OrderRepositoryError) as error:
        find(repository, "sigiloso\ud800")

    # A UnicodeEncodeError conteria o identificador.
    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "sigiloso" not in str(error.value)


def test_repeated_and_concurrent_lookups_are_independent(repository):
    async def run() -> list[Order | None]:
        return await asyncio.gather(
            *(repository.find_by_id(order.order_id) for order in ORDERS * 3),
            repository.find_by_id("ausente"),
        )

    assert asyncio.run(run()) == [*ORDERS * 3, None]
