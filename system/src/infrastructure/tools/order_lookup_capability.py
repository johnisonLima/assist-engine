"""Adaptação entre a capacidade de consultar pedido e a sua Tool (ADR-010)."""

from collections.abc import Mapping
from dataclasses import dataclass

from core.domain.capability import CapabilityKey
from core.domain.result import (
    ControlledFailureResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.tools.contracts import ToolFailureResult, ToolResult, ToolSuccessResult
from infrastructure.tools.order_lookup_tool import OrderLookupData


ORDER_LOOKUP = CapabilityKey("orders.lookup")


@dataclass(frozen=True)
class OrderLookupPayload:
    """Payload da intenção; é validado pelo `OrderLookupParameterAdapter`."""

    order_id: str


class OrderLookupParameterAdapter:
    def adapt(self, payload: object) -> Mapping[str, object] | ToolFailureResult:
        if not isinstance(payload, OrderLookupPayload):
            return _invalid_parameters("Payload must be an OrderLookupPayload.")

        # O ToolRunner valida somente o tipo; a porta recusa o texto vazio com
        # `ValueError`, que não seria uma falha controlada.
        if not isinstance(payload.order_id, str) or not payload.order_id.strip():
            return _invalid_parameters("Order identifier must be non-empty text.")

        return {"order_id": payload.order_id}


class OrderLookupResultConverter:
    def convert(self, result: ToolResult[object]) -> Result:
        if isinstance(result, ToolFailureResult):
            # `message` é técnica e não é encaminhada ao usuário.
            return ControlledFailureResult(
                content="Não foi possível consultar o pedido.", code=result.code
            )

        if not isinstance(result, ToolSuccessResult) or not isinstance(
            result.data, OrderLookupData
        ):
            raise TypeError("Order lookup result must carry OrderLookupData.")

        order = result.data.order

        if order is None:
            return NegativeResult(content="Pedido não encontrado.")

        return SuccessResult(content=f"Pedido {order.order_id}: {order.status}")


def _invalid_parameters(message: str) -> ToolFailureResult:
    return ToolFailureResult(
        code="invocation.invalid_parameters", message=message, retryable=False
    )
