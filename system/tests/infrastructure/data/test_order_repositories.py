"""Comportamento observável exigido de todo `IOrderRepository` (ADR-034)."""

import asyncio
import sqlite3
from collections.abc import Callable
from contextlib import closing

import pytest

from infrastructure.data.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.data.sqlite_order_repository import SQLiteOrderRepository
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


ORDERS = (
    Order(order_id="A-10", status="enviado"),
    Order(order_id="a-11", status=" Em trânsito ☃ "),
    Order(order_id="007", status="entregue"),
    Order(order_id=" 8 ", status="pago"),
    Order(order_id="ação", status="enviado"),
    Order(order_id="com\0nulo", status="linha 1\nlinha 2"),
    Order(order_id="' OR 1=1 --", status="cancelado"),
)


Records = list[tuple[object, object]]
Provide = Callable[[Records], IOrderRepository]


@pytest.fixture(params=["in_memory", "sqlite"])
def provide(request, tmp_path) -> Provide:
    """Constrói cada Provider a partir dos mesmos registros."""
    if request.param == "in_memory":
        return lambda records: InMemoryOrderRepository(
            Order(order_id=order_id, status=status) for order_id, status in records
        )

    def provide_sqlite(records: Records) -> IOrderRepository:
        path = tmp_path / "orders.db"
        with closing(sqlite3.connect(path)) as connection, connection:
            # Sem restrições, para aceitar também os registros inválidos.
            connection.execute("CREATE TABLE orders (order_id TEXT, status TEXT)")
            for record in records:
                # O sqlite3 recusa surrogates; os bytes equivalentes são gravados.
                connection.execute(
                    "INSERT INTO orders VALUES (CAST(? AS TEXT), CAST(? AS TEXT))",
                    [
                        value.encode("utf-8", "surrogatepass")
                        if isinstance(value, str)
                        else value
                        for value in record
                    ],
                )
        return SQLiteOrderRepository(path)

    return provide_sqlite


@pytest.fixture
def repository(provide) -> IOrderRepository:
    return provide([(order.order_id, order.status) for order in ORDERS])


def find(repository: IOrderRepository, order_id: object) -> Order | None:
    return asyncio.run(repository.find_by_id(order_id))


def test_provider_implements_the_domain_contract(repository):
    assert isinstance(repository, IOrderRepository)


@pytest.mark.parametrize("order", ORDERS, ids=lambda order: ascii(order.order_id))
def test_existing_order_is_returned_without_changes(repository, order):
    found = find(repository, order.order_id)

    assert type(found) is Order
    assert found == order


@pytest.mark.parametrize(
    "order_id",
    ["ausente", "a-10", "A-11", "A-1", "A-10 ", "7", "8", "com", "A-1_", "%", "*"],
)
def test_absent_order_is_none_and_the_comparison_is_exact(repository, order_id):
    assert find(repository, order_id) is None


def test_composed_and_decomposed_text_are_different_identifiers(repository):
    assert find(repository, "ac\u0327a\u0303o") is None


@pytest.mark.parametrize("order_id", [None, 7, b"A-10", ["A-10"]])
def test_non_textual_identifier_is_an_invalid_argument(repository, order_id):
    with pytest.raises(TypeError):
        find(repository, order_id)


@pytest.mark.parametrize("order_id", ["", "   ", "\n\t"])
def test_empty_identifier_is_an_invalid_argument(repository, order_id):
    with pytest.raises(ValueError):
        find(repository, order_id)


def test_identifier_without_utf8_representation_is_a_failure(repository):
    with pytest.raises(OrderRepositoryError) as error:
        find(repository, "sigiloso\ud800")

    # A UnicodeEncodeError conteria o identificador.
    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "sigiloso" not in str(error.value)


def assert_failure_exposes_nothing(error: BaseException) -> None:
    current: BaseException | None = error
    while current is not None:
        assert "sigiloso" not in str(current)
        current = current.__cause__ or current.__context__


@pytest.mark.parametrize(
    "records",
    [
        [("A-10", "sigiloso\ud800")],
        [("A-10", "\udfffsigiloso")],
        # Par de surrogates separados: não é o caractere que representariam juntos.
        [("A-10", "sigiloso\ud83d\ude00")],
        [("A-10", "sigiloso"), ("A-10", "sigiloso")],
        [("A-10", "sigiloso"), ("A-10", "outro-sigiloso")],
    ],
    ids=["surrogate_alto", "surrogate_baixo", "par", "copia", "conflito"],
)
def test_order_that_cannot_be_provided_is_the_same_failure(provide, records):
    # A construção fica fora: a recusa ocorre na consulta, nos dois Providers.
    repository = provide(records)

    with pytest.raises(OrderRepositoryError) as error:
        find(repository, "A-10")

    assert type(error.value) is OrderRepositoryError
    assert_failure_exposes_nothing(error.value)


@pytest.mark.parametrize(
    "invalid",
    [
        [("B", "sigiloso\ud800")],
        [("B", "sigiloso"), ("B", "sigiloso")],
        [("B", "sigiloso"), ("B", "outro\ud800")],
    ],
    ids=["utf8", "repetido", "repetido_e_utf8"],
)
@pytest.mark.parametrize("position", ["antes", "depois"])
def test_invalid_order_does_not_affect_the_others(provide, invalid, position):
    valid = [("A", "enviado")]
    repository = provide(invalid + valid if position == "antes" else valid + invalid)
    order = Order(order_id="A", status="enviado")

    assert find(repository, "A") == order
    assert find(repository, "ausente") is None

    with pytest.raises(OrderRepositoryError) as error:
        find(repository, "B")
    assert_failure_exposes_nothing(error.value)

    # A falha não altera as consultas seguintes.
    assert find(repository, "A") == order


def test_repeated_and_invalid_order_is_the_same_failure(provide):
    repository = provide([("A", "x\ud800"), ("A", "x\ud800")])

    # A repetição é verificada antes do conteúdo.
    with pytest.raises(OrderRepositoryError, match="not unique"):
        find(repository, "A")


@pytest.mark.parametrize("status", ["", "   ", "\n\t", None])
def test_order_refused_by_the_model_is_never_provided(provide, status):
    # No InMemory, o próprio `Order` não pode ser construído. No SQLite, a mesma
    # recusa do modelo é a causa da falha do acesso.
    with pytest.raises((OrderRepositoryError, TypeError, ValueError)) as error:
        find(provide([("A-10", status)]), "A-10")

    refusal = error.value.__cause__ or error.value
    assert type(refusal) is (TypeError if status is None else ValueError)
    assert str(refusal).startswith("Order status")


@pytest.mark.parametrize(
    "status", ["ação", "e\u0301", "☃", "\U0001f600", "\ufffd", "\uffff", "a\0b"]
)
def test_valid_unicode_status_is_preserved(provide, status):
    found = find(provide([("A-10", status)]), "A-10")

    assert found == Order(order_id="A-10", status=status)


def test_identifiers_that_differ_only_by_case_are_different_orders(provide):
    repository = provide([("abc", "enviado"), ("ABC", "pago")])

    assert find(repository, "abc") == Order(order_id="abc", status="enviado")
    assert find(repository, "ABC") == Order(order_id="ABC", status="pago")
    assert find(repository, "Abc") is None


def test_repeated_and_concurrent_lookups_are_independent(repository):
    async def run() -> list[Order | None]:
        return await asyncio.gather(
            *(repository.find_by_id(order.order_id) for order in ORDERS * 3),
            repository.find_by_id("ausente"),
        )

    assert asyncio.run(run()) == [*ORDERS * 3, None]
