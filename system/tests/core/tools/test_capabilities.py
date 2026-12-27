import ast
from dataclasses import FrozenInstanceError, dataclass
from pathlib import Path

import pytest

from core.domain.capability import CapabilityKey
from core.domain.result import ControlledFailureResult, NegativeResult, SuccessResult
from core.tools import capabilities
from core.tools.capabilities import (
    CapabilityBinding,
    InMemoryCapabilityBindingCatalog,
    ToolFlowTarget,
    ToolTarget,
)
from core.tools.contracts import ToolFailureResult, ToolSuccessResult
from core.tools.flows import ToolFlow, ToolFlowStep


KEY = CapabilityKey("orders.lookup")
FLOW = ToolFlow("orders.flow", (ToolFlowStep("get", "orders.get", {}),))


@dataclass(frozen=True)
class OrderQuery:
    number: int


class OrderAdapter:
    def adapt(self, payload):
        if not isinstance(payload, OrderQuery):
            return ToolFailureResult(
                "invocation.invalid_parameters", "Payload incompatível.", False
            )
        return {"order_number": payload.number}


class OrderConverter:
    def convert(self, result):
        if isinstance(result, ToolFailureResult):
            return ControlledFailureResult("Consulta indisponível.", code=result.code)
        if result.data is None:
            return NegativeResult("Pedido não encontrado.")
        return SuccessResult(f"Pedido {result.data['status']}.")


def make_binding(**overrides):
    values = {
        "capability_key": KEY,
        "execution_target": ToolTarget("orders.get"),
        "parameter_adapter": OrderAdapter(),
        "result_converter": OrderConverter(),
    }
    return CapabilityBinding(**{**values, **overrides})


# ExecutionTarget e CapabilityBinding


@pytest.mark.parametrize(
    "tool_id, error",
    [("", ValueError), ("   ", ValueError), (None, TypeError), (1, TypeError)],
)
def test_tool_target_rejects_invalid_id(tool_id, error):
    with pytest.raises(error):
        ToolTarget(tool_id)


@pytest.mark.parametrize("flow", [None, "orders.flow", ToolTarget("orders.get")])
def test_flow_target_rejects_anything_but_a_flow(flow):
    with pytest.raises(TypeError):
        ToolFlowTarget(flow)


@pytest.mark.parametrize("target", [ToolTarget("orders.get"), ToolFlowTarget(FLOW)])
def test_binding_accepts_both_execution_targets(target):
    assert make_binding(execution_target=target).execution_target is target


def test_flow_target_is_immutable():
    target = ToolFlowTarget(FLOW)

    assert target.flow is FLOW
    with pytest.raises(FrozenInstanceError):
        target.flow = None


def test_binding_associates_key_target_adapter_and_converter():
    adapter, converter = OrderAdapter(), OrderConverter()

    binding = make_binding(parameter_adapter=adapter, result_converter=converter)

    assert binding.capability_key == KEY
    assert binding.execution_target == ToolTarget("orders.get")
    assert binding.parameter_adapter is adapter
    assert binding.result_converter is converter


@pytest.mark.parametrize(
    "overrides, error",
    [
        ({"capability_key": ""}, ValueError),
        ({"capability_key": "  "}, ValueError),
        ({"capability_key": None}, TypeError),
        ({"execution_target": "orders.get"}, TypeError),
        ({"execution_target": None}, TypeError),
        ({"execution_target": FLOW}, TypeError),
        ({"parameter_adapter": None}, TypeError),
        ({"parameter_adapter": OrderConverter()}, TypeError),
        ({"result_converter": None}, TypeError),
        ({"result_converter": OrderAdapter()}, TypeError),
    ],
)
def test_binding_rejects_incomplete_association(overrides, error):
    with pytest.raises(error):
        make_binding(**overrides)


def test_binding_and_target_are_immutable():
    binding = make_binding()

    with pytest.raises(FrozenInstanceError):
        binding.capability_key = CapabilityKey("other")
    with pytest.raises(FrozenInstanceError):
        binding.execution_target.tool_id = "other"


# Adaptação e conversão


def test_adapter_produces_parameters_from_the_payload():
    assert make_binding().parameter_adapter.adapt(OrderQuery(7)) == {"order_number": 7}


def test_adaptation_failure_is_converted_by_the_same_binding():
    binding = make_binding()

    failure = binding.parameter_adapter.adapt("pedido 7")
    result = binding.result_converter.convert(failure)

    assert isinstance(failure, ToolFailureResult)
    assert failure.retryable is False
    assert result == ControlledFailureResult(
        "Consulta indisponível.", code="invocation.invalid_parameters"
    )


@pytest.mark.parametrize(
    "tool_result, expected",
    [
        (ToolSuccessResult({"status": "enviado"}), SuccessResult("Pedido enviado.")),
        (ToolSuccessResult(), NegativeResult("Pedido não encontrado.")),
        (
            ToolFailureResult("tool.busy", "Ocupada.", True),
            ControlledFailureResult("Consulta indisponível.", code="tool.busy"),
        ),
    ],
    ids=["success", "no-data", "failure"],
)
def test_converter_produces_the_result_of_the_capability(tool_result, expected):
    assert make_binding().result_converter.convert(tool_result) == expected


def test_unexpected_conversion_error_is_not_masked():
    with pytest.raises(KeyError):
        make_binding().result_converter.convert(ToolSuccessResult({"other": 1}))


# Catálogo


def test_catalog_finds_binding_by_key():
    first = make_binding()
    second = make_binding(capability_key=CapabilityKey("orders.cancel"))
    catalog = InMemoryCapabilityBindingCatalog([first, second])

    assert catalog.get(KEY) is first
    assert catalog.get(CapabilityKey("orders.cancel")) is second
    assert catalog.get(CapabilityKey("missing")) is None


def test_catalog_rejects_duplicate_key():
    with pytest.raises(ValueError):
        InMemoryCapabilityBindingCatalog(
            [make_binding(), make_binding(execution_target=ToolTarget("other"))]
        )


# Isolamento


def test_capabilities_depend_only_on_domain_and_tool_contracts():
    tree = ast.parse(Path(capabilities.__file__).read_text(encoding="utf-8"))
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module.startswith("core")
    }

    assert imports == {
        "core.domain.capability",
        "core.domain.result",
        "core.tools.contracts",
        "core.tools.flows",
    }
