import asyncio

import pytest

from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from modules.orders.order import Order


ORDER = Order(order_id="A-10", status="enviado")


def test_repository_without_orders_finds_nothing():
    assert asyncio.run(InMemoryOrderRepository().find_by_id("A-10")) is None


def test_later_changes_to_the_received_collection_have_no_effect():
    orders = [ORDER]
    repository = InMemoryOrderRepository(orders)
    orders.clear()

    assert asyncio.run(repository.find_by_id("A-10")) is ORDER


def test_repeated_identifier_is_rejected_without_exposing_it():
    with pytest.raises(ValueError) as error:
        InMemoryOrderRepository([ORDER, Order(order_id="A-10", status="pago")])

    assert "A-10" not in str(error.value)


def test_only_orders_are_accepted():
    with pytest.raises(TypeError):
        InMemoryOrderRepository([("A-10", "enviado")])
