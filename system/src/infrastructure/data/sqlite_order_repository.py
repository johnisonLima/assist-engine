import sqlite3
from collections.abc import Sequence
from pathlib import Path

from infrastructure.data.validation import is_utf8_encodable, validate_order_id
from infrastructure.sqlite_connection import SQLiteConnection, SQLParameters
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order
from modules.orders.order_repository import IOrderRepository


# BINARY: a comparação é exata mesmo que a coluna declare outra collation.
# LIMIT 2 basta para perceber um identificador repetido.
_SELECT_BY_ID = """
SELECT order_id, status
FROM orders
WHERE order_id = ? COLLATE BINARY
LIMIT 2
"""


class SQLiteOrderRepository(IOrderRepository):
    """Consulta pedidos em um arquivo SQLite local já existente (ADR-034).

    O esquema é preexistente, e o provider não cria arquivo nem tabela:

        CREATE TABLE orders (
            order_id TEXT NOT NULL PRIMARY KEY,
            status TEXT NOT NULL
        )

    Outras colunas são ignoradas. Arquivo, tabela ou coluna ausente é uma falha do
    acesso, não a ausência do pedido.

    Cada consulta abre e encerra a própria conexão, somente para leitura. Um
    cancelamento só é entregue depois que a chamada em andamento termina; com o
    banco bloqueado, isso pode levar até o tempo máximo de espera.
    """

    def __init__(self, database_path: str | Path) -> None:
        path = str(database_path)

        # O modo somente leitura exige um arquivo: não há banco temporário a ler.
        if not path.strip() or path == ":memory:" or "\0" in path:
            raise ValueError("SQLite database_path must be a file path.")

        self._database_path = path

    async def find_by_id(self, order_id: str) -> Order | None:
        validate_order_id(order_id)

        try:
            async with SQLiteConnection(
                self._database_path, read_only=True
            ) as connection:
                connection.text_factory = _decode
                rows = await connection.execute_fetchall(
                    _SELECT_BY_ID, SQLParameters((order_id,))
                )
        except sqlite3.Error as exc:
            raise OrderRepositoryError("Order lookup failed.") from exc

        return _to_order(rows)


def _decode(text: bytes) -> str:
    """Preserva bytes inválidos, recusados depois por `_to_order`.

    O erro do `sqlite3` conteria o texto armazenado, que chegaria à causa da falha
    e aos logs do aiosqlite.
    """
    return text.decode("utf-8", "surrogateescape")


def _to_order(rows: Sequence[tuple[object, object]]) -> Order | None:
    if not rows:
        return None

    if len(rows) > 1:
        raise OrderRepositoryError("Stored order is not unique.")

    ((order_id, status),) = rows

    try:
        order = Order(order_id=order_id, status=status)
    except (TypeError, ValueError) as exc:
        raise OrderRepositoryError("Stored order is invalid.") from exc

    if not is_utf8_encodable(order.status):
        raise OrderRepositoryError("Stored order is invalid.")

    return order
