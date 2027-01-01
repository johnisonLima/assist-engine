"""Conexão compartilhada, sem nenhum adapter (ADR-034)."""

import ast
import asyncio
import inspect
import logging
import os
import sqlite3
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import aiosqlite
import pytest

from infrastructure import sqlite_connection
from infrastructure.sqlite_connection import SQLiteConnection, SQLParameters


TIMEOUT = 5
COUNT = "SELECT COUNT(*) FROM items"
INSERT = "INSERT INTO items VALUES ('novo')"

# Usada na preparação e na conferência, fora do rastreamento de `opened`.
direct_connect = sqlite3.connect

both_modes = pytest.mark.parametrize(
    "read_only", [False, True], ids=["criacao", "somente_leitura"]
)
cancelled_repeatedly = pytest.mark.parametrize("cancellations", [1, 2, 3])


def create(path: Path) -> Path:
    with closing(direct_connect(path)) as connection, connection:
        connection.execute("CREATE TABLE items (value TEXT)")
        connection.execute("INSERT INTO items VALUES ('valor')")
    return path


def count(path: Path) -> int:
    with closing(direct_connect(path)) as connection:
        return connection.execute(COUNT).fetchone()[0]


async def execute(path: Path | str, read_only: bool, sql: str = COUNT) -> list:
    async with SQLiteConnection(str(path), read_only=read_only) as connection:
        return list(await connection.execute_fetchall(sql))


async def wait_until_set(event: threading.Event) -> None:
    """Aguarda sem bloquear o event loop; falha, em vez de travar, se não ocorrer."""
    deadline = time.monotonic() + TIMEOUT
    while not event.is_set():
        assert time.monotonic() < deadline, "evento esperado não ocorreu"
        await asyncio.sleep(0)


def assert_threads_end(expected: int) -> None:
    """A thread avisa o event loop em seu último passo e só depois deixa de existir.

    A espera é bloqueante de propósito: dentro de uma corrotina, prova que a thread
    termina sem depender do event loop.
    """
    deadline = time.monotonic() + TIMEOUT
    while threading.active_count() > expected and time.monotonic() < deadline:
        time.sleep(0.001)
    assert threading.active_count() <= expected


async def cancel(operation: asyncio.Task, times: int) -> None:
    for _ in range(times):
        operation.cancel()
        await asyncio.sleep(0)


@contextmanager
def write_lock(path: Path) -> Iterator[sqlite3.Connection]:
    with closing(direct_connect(path, isolation_level=None)) as connection:
        connection.execute("BEGIN EXCLUSIVE")
        yield connection


@pytest.fixture
def path(tmp_path) -> Path:
    return create(tmp_path / "data.db")


@pytest.fixture
def opened(monkeypatch) -> list[sqlite3.Connection]:
    """Conexões abertas pelo código testado, na ordem de abertura."""
    connections = []
    connect = sqlite3.connect

    class TrackedConnection(sqlite3.Connection):
        closed = False

        def close(self) -> None:
            super().close()
            self.closed = True

    def tracking_connect(*args, **kwargs):
        connection = connect(*args, factory=TrackedConnection, **kwargs)
        connections.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", tracking_connect)
    return connections


@pytest.fixture(autouse=True)
def nothing_is_leaked(opened):
    threads = threading.active_count()

    yield

    assert_threads_end(threads)
    assert all(connection.closed for connection in opened)


# Abertura


def test_opening_mode_is_always_explicit():
    read_only = inspect.signature(SQLiteConnection).parameters["read_only"]

    assert read_only.kind is inspect.Parameter.KEYWORD_ONLY
    assert read_only.default is inspect.Parameter.empty


@both_modes
def test_existing_database_is_opened(path, read_only):
    assert asyncio.run(execute(path, read_only)) == [(1,)]


def test_missing_database_is_created_when_not_read_only(tmp_path):
    path = tmp_path / "novo.db"

    asyncio.run(execute(path, False, "CREATE TABLE items (value TEXT)"))

    assert count(path) == 0


def test_missing_database_is_never_created_when_read_only(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        asyncio.run(execute(tmp_path / "ausente.db", True, "SELECT 1"))

    assert list(tmp_path.iterdir()) == []


@both_modes
def test_missing_directory_is_a_failure(tmp_path, read_only):
    with pytest.raises(sqlite3.OperationalError):
        asyncio.run(execute(tmp_path / "ausente" / "data.db", read_only))

    assert list(tmp_path.iterdir()) == []


@both_modes
@pytest.mark.parametrize(
    "name",
    [
        "com espaço.db",
        "ação ☃.db",
        "a?mode=rwc&x=1.db",
        "a#b.db",
        "a%20b.db",
        "a%00b.db",
        "a'b\";c.db",
        "barra\\invertida.db",
        "file:a.db",
        # Nome sem representação em UTF-8, permitido no Linux.
        os.fsdecode(b"invalido\xff.db"),
    ],
    ids=ascii,
)
def test_special_characters_reach_exactly_the_named_file(tmp_path, name, read_only):
    path = create(tmp_path / name)

    assert asyncio.run(execute(path, read_only)) == [(1,)]
    assert list(tmp_path.iterdir()) == [path]


@both_modes
def test_relative_path_is_accepted(path, monkeypatch, read_only):
    monkeypatch.chdir(path.parent)

    assert asyncio.run(execute(path.name, read_only)) == [(1,)]


@both_modes
def test_null_character_never_opens_another_file(path, read_only):
    with pytest.raises(ValueError):
        asyncio.run(execute(f"{path}\0.db", read_only))


@pytest.mark.skipif(os.geteuid() == 0, reason="o root ignora as permissões")
@both_modes
def test_file_without_permission_is_a_failure(path, read_only):
    path.chmod(0)

    with pytest.raises(sqlite3.OperationalError):
        asyncio.run(execute(path, read_only))


# Proteção de escrita


WRITES = [
    INSERT,
    "INSERT INTO items VALUES ('novo') RETURNING value",
    "WITH new AS (SELECT 'novo') INSERT INTO items SELECT * FROM new",
    "REPLACE INTO items VALUES ('novo')",
    "UPDATE items SET value = 'outro'",
    "DELETE FROM items",
    "CREATE TABLE other (value TEXT)",
    "CREATE TEMP TABLE other (value TEXT)",
    "CREATE INDEX other ON items (value)",
    "CREATE VIEW other AS SELECT * FROM items",
    "CREATE TRIGGER other DELETE ON items BEGIN SELECT 1; END",
    "ALTER TABLE items RENAME TO other",
    "ALTER TABLE items ADD COLUMN other TEXT",
    "DROP TABLE items",
    "PRAGMA journal_mode = WAL",
    "PRAGMA user_version = 7",
    "PRAGMA writable_schema = ON",
    "VACUUM",
    "VACUUM INTO 'other.db'",
    "ATTACH 'other.db' AS other",
    "REINDEX",
    "ANALYZE",
]
DISABLE_PROTECTION = [
    "PRAGMA query_only = OFF",
    "PRAGMA query_only = 0",
    "PRAGMA query_only(FALSE)",
    "pragma main.query_only=off",
    "/* */ PRAGMA query_only = OFF;",
]


def content(path: Path) -> tuple[list, list]:
    with closing(direct_connect(path)) as connection:
        return (
            connection.execute("SELECT * FROM items ORDER BY rowid").fetchall(),
            connection.execute("SELECT type, name, sql FROM sqlite_master").fetchall(),
        )


@pytest.fixture
def unchanged(path, monkeypatch):
    """O banco e o diretório precisam terminar exatamente como começaram."""
    monkeypatch.chdir(path.parent)

    with closing(direct_connect(path)) as connection, connection:
        connection.execute("INSERT INTO items VALUES ('segundo')")
        # Sem um índice, REINDEX não teria o que fazer e não seria recusado.
        connection.execute("CREATE INDEX by_value ON items (value)")

    expected = content(path)
    before = path.read_bytes()

    yield

    assert expected[0] == [("valor",), ("segundo",)]
    assert content(path) == expected
    assert path.read_bytes() == before
    assert list(path.parent.iterdir()) == [path]


async def refuse(connection: SQLiteConnection, sql: str) -> None:
    with pytest.raises(sqlite3.DatabaseError):
        await connection.execute_fetchall(sql)


@pytest.mark.parametrize("sql", WRITES)
def test_read_only_connection_refuses_every_write(path, unchanged, sql):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            await refuse(connection, sql)

    asyncio.run(run())


@pytest.mark.parametrize("disable", DISABLE_PROTECTION)
def test_protection_cannot_be_disabled_by_sql(path, unchanged, disable):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            await refuse(connection, disable)

            for sql in WRITES:
                await refuse(connection, sql)

    asyncio.run(run())


def test_protection_holds_inside_a_transaction_and_a_script(path, unchanged):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            await connection.execute("BEGIN")
            await refuse(connection, "PRAGMA query_only = OFF")
            await refuse(connection, INSERT)
            await connection.commit()

            with pytest.raises(sqlite3.DatabaseError):
                await connection.executescript(f"PRAGMA query_only = OFF; {INSERT};")
            with pytest.raises(sqlite3.DatabaseError):
                await connection.executemany(
                    "INSERT INTO items VALUES (?)", [("a",), ("b",)]
                )
            with pytest.raises(sqlite3.DatabaseError):
                await connection.execute_insert(INSERT)

    asyncio.run(run())


def test_protection_cannot_be_replaced_by_another_authorizer(path, unchanged):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            for authorizer in (None, lambda *_: sqlite3.SQLITE_OK):
                with pytest.raises(sqlite3.ProgrammingError):
                    await connection.set_authorizer(authorizer)
                await refuse(connection, "PRAGMA query_only = OFF")
                await refuse(connection, INSERT)

    asyncio.run(run())


@pytest.fixture
def extension_calls(monkeypatch) -> list[tuple[str, object]]:
    """Chamadas que chegam ao aiosqlite; nenhuma extensão é carregada."""
    calls = []

    def recorder(name):
        async def record(self, value):
            calls.append((name, value))

        return record

    for name in ("enable_load_extension", "load_extension"):
        monkeypatch.setattr(aiosqlite.Connection, name, recorder(name))

    return calls


def test_read_only_connection_refuses_extensions_by_method(
    path, unchanged, extension_calls
):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            with pytest.raises(sqlite3.ProgrammingError):
                await connection.enable_load_extension(True)
            with pytest.raises(sqlite3.ProgrammingError):
                await connection.load_extension("alguma_extensao")

            assert extension_calls == []
            assert await connection.execute_fetchall(COUNT) == [(2,)]

            for sql in ("PRAGMA query_only = OFF", *WRITES):
                await refuse(connection, sql)
            with pytest.raises(sqlite3.ProgrammingError):
                await connection.set_authorizer(None)

            # Desabilitar não enfraquece a proteção.
            await connection.enable_load_extension(False)
            assert extension_calls == [("enable_load_extension", False)]

    asyncio.run(run())


def test_writable_connection_delegates_extension_methods(path, extension_calls):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=False) as connection:
            await connection.enable_load_extension(True)
            await connection.load_extension("alguma_extensao")
            await connection.enable_load_extension(False)

    asyncio.run(run())

    assert extension_calls == [
        ("enable_load_extension", True),
        ("load_extension", "alguma_extensao"),
        ("enable_load_extension", False),
    ]


@pytest.mark.skipif(
    not hasattr(sqlite3.Connection, "enable_load_extension"),
    reason="sqlite3 compilado sem suporte a extensões",
)
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT load_extension('alguma_extensao')",
        "SELECT LOAD_Extension('alguma_extensao', 'entrada')",
        "SELECT \"load_extension\"('alguma_extensao')",
        "SELECT value FROM items WHERE load_extension(value) IS NULL",
        "WITH e AS (SELECT load_extension('alguma_extensao')) SELECT * FROM e",
    ],
)
def test_authorizer_refuses_the_extension_function(path, unchanged, monkeypatch, sql):
    # Habilitada na conexão interna; do contrário, a recusa seria a padrão do SQLite,
    # e o teste não provaria a do authorizer.
    connect = sqlite3.connect

    def connect_with_extensions(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connection.enable_load_extension(True)
        return connection

    monkeypatch.setattr(sqlite3, "connect", connect_with_extensions)

    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            with pytest.raises(sqlite3.DatabaseError, match="not authorized to use"):
                await connection.execute_fetchall(sql)

            assert await connection.execute_fetchall(
                "SELECT COUNT(*), MAX(value), MIN(value), UPPER('a'), LOWER('A') "
                "FROM items"
            ) == [(2, "valor", "segundo", "A", "a")]

    asyncio.run(run())


@both_modes
def test_read_only_connection_is_never_the_target_of_a_backup(
    path, unchanged, tmp_path_factory, read_only
):
    source_path = create(tmp_path_factory.mktemp("origem") / "source.db")

    async def run() -> None:
        async with (
            SQLiteConnection(str(source_path), read_only=read_only) as source,
            SQLiteConnection(str(path), read_only=True) as target,
        ):
            with pytest.raises(sqlite3.ProgrammingError):
                await source.backup(target)

            # As duas conexões continuam utilizáveis, e o destino, protegido.
            assert await source.execute_fetchall(COUNT) == [(1,)]
            assert await target.execute_fetchall(COUNT) == [(2,)]
            await refuse(target, INSERT)

    asyncio.run(run())


@both_modes
def test_backup_to_a_writable_target_is_preserved(path, tmp_path, read_only):
    target_path = tmp_path / "copia.db"
    progress = []

    async def run() -> None:
        async with (
            SQLiteConnection(str(path), read_only=read_only) as source,
            SQLiteConnection(str(target_path), read_only=False) as target,
        ):
            await source.backup(
                target, pages=1, progress=lambda *step: progress.append(step)
            )

    asyncio.run(run())

    assert content(target_path) == content(path)
    # As opções chegam ao aiosqlite: a cópia foi feita página a página.
    assert len(progress) > 1


def test_read_only_connection_never_reserves_the_database(path, unchanged):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            await refuse(connection, "BEGIN IMMEDIATE")

    asyncio.run(run())


@pytest.mark.parametrize(
    "sql, expected",
    [
        ("SELECT value FROM items ORDER BY rowid", [("valor",), ("segundo",)]),
        ("SELECT upper(value) FROM items WHERE value = 'valor'", [("VALOR",)]),
        ("SELECT COUNT(*), MAX(value) FROM items", [(2, "valor")]),
        (
            "SELECT a.value FROM items a JOIN items b ON a.value < b.value",
            [("segundo",)],
        ),
        ("SELECT name FROM sqlite_master WHERE type = 'table'", [("items",)]),
        (
            "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n "
            "WHERE i < 3) SELECT SUM(i) FROM n",
            [(6,)],
        ),
    ],
)
def test_queries_work_before_and_after_a_refused_write(path, unchanged, sql, expected):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            assert await connection.execute_fetchall(sql) == expected
            await refuse(connection, INSERT)
            assert await connection.execute_fetchall(sql) == expected

    asyncio.run(run())


def test_writable_connection_is_not_restricted(path):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=False) as connection:
            await connection.execute("CREATE TABLE other (value TEXT)")
            await connection.execute("PRAGMA user_version = 7")
            await connection.execute(INSERT)
            await connection.set_authorizer(lambda *_: sqlite3.SQLITE_DENY)
            await refuse(connection, INSERT)
            await connection.set_authorizer(lambda *_: sqlite3.SQLITE_OK)
            await connection.execute(INSERT)

    asyncio.run(run())

    assert count(path) == 3


# Recuperação de uma gravação interrompida


def interrupt_write(path: Path, *statements: str) -> None:
    """Encerra um processo sem fechar a conexão nem concluir a transação."""
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import os, sqlite3, sys\n"
            "c = sqlite3.connect(sys.argv[1], isolation_level=None)\n"
            "for sql in sys.argv[2:]: c.execute(sql)\n"
            "c.execute('PRAGMA cache_size = 2')\n"
            "c.execute('BEGIN IMMEDIATE')\n"
            "for _ in range(2000):\n"
            "    c.execute('INSERT INTO items VALUES (?)', ('x' * 500,))\n"
            "os._exit(0)",
            str(path),
            *statements,
        ],
        check=True,
        timeout=30,
    )


def test_read_only_connection_recovers_an_interrupted_write(path):
    original = path.read_bytes()
    interrupt_write(path)
    journal = Path(f"{path}-journal")
    assert journal.exists()
    # As páginas não confirmadas já estão no arquivo: sem recuperação, há dano.
    assert path.stat().st_size > len(original)

    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            # A recuperação ocorre na primeira leitura, já com a proteção ativa.
            assert journal.exists()
            rows = await connection.execute_fetchall("SELECT value FROM items")
            assert rows == [("valor",)]
            assert not journal.exists()

            await refuse(connection, "PRAGMA query_only = OFF")
            await refuse(connection, INSERT)

    asyncio.run(run())

    # O arquivo volta exatamente ao último estado confirmado.
    assert path.read_bytes() == original


def test_refused_write_does_not_prevent_the_recovery(path):
    original = path.read_bytes()
    interrupt_write(path)

    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            await refuse(connection, INSERT)
            assert await connection.execute_fetchall(COUNT) == [(1,)]

    asyncio.run(run())

    assert path.read_bytes() == original


def test_read_only_connection_recovers_confirmed_data_from_the_wal(path):
    interrupt_write(path, "PRAGMA journal_mode = WAL", INSERT)
    assert Path(f"{path}-wal").stat().st_size > 0

    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=True) as connection:
            rows = await connection.execute_fetchall("SELECT value FROM items")
            assert rows == [("valor",), ("novo",)]
            await refuse(connection, INSERT)

    asyncio.run(run())

    assert count(path) == 2


# Ciclo de vida


@both_modes
@pytest.mark.parametrize("sql", [COUNT, "SELECT * FROM ausente"], ids=["ok", "falha"])
def test_connection_is_closed_when_control_returns(
    path, opened, read_only, sql
):
    async def run() -> None:
        threads = threading.active_count()

        try:
            await execute(path, read_only, sql)
        except sqlite3.OperationalError:
            assert sql != COUNT

        # O fechamento vale já no retorno, sem espera adicional.
        assert opened[-1].closed
        assert_threads_end(threads)

    asyncio.run(run())


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
@both_modes
def test_failure_while_opening_waits_for_the_thread(tmp_path, read_only):
    for _ in range(50):
        with pytest.raises(sqlite3.OperationalError):
            asyncio.run(execute(tmp_path / "ausente" / "data.db", read_only))


def test_failure_while_preparing_the_connection_closes_it(path, opened, monkeypatch):
    connect = sqlite3.connect

    def connect_without_authorization(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connection.set_authorizer(lambda *_: sqlite3.SQLITE_DENY)
        return connection

    monkeypatch.setattr(sqlite3, "connect", connect_without_authorization)

    with pytest.raises(sqlite3.DatabaseError):
        asyncio.run(execute(path, True))

    assert [connection.closed for connection in opened] == [True]


@both_modes
def test_error_raised_by_the_user_is_not_replaced(path, read_only):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=read_only):
            raise LookupError("original")

    with pytest.raises(LookupError, match="original"):
        asyncio.run(run())


def test_uncommitted_transaction_is_rolled_back(path):
    async def run() -> None:
        async with SQLiteConnection(str(path), read_only=False) as connection:
            await connection.execute("BEGIN")
            await connection.execute(INSERT)

    asyncio.run(run())

    assert count(path) == 1


@both_modes
def test_operations_use_isolated_connections(path, opened, read_only):
    async def run() -> list:
        return await asyncio.gather(*(execute(path, read_only) for _ in range(10)))

    assert asyncio.run(run()) == [[(1,)]] * 10
    assert len({id(connection) for connection in opened}) == 10


# Cancelamento


@both_modes
@cancelled_repeatedly
def test_cancellation_while_opening(
    path, opened, monkeypatch, read_only, cancellations
):
    connect = sqlite3.connect
    opening = threading.Event()
    release = threading.Event()

    def slow_connect(*args, **kwargs):
        opening.set()
        release.wait(TIMEOUT)
        return connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", slow_connect)

    async def run() -> None:
        threads = threading.active_count()
        operation = asyncio.create_task(execute(path, read_only))
        await wait_until_set(opening)
        await cancel(operation, cancellations)
        assert not operation.done()
        release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, TIMEOUT)

        assert [connection.closed for connection in opened] == [True]
        assert_threads_end(threads)

    asyncio.run(run())


@both_modes
@cancelled_repeatedly
def test_cancellation_during_an_operation(path, opened, read_only, cancellations):
    async def run() -> None:
        threads = threading.active_count()

        with write_lock(path) as lock:
            operation = asyncio.create_task(execute(path, read_only))
            await asyncio.sleep(0.1)
            await cancel(operation, cancellations)
            # A chamada em andamento precisa terminar antes do encerramento.
            assert not operation.done()
            lock.execute("ROLLBACK")

            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(operation, TIMEOUT)

        assert all(connection.closed for connection in opened)
        assert_threads_end(threads)

    asyncio.run(run())


@both_modes
def test_cancellation_after_a_failure_while_opening_is_not_lost(
    tmp_path, monkeypatch, read_only
):
    stopping = threading.Event()
    release = threading.Event()

    def slow_close(connection) -> None:
        stopping.set()
        release.wait(TIMEOUT)

    monkeypatch.setattr(SQLiteConnection, "_close_opened", slow_close)

    async def run() -> None:
        operation = asyncio.create_task(
            execute(tmp_path / "ausente" / "data.db", read_only)
        )
        await wait_until_set(stopping)
        # Garante que a falha já foi entregue e a operação aguarda a thread.
        await asyncio.sleep(0.05)
        await cancel(operation, 1)
        release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())


# Segurança operacional


def test_default_busy_timeout_is_preserved(path, monkeypatch):
    received = []
    connect = sqlite3.connect

    def recording_connect(*args, **kwargs):
        received.append(kwargs["timeout"])
        return connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", recording_connect)

    for read_only in (False, True):
        asyncio.run(execute(path, read_only))

    assert received == [5.0, 5.0]


@both_modes
def test_busy_database_fails_after_the_timeout(path, monkeypatch, read_only):
    monkeypatch.setattr(sqlite_connection, "_BUSY_TIMEOUT_SECONDS", 0.05)

    with write_lock(path):
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            asyncio.run(execute(path, read_only))


@both_modes
def test_logs_expose_neither_parameters_nor_the_path(tmp_path, caplog, read_only):
    path = create(tmp_path / "caminho-sigiloso.db")

    async def run() -> list:
        async with SQLiteConnection(str(path), read_only=read_only) as connection:
            return list(
                await connection.execute_fetchall(
                    "SELECT ?", SQLParameters(("dado-sigiloso",))
                )
            )

    with caplog.at_level(logging.DEBUG):
        assert asyncio.run(run()) == [("dado-sigiloso",)]

    # O aiosqlite registra as chamadas em DEBUG; sem isso, o teste seria vazio.
    assert [r for r in caplog.records if r.name == "aiosqlite"]
    assert "sigilos" not in caplog.text


# Fronteira


def test_connection_knows_no_adapter_domain_or_core():
    source = Path(sqlite_connection.__file__).read_text(encoding="utf-8")
    imported = set()

    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.add(node.module.split(".")[0])

    assert "aiosqlite" in imported
    assert imported <= sys.stdlib_module_names | {"aiosqlite"}
