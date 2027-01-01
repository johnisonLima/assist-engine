from dataclasses import FrozenInstanceError, fields, replace
from typing import get_type_hints

import pytest

from modules.orders.order import Order


ORDER = Order(order_id="A-10", status="enviado")
FIELDS = ["order_id", "status"]


def test_order_has_only_the_approved_required_fields():
    assert [field.name for field in fields(Order)] == FIELDS
    assert get_type_hints(Order) == {"order_id": str, "status": str}

    for name in FIELDS:
        with pytest.raises(TypeError):
            Order(**{name: "valor"})


def test_order_preserves_the_received_values():
    order = Order(order_id=" 007 ", status=" Em trânsito ")

    assert order.order_id == " 007 "
    assert order.status == " Em trânsito "


@pytest.mark.parametrize("name", FIELDS)
@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_order_rejects_empty_text(name, value):
    with pytest.raises(ValueError, match=name):
        replace(ORDER, **{name: value})


@pytest.mark.parametrize("name", FIELDS)
@pytest.mark.parametrize("value", [None, 10, b"bytes"])
def test_order_rejects_non_textual_values(name, value):
    with pytest.raises(TypeError, match=name):
        replace(ORDER, **{name: value})


@pytest.mark.parametrize("name", FIELDS)
def test_order_is_immutable(name):
    with pytest.raises(FrozenInstanceError):
        setattr(ORDER, name, "outro")


def test_order_is_compared_by_value():
    assert ORDER == Order(order_id="A-10", status="enviado")
    assert ORDER != replace(ORDER, status="entregue")
