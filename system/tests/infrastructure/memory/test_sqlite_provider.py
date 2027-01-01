import asyncio
import logging
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import pytest

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from infrastructure import sqlite_connection
from infrastructure.memory import sqlite_provider
from infrastructure.memory.sqlite_provider import SQLiteMemoryProvider


CONVERSATION = ConversationId("conversa-sigilosa")
ENTRIES = (
    MemoryEntry(role=MessageRole.USER, content="pergunta-sigilosa"),
    MemoryEntry(role=MessageRole.ASSISTANT, content="resposta-sigilosa"),
)
TIMEOUT = 5


@pytest.fixture
def path(tmp_path) -> Path:
    return tmp_path / "memory.db"


def append(path: Path, entries: tuple[MemoryEntry, ...] = ENTRIES) -> None:
    asyncio.run(SQLiteMemoryProvider(path).append_entries(CONVERSATION, entries))


def read(path: Path, limit: int = 100) -> tuple[MemoryEntry, ...]:
    return asyncio.run(SQLiteMemoryProvider(path).get_entries(CONVERSATION, limit))


async def wait_until_set(event: threading.Event) -> None:
    """Aguarda sem bloquear o event loop; falha, em vez de travar, se não ocorrer."""
    deadline = time.monotonic() + TIMEOUT
    while not event.is_set():
        assert time.monotonic() < deadline, "evento esperado não ocorreu"
        await asyncio.sleep(0)


@contextmanager
def write_lock(path: Path) -> Iterator[sqlite3.Connection]:
    """Mantém o banco bloqueado por outra conexão."""
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        connection.execute("BEGIN EXCLUSIVE")
        yield connection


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


# Persistência e estrutura


def test_entries_survive_a_new_provider_instance(path):
    append(path)
    append(path)

    entries = read(path)

    assert [entry.sequence for entry in entries] == [1, 2, 3, 4]
    assert [entry.content for entry in entries] == [e.content for e in ENTRIES * 2]


def test_missing_database_is_created_on_first_use(path):
    assert not path.exists()

    assert read(path) == ()

    assert path.exists()


def test_concurrent_first_use_creates_the_database_once(path):
    async def run() -> None:
        await asyncio.gather(
            *(
                SQLiteMemoryProvider(path).append_entries(CONVERSATION, ENTRIES)
                for _ in range(10)
            )
        )

    asyncio.run(run())

    assert [entry.sequence for entry in read(path)] == list(range(1, 21))


def test_queries_use_the_conversation_and_sequence_index(path):
    append(path)

    with closing(sqlite3.connect(path)) as connection:
        for query, parameters in (
            (sqlite_provider._SELECT_LATEST, ("a", 1)),
            (sqlite_provider._SELECT_LAST_SEQUENCE, ("a",)),
        ):
            plan = connection.execute(
                f"EXPLAIN QUERY PLAN {query}", parameters
            ).fetchall()
            details = " ".join(row[-1] for row in plan)

            assert "USING INDEX" in details or "USING COVERING INDEX" in details
            assert "conversation_id=?" in details
            assert "SCAN" not in details
            assert "TEMP B-TREE" not in details


@pytest.mark.parametrize("database_path", ["", "  ", ":memory:"])
def test_temporary_database_is_rejected(database_path):
    with pytest.raises(ValueError):
        SQLiteMemoryProvider(database_path)


# Falhas


def test_failed_append_is_rolled_back_and_preserves_the_cause(path):
    append(path)
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "CREATE TRIGGER fail BEFORE INSERT ON memory_entries "
            "WHEN NEW.role = 'assistant' BEGIN SELECT RAISE(ABORT, 'falha'); END"
        )

    with pytest.raises(MemoryProviderError) as error:
        append(path)

    assert isinstance(error.value.__cause__, sqlite3.Error)
    assert "sigilosa" not in str(error.value)
    assert len(read(path)) == 2


@pytest.mark.parametrize("operation", [append, read])
def test_inaccessible_database_is_a_provider_failure(tmp_path, operation):
    with pytest.raises(MemoryProviderError) as error:
        operation(tmp_path / "ausente" / "memory.db")

    assert isinstance(error.value.__cause__, sqlite3.OperationalError)


@pytest.mark.parametrize("operation", [append, read])
def test_corrupted_file_is_a_provider_failure(path, operation):
    path.write_bytes(b"isto nao e um banco sqlite" * 100)

    with pytest.raises(MemoryProviderError) as error:
        operation(path)

    assert isinstance(error.value.__cause__, sqlite3.DatabaseError)


@pytest.mark.parametrize("operation", [append, read])
def test_busy_database_is_a_provider_failure(path, operation, monkeypatch):
    append(path)
    monkeypatch.setattr(sqlite_connection, "_BUSY_TIMEOUT_SECONDS", 0.05)

    with write_lock(path):
        with pytest.raises(MemoryProviderError) as error:
            operation(path)

    assert isinstance(error.value.__cause__, sqlite3.OperationalError)
    assert len(read(path)) == 2


@pytest.mark.parametrize(
    "role, content", [("system", "Olá"), ("user", " "), ("user", b"x")]
)
def test_invalid_stored_entry_is_a_provider_failure(path, role, content):
    append(path)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE memory_entries SET role = ?, content = ? WHERE sequence = 1",
            (role, content),
        )

    with pytest.raises(MemoryProviderError) as error:
        read(path)

    assert isinstance(error.value.__cause__, (TypeError, ValueError))


# Assincronia


def test_waiting_for_the_database_does_not_block_the_event_loop(path):
    append(path)

    async def run() -> None:
        with write_lock(path) as lock:
            operation = asyncio.create_task(
                SQLiteMemoryProvider(path).append_entries(CONVERSATION, ENTRIES)
            )
            # O bloqueio só é liberado por este mesmo event loop.
            await asyncio.sleep(0.1)
            assert not operation.done()
            lock.execute("ROLLBACK")
            await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())

    assert len(read(path)) == 4


@pytest.mark.parametrize("cancellations", [1, 2, 3])
def test_cancellation_is_preserved_and_stores_nothing(path, cancellations):
    append(path)

    async def run() -> None:
        with write_lock(path) as lock:
            operation = asyncio.create_task(
                SQLiteMemoryProvider(path).append_entries(CONVERSATION, ENTRIES)
            )
            await asyncio.sleep(0.1)
            # A conexão só pode ser encerrada depois da chamada em andamento.
            for _ in range(cancellations):
                operation.cancel()
                await asyncio.sleep(0)
            lock.execute("ROLLBACK")

            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())

    assert len(read(path)) == 2


@pytest.mark.parametrize("cancellations", [1, 2, 3])
def test_cancellation_while_opening_closes_the_connection(
    path, monkeypatch, cancellations
):
    # O fechamento é verificado por `no_leaked_connections`.
    connect = sqlite3.connect
    opening = threading.Event()
    release = threading.Event()

    def slow_connect(*args, **kwargs):
        opening.set()
        release.wait(TIMEOUT)
        return connect(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", slow_connect)

    async def run() -> None:
        operation = asyncio.create_task(
            SQLiteMemoryProvider(path).append_entries(CONVERSATION, ENTRIES)
        )
        await wait_until_set(opening)
        for _ in range(cancellations):
            operation.cancel()
            await asyncio.sleep(0)
        release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())

    assert read(path) == ()


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
@pytest.mark.parametrize("cycles", range(6))
def test_event_loop_shutdown_closes_connections_in_use(path, cycles):
    async def run() -> list[asyncio.Task[None]]:
        provider = SQLiteMemoryProvider(path)
        operations = [
            asyncio.create_task(provider.append_entries(CONVERSATION, ENTRIES))
            for _ in range(10)
        ]
        for _ in range(cycles):
            await asyncio.sleep(0)
        # As tarefas restantes são canceladas por `asyncio.run`.
        return operations

    asyncio.run(run())

    assert len(read(path)) % 2 == 0


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_failure_while_opening_waits_for_the_connection_thread(tmp_path):
    # Sem a espera, a thread tentaria usar um event loop já encerrado.
    for _ in range(50):
        with pytest.raises(MemoryProviderError):
            read(tmp_path / "ausente" / "memory.db")


def test_cancellation_prevails_over_a_failure_while_opening(
    tmp_path, monkeypatch, caplog
):
    opening = threading.Event()
    release = threading.Event()

    def failing_connect(*args, **kwargs):
        opening.set()
        release.wait(TIMEOUT)
        raise sqlite3.OperationalError("falha simulada")

    monkeypatch.setattr(sqlite3, "connect", failing_connect)

    async def run() -> None:
        operation = asyncio.create_task(
            SQLiteMemoryProvider(tmp_path / "memory.db").get_entries(CONVERSATION, 1)
        )
        await wait_until_set(opening)
        operation.cancel()
        await asyncio.sleep(0)
        release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())

    # O chamador já recebeu o desfecho: nada resta para o asyncio registrar.
    assert not [r for r in caplog.records if r.name == "asyncio"]


def test_cancellation_after_a_failure_while_opening_is_not_lost(tmp_path, monkeypatch):
    stopping = threading.Event()
    release = threading.Event()

    def slow_close(connection) -> None:
        stopping.set()
        release.wait(TIMEOUT)

    monkeypatch.setattr(
        sqlite_connection.SQLiteConnection, "_close_opened", slow_close
    )

    async def run() -> None:
        operation = asyncio.create_task(
            SQLiteMemoryProvider(tmp_path / "ausente" / "memory.db").get_entries(
                CONVERSATION, 1
            )
        )
        await wait_until_set(stopping)
        # Garante que a falha já foi entregue e a operação aguarda a thread.
        await asyncio.sleep(0.05)
        operation.cancel()
        await asyncio.sleep(0)
        release.set()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, TIMEOUT)

    asyncio.run(run())


# Logs


def test_logs_never_expose_conversation_data(path, caplog):
    with caplog.at_level(logging.DEBUG):
        append(path)
        read(path)

    # O aiosqlite registra as chamadas em DEBUG; sem isso, o teste seria vazio.
    assert [r for r in caplog.records if r.name == "aiosqlite"]
    assert "sigilosa" not in caplog.text
