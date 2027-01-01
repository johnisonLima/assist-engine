import inspect

import pytest

from core.domain.result import (
    ControlledFailureResult,
    NegativeResult,
    SuccessResult,
)
from core.tools.contracts import ToolFailureResult, ToolSuccessResult
from infrastructure.tools.order_lookup_capability import (
    OrderLookupParameterAdapter,
    OrderLookupPayload,
    OrderLookupResultConverter,
)
from infrastructure.tools.order_lookup_tool import OrderLookupData, OrderLookupTool
from modules.orders.order import Order


adapt = OrderLookupParameterAdapter().adapt
convert = OrderLookupResultConverter().convert


# ParameterAdapter


@pytest.mark.parametrize("order_id", ["7", " 7 ", "Ação-É"])
def test_payload_becomes_the_parameters_declared_by_the_tool(order_id):
    parameters = adapt(OrderLookupPayload(order_id))

    assert parameters == {"order_id": order_id}
    assert set(parameters) == {spec.name for spec in OrderLookupTool.parameters_spec}


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "sigiloso",
        {"order_id": "sigiloso"},
        Order("sigiloso", "sigiloso"),
    ],
    ids=repr,
)
def test_invalid_payload_is_an_invocation_failure(payload):
    result = adapt(payload)

    assert isinstance(result, ToolFailureResult)
    assert result.code == "invocation.invalid_parameters"
    assert result.retryable is False
    assert "sigiloso" not in result.message


@pytest.mark.parametrize("order_id", [None, 7, b"x", "", " \t\n"], ids=repr)
def test_adapter_leaves_the_identifier_to_the_contract_of_the_tool(order_id):
    # A regra existe em um único lugar: a recusa é do ToolRunner.
    assert adapt(OrderLookupPayload(order_id)) == {"order_id": order_id}


def test_adapter_is_synchronous_deterministic_and_has_no_dependencies():
    payload = OrderLookupPayload("7")

    assert not inspect.iscoroutinefunction(OrderLookupParameterAdapter.adapt)
    assert vars(OrderLookupParameterAdapter()) == {}
    assert adapt(payload) == adapt(payload)


# ToolResultConverter


def test_found_order_becomes_success():
    result = convert(ToolSuccessResult(OrderLookupData(Order("7", "enviado"))))

    assert result == SuccessResult(content="Pedido 7: enviado")


def test_absent_order_becomes_a_valid_negative_result():
    result = convert(ToolSuccessResult(OrderLookupData(order=None)))

    assert result == NegativeResult(content="Pedido não encontrado.")


@pytest.mark.parametrize(
    "code",
    ["orders.lookup_failed", "invocation.invalid_parameters"],
)
def test_failure_keeps_the_code_and_hides_the_technical_message(code):
    result = convert(ToolFailureResult(code, "host=10.0.0.1", retryable=False))

    assert result == ControlledFailureResult(
        content="Não foi possível consultar o pedido.", code=code
    )


@pytest.mark.parametrize(
    "result",
    [
        None,
        "sigiloso",
        OrderLookupData(None),
        ToolSuccessResult(),
        ToolSuccessResult({"order": "sigiloso"}),
        ToolSuccessResult(Order("sigiloso", "sigiloso")),
    ],
    ids=repr,
)
def test_unexpected_result_is_a_contract_error_without_data(result):
    with pytest.raises(TypeError) as error:
        convert(result)

    assert "sigiloso" not in str(error.value)
