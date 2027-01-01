import asyncio
from dataclasses import replace

import pytest

from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order


ORDER = Order(order_id="A-10", status="enviado")


def test_repository_without_orders_finds_nothing():
    assert asyncio.run(InMemoryOrderRepository().find_by_id("A-10")) is None


def test_later_changes_to_the_received_collection_have_no_effect():
    orders = [ORDER]
    repository = InMemoryOrderRepository(orders)
    orders.clear()

    assert asyncio.run(repository.find_by_id("A-10")) is ORDER


@pytest.mark.parametrize(
    "orders",
    [
        [ORDER, Order(order_id="A-10", status="pago")],
        [Order(order_id="A-10", status="A-10\ud800")],
    ],
    ids=["repetido", "status"],
)
def test_invalid_orders_are_accepted_when_built_and_refused_when_consulted(orders):
    repository = InMemoryOrderRepository(orders)

    # Repetir a consulta não muda o resultado.
    for _ in range(2):
        with pytest.raises(OrderRepositoryError) as error:
            asyncio.run(repository.find_by_id("A-10"))

        assert error.value.__cause__ is None
        assert error.value.__context__ is None
        assert "A-10" not in str(error.value)


def test_order_whose_identifier_is_invalid_does_not_prevent_the_construction():
    invalid = Order(order_id="A-11\ud800", status="pago")
    repository = InMemoryOrderRepository([invalid, ORDER])

    assert asyncio.run(repository.find_by_id("A-10")) is ORDER
    with pytest.raises(OrderRepositoryError):
        asyncio.run(repository.find_by_id(invalid.order_id))


def test_lookups_change_neither_the_orders_nor_the_internal_state():
    invalid = Order(order_id="A-11", status="x\ud800")
    orders = [ORDER, invalid, invalid, Order(order_id="A-12", status="pago")]
    copies = [replace(order) for order in orders]
    repository = InMemoryOrderRepository(orders)
    before = dict(repository._orders)

    for order_id in ("A-10", "A-11", "A-12", "ausente", "A-10"):
        try:
            asyncio.run(repository.find_by_id(order_id))
        except OrderRepositoryError:
            assert order_id == "A-11"

    assert repository._orders == before
    assert orders == copies


def test_only_orders_are_accepted():
    with pytest.raises(TypeError):
        InMemoryOrderRepository([("A-10", "enviado")])
