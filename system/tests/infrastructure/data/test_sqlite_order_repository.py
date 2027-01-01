import asyncio
import logging
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

import pytest

from infrastructure import sqlite_connection
from infrastructure.data import sqlite_order_repository
from infrastructure.data.sqlite_order_repository import SQLiteOrderRepository
from modules.orders.exceptions import OrderRepositoryError
from modules.orders.order import Order


ORDER = Order(order_id="pedido-sigiloso", status="status-sigiloso")
SCHEMA = (
    "CREATE TABLE orders (order_id TEXT NOT NULL PRIMARY KEY, status TEXT NOT NULL)"
)
# Aceita os registros que o esquema esperado recusaria.
LOOSE_SCHEMA = "CREATE TABLE orders (order_id, status)"
TIMEOUT = 5


def create(path: Path, *rows: tuple, schema: str = SCHEMA) -> Path:
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(schema)
        for row in rows:
            connection.execute("INSERT INTO orders VALUES (?, ?)", row)
    return path


def find(path: Path, order_id: str = ORDER.order_id) -> Order | None:
    return asyncio.run(SQLiteOrderRepository(path).find_by_id(order_id))


def failure(path: Path, order_id: str = ORDER.order_id) -> OrderRepositoryError:
    """A falha da consulta, já conferida quanto à exposição de dados."""
    with pytest.raises(OrderRepositoryError) as error:
        find(path, order_id)

    current: BaseException | None = error.value
    while current is not None:
        assert "sigiloso" not in str(current)
        current = current.__cause__ or current.__context__

    assert str(path) not in str(error.value)
    return error.value


@pytest.fixture
def path(tmp_path) -> Path:
    return create(tmp_path / "orders.db", (ORDER.order_id, ORDER.status))


@pytest.fixture(autouse=True)
def no_leaked_connections(monkeypatch):
    """Toda conexão aberta precisa terminar fechada, com sua thread encerrada."""
    opened = []
    connect = sqlite3.connect

    class TrackedConnection(sqlite3.Connection):
        closed = False

        def close(self) -> None:
            super().close()
            self.closed = True

    def tracking_connect(*args, **kwargs):
        connection = connect(*args, factory=TrackedConnection, **kwargs)
        opened.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", tracking_connect)
    threads = threading.active_count()

    yield

    deadline = time.monotonic() + TIMEOUT
    while threading.active_count() > threads and time.monotonic() < deadline:
        time.sleep(0.01)
    assert threading.active_count() <= threads
    assert all(connection.closed for connection in opened)


# Configuração


@pytest.mark.parametrize("database_path", ["", "  ", ":memory:", "a\0b.db"])
def test_path_that_is_not_a_file_is_rejected(database_path):
    with pytest.raises(ValueError):
        SQLiteOrderRepository(database_path)


def test_text_and_path_are_accepted(path):
    assert asyncio.run(SQLiteOrderRepository(str(path)).find_by_id(ORDER.order_id))
    assert asyncio.run(SQLiteOrderRepository(path).find_by_id(ORDER.order_id))


# Esquema preexistente


def test_missing_file_is_a_failure_and_is_not_created(tmp_path):
    error = failure(tmp_path / "ausente.db")

    assert isinstance(error.__cause__, sqlite3.OperationalError)
    assert list(tmp_path.iterdir()) == []


def test_missing_directory_is_a_failure_and_is_not_created(tmp_path):
    failure(tmp_path / "ausente" / "orders.db")

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "schema",
    [
        "CREATE TABLE other (value TEXT)",
        "CREATE TABLE orders (order_id TEXT PRIMARY KEY)",
        "CREATE TABLE orders (status TEXT)",
    ],
    ids=["tabela", "status", "order_id"],
)
def test_missing_structure_is_a_failure_and_is_not_created(tmp_path, schema):
    path = create(tmp_path / "orders.db", schema=schema)
    before = path.read_bytes()

    assert isinstance(failure(path).__cause__, sqlite3.OperationalError)
    assert path.read_bytes() == before


def test_empty_file_is_a_failure_and_stays_empty(tmp_path):
    path = tmp_path / "orders.db"
    path.touch()

    failure(path)

    assert path.read_bytes() == b""


def test_lookup_changes_neither_the_file_nor_the_directory(path):
    before = path.read_bytes()

    assert find(path) == ORDER
    assert find(path, "ausente") is None

    assert path.read_bytes() == before
    assert list(path.parent.iterdir()) == [path]


def test_connection_is_always_opened_as_read_only(path, monkeypatch):
    modes = []

    class RecordingConnection(sqlite_connection.SQLiteConnection):
        def __init__(self, database_path: str, *, read_only: bool) -> None:
            modes.append(read_only)
            super().__init__(database_path, read_only=read_only)

    monkeypatch.setattr(
        sqlite_order_repository, "SQLiteConnection", RecordingConnection
    )

    assert find(path) == ORDER
    assert modes == [True]


def test_additional_columns_are_ignored(tmp_path):
    path = tmp_path / "orders.db"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "CREATE TABLE orders (extra TEXT, status TEXT, order_id TEXT)"
        )
        connection.execute(
            "INSERT INTO orders VALUES ('x', ?, ?)", (ORDER.status, ORDER.order_id)
        )

    assert find(path) == ORDER


def test_query_uses_the_primary_key_index(path):
    with closing(sqlite3.connect(path)) as connection:
        plan = connection.execute(
            f"EXPLAIN QUERY PLAN {sqlite_order_repository._SELECT_BY_ID}", ("a",)
        ).fetchall()

    details = " ".join(row[-1] for row in plan)
    assert "USING INDEX" in details
    assert "order_id=?" in details
    assert "SCAN" not in details


@pytest.mark.parametrize("constraint", ["", "PRIMARY KEY"], ids=["sem_chave", "chave"])
@pytest.mark.parametrize("collation, other", [("NOCASE", "ABC"), ("RTRIM", "abc ")])
def test_comparison_is_exact_whatever_the_column_collation(
    tmp_path, collation, other, constraint
):
    path = create(
        tmp_path / "orders.db",
        ("abc", "enviado"),
        schema=(
            f"CREATE TABLE orders (order_id TEXT COLLATE {collation} {constraint}, "
            "status TEXT)"
        ),
    )
    with closing(sqlite3.connect(path)) as connection:
        # A própria coluna consideraria os dois iguais.
        assert connection.execute(
            "SELECT COUNT(*) FROM orders WHERE order_id = ?", (other,)
        ).fetchone() == (1,)

    assert find(path, other) is None
    assert find(path, "abc") == Order(order_id="abc", status="enviado")


# Registro inválido


@pytest.mark.parametrize("status", [None, 10, 1.5, b"sigiloso", "", "  "])
def test_invalid_stored_status_is_a_failure(tmp_path, status):
    path = create(
        tmp_path / "orders.db", (ORDER.order_id, status), schema=LOOSE_SCHEMA
    )

    assert isinstance(failure(path).__cause__, (TypeError, ValueError))


def test_identifier_stored_as_a_number_is_a_failure(tmp_path):
    path = create(
        tmp_path / "orders.db",
        (7, "enviado"),
        schema="CREATE TABLE orders (order_id INTEGER PRIMARY KEY, status TEXT)",
    )

    failure(path, "7")


def test_repeated_identifier_is_a_failure(tmp_path):
    path = create(
        tmp_path / "orders.db",
        (ORDER.order_id, "enviado"),
        (ORDER.order_id, "entregue"),
        schema=LOOSE_SCHEMA,
    )

    failure(path)


def test_invalid_stored_utf8_is_a_failure_that_exposes_nothing(tmp_path, caplog):
    path = create(tmp_path / "orders.db")
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "INSERT INTO orders VALUES (?, CAST(? AS TEXT))",
            (ORDER.order_id, b"status-sigiloso\xff"),
        )

    with caplog.at_level(logging.DEBUG):
        failure(path)

    assert [r for r in caplog.records if r.name == "aiosqlite"]
    assert "sigiloso" not in caplog.text


# Falhas do acesso


def test_corrupted_file_is_a_failure(path):
    path.write_bytes(b"isto nao e um banco sqlite" * 100)

    assert isinstance(failure(path).__cause__, sqlite3.DatabaseError)


def test_busy_database_is_a_failure_without_retry(path, monkeypatch):
    monkeypatch.setattr(sqlite_connection, "_BUSY_TIMEOUT_SECONDS", 0.05)
    attempts = []
    opening = sqlite_connection.SQLiteConnection._open

    def counting_open(connection):
        attempts.append(connection)
        return opening(connection)

    monkeypatch.setattr(sqlite_connection.SQLiteConnection, "_open", counting_open)

    with closing(sqlite3.connect(path, isolation_level=None)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        error = failure(path)

    assert isinstance(error.__cause__, sqlite3.OperationalError)
    assert len(attempts) == 1
    assert find(path) == ORDER


def test_unexpected_exception_is_propagated(path, monkeypatch):
    def failing_open(connection):
        raise RuntimeError("inesperada")

    monkeypatch.setattr(sqlite_connection.SQLiteConnection, "_open", failing_open)

    with pytest.raises(RuntimeError, match="inesperada"):
        find(path)


# Assincronia


def test_waiting_for_the_database_does_not_block_the_event_loop(path):
    async def run() -> Order | None:
        with closing(sqlite3.connect(path, isolation_level=None)) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            operation = asyncio.create_task(
                SQLiteOrderRepository(path).find_by_id(ORDER.order_id)
            )
            # O bloqueio só é liberado por este mesmo event loop.
            await asyncio.sleep(0.1)
            assert not operation.done()
            lock.execute("ROLLBACK")
            return await asyncio.wait_for(operation, TIMEOUT)

    assert asyncio.run(run()) == ORDER


@pytest.mark.parametrize("cancellations", [1, 2, 3])
def test_cancellation_is_preserved_after_the_connection_ends(path, cancellations):
    async def run() -> None:
        with closing(sqlite3.connect(path, isolation_level=None)) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            operation = asyncio.create_task(
                SQLiteOrderRepository(path).find_by_id(ORDER.order_id)
            )
            await asyncio.sleep(0.1)
            for _ in range(cancellations):
                operation.cancel()
                await asyncio.sleep(0)
            assert not operation.done()
            lock.execute("ROLLBACK")

            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())


# Logs


def test_logs_never_expose_order_data_or_the_path(tmp_path, caplog):
    path = create(tmp_path / "caminho-sigiloso.db", (ORDER.order_id, ORDER.status))

    with caplog.at_level(logging.DEBUG):
        assert find(path) == ORDER

    # O aiosqlite registra as chamadas em DEBUG; sem isso, o teste seria vazio.
    assert [r for r in caplog.records if r.name == "aiosqlite"]
    assert "sigiloso" not in caplog.text
