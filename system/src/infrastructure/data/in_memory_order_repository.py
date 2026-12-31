from collections.abc import Iterable

from infrastructure.data.validation import validate_order_id, validate_stored_order
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


class InMemoryOrderRepository(IOrderRepository):
    """Pedidos fixos, recebidos na construção; destinado a testes (ADR-034).

    Como no Provider SQLite, os registros são validados somente ao serem consultados:
    um pedido inválido ou repetido não impede a consulta aos demais.
    """

    def __init__(self, orders: Iterable[Order] = ()) -> None:
        self._orders: dict[str, tuple[Order, ...]] = {}

        for order in orders:
            if not isinstance(order, Order):
                raise TypeError("Orders must be instances of Order.")

            same_id = self._orders.get(order.order_id, ())
            self._orders[order.order_id] = (*same_id, order)

    async def find_by_id(self, order_id: str) -> Order | None:
        validate_order_id(order_id)

        orders = self._orders.get(order_id, ())

        if not orders:
            return None

        if len(orders) > 1:
            raise OrderRepositoryError("Stored order is not unique.")

        (order,) = orders
        validate_stored_order(order)

        return order
