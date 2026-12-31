"""Validação de argumentos comum aos Providers de pedidos."""

from modules.orders.exceptions import OrderRepositoryError


def validate_order_id(order_id: object) -> None:
    if not isinstance(order_id, str):
        raise TypeError("Order order_id must be text.")

    if not order_id.strip():
        raise ValueError("Order order_id cannot be empty.")

    # Levantada fora do `except`: a UnicodeEncodeError carrega o texto completo e
    # não pode ser encadeada como causa ou contexto.
    if not is_utf8_encodable(order_id):
        raise OrderRepositoryError("Order lookup text is not valid UTF-8.")


def is_utf8_encodable(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
