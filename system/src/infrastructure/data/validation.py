"""Validação comum aos Providers de pedidos.

Texto sem representação em UTF-8 é uma falha do acesso, conforme `IOrderRepository`;
por isso a regra está aqui, e não no modelo `Order`.
"""

from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order


def validate_order_id(order_id: object) -> None:
    if not isinstance(order_id, str):
        raise TypeError("Order order_id must be text.")

    if not order_id.strip():
        raise ValueError("Order order_id cannot be empty.")

    # Levantada fora do `except`: a UnicodeEncodeError carrega o texto completo e
    # não pode ser encadeada como causa ou contexto.
    if not _is_utf8_encodable(order_id):
        raise OrderRepositoryError("Order lookup text is not valid UTF-8.")


def validate_stored_order(order: Order) -> None:
    """Aplicada ao registro consultado, antes de devolvê-lo."""
    if not (_is_utf8_encodable(order.order_id) and _is_utf8_encodable(order.status)):
        raise OrderRepositoryError("Stored order is invalid.")


def _is_utf8_encodable(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
