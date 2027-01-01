import pytest

from infrastructure.data.validation import validate_order_id, validate_stored_order
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order


@pytest.mark.parametrize("text", ["A-10", " 8 ", "ação ☃", "\U0001f600", "a\0b"])
def test_representable_text_is_accepted(text):
    validate_order_id(text)
    validate_stored_order(Order(order_id=text, status=text))


@pytest.mark.parametrize(
    "order",
    [
        Order(order_id="sigiloso\ud800", status="enviado"),
        Order(order_id="A-10", status="sigiloso\ud800"),
    ],
    ids=["order_id", "status"],
)
def test_each_field_of_a_stored_order_is_validated(order):
    with pytest.raises(OrderRepositoryError) as error:
        validate_stored_order(order)

    # A UnicodeEncodeError conteria o texto.
    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "sigiloso" not in str(error.value)
