from collections.abc import Mapping
from dataclasses import dataclass

from core.tools.contracts import (
    ParameterSpec,
    RetryPolicy,
    ToolFailureResult,
    ToolResult,
    ToolSuccessResult,
)
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


@dataclass(frozen=True)
class OrderLookupData:
    """Dados de uma consulta concluída; `order=None` indica pedido inexistente.

    Distingue o pedido inexistente de `ToolSuccessResult.data=None`, que
    representa exclusivamente a ausência de dados estruturados.
    """

    order: Order | None


class OrderLookupTool:
    """Consulta um pedido pelo identificador, por meio da porta (ADR-034)."""

    tool_id = "orders.lookup"
    parameters_spec = (ParameterSpec("order_id", str),)
    # Somente leitura: repetir é seguro, mas o retry permanece desabilitado.
    is_retry_safe = True
    retry_policy = RetryPolicy()

    def __init__(self, repository: IOrderRepository) -> None:
        self._repository = repository

    async def execute(
        self, parameters: Mapping[str, object]
    ) -> ToolResult[OrderLookupData]:
        order_id = parameters.get("order_id")

        # O ToolRunner valida somente o tipo, e a ToolInvocationPort não passa pelo
        # `ParameterAdapter`: a Tool recusa o texto vazio nos dois caminhos.
        if not isinstance(order_id, str) or not order_id.strip():
            return ToolFailureResult(
                code="invocation.invalid_parameters",
                message="Order identifier must be non-empty text.",
                retryable=False,
            )

        try:
            order = await self._repository.find_by_id(order_id)
        except OrderRepositoryError:
            # A porta não informa se a falha é transitória; por isso, ela não é
            # declarada elegível para nova tentativa.
            return ToolFailureResult(
                code="orders.lookup_failed",
                message="Order lookup failed.",
                retryable=False,
            )

        return ToolSuccessResult(OrderLookupData(order))
