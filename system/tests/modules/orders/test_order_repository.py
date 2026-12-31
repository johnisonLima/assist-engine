import asyncio
import inspect
from typing import get_type_hints

import pytest

from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


ORDER = Order(order_id="A-10", status="enviado")


class StubOrderRepository(IOrderRepository):
    """Satisfaz o contrato com uma resposta fixa; não acessa dados."""

    def __init__(self, answer: Order | None | Exception) -> None:
        self.answer = answer
        self.received: list[str] = []

    async def find_by_id(self, order_id: str) -> Order | None:
        self.received.append(order_id)

        if isinstance(self.answer, Exception):
            raise self.answer

        return self.answer


def test_contract_operation_is_asynchronous_and_typed():
    operation = IOrderRepository.find_by_id
    parameters = list(inspect.signature(operation).parameters.values())[1:]

    assert inspect.iscoroutinefunction(operation)
    assert get_type_hints(operation) == {"order_id": str, "return": Order | None}
    assert [p.name for p in parameters] == ["order_id"]
    assert parameters[0].default is inspect.Parameter.empty


def test_contract_exposes_only_the_approved_operation():
    assert IOrderRepository.__abstractmethods__ == {"find_by_id"}
    assert {name for name in vars(IOrderRepository) if name[0] != "_"} == {
        "find_by_id"
    }


def test_contract_requires_the_operation():
    incomplete = type("IncompleteRepository", (IOrderRepository,), {})

    with pytest.raises(TypeError):
        incomplete()


@pytest.mark.parametrize("answer", [ORDER, None], ids=["encontrado", "ausente"])
def test_compatible_implementation_can_be_awaited(answer):
    async def scenario(repository: IOrderRepository) -> Order | None:
        return await repository.find_by_id("A-10")

    repository = StubOrderRepository(answer)

    assert asyncio.run(scenario(repository)) is answer
    assert repository.received == ["A-10"]


def test_failure_is_distinct_from_absence():
    repository = StubOrderRepository(OrderRepositoryError("Order lookup failed."))

    with pytest.raises(OrderRepositoryError, match="^Order lookup failed\\.$"):
        asyncio.run(repository.find_by_id("A-10"))


def test_repository_error_is_a_plain_exception_of_the_boundary():
    # Precisa ser alcançada por tratadores de `Exception`, sem se confundir com
    # argumento inválido nem com erros de E/S inesperados.
    assert OrderRepositoryError.__bases__ == (Exception,)

    error = OrderRepositoryError("Order lookup failed.")

    assert str(error) == "Order lookup failed."
    assert vars(error) == {}


def test_repository_error_preserves_the_original_cause():
    cause = OSError("indisponível")

    with pytest.raises(OrderRepositoryError) as error:
        raise OrderRepositoryError("Order lookup failed.") from cause

    assert error.value.__cause__ is cause
    assert "indisponível" not in str(error.value)
