from collections.abc import Iterable

from infrastructure.data.validation import validate_order_id
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


class InMemoryOrderRepository(IOrderRepository):
    """Pedidos fixos, recebidos na construção; destinado a testes (ADR-034)."""

    def __init__(self, orders: Iterable[Order] = ()) -> None:
        self._orders: dict[str, Order] = {}

        for order in orders:
            if not isinstance(order, Order):
                raise TypeError("Orders must be instances of Order.")

            if order.order_id in self._orders:
                raise ValueError("Orders cannot repeat an order_id.")

            self._orders[order.order_id] = order

    async def find_by_id(self, order_id: str) -> Order | None:
        validate_order_id(order_id)

        return self._orders.get(order_id)
