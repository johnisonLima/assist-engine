import asyncio
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from types import TracebackType

import aiosqlite

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider
from infrastructure.memory.validation import validate_append, validate_read


# Espera máxima por um bloqueio mantido por outra conexão.
_BUSY_TIMEOUT_SECONDS = 5.0

_MAX_SQLITE_INTEGER = 2**63 - 1

# A chave primária é também o índice das consultas por conversa e sequência.
_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS memory_entries (
    conversation_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (conversation_id, sequence)
)
"""

_SELECT_LATEST = """
SELECT role, content, sequence
FROM memory_entries
WHERE conversation_id = ?
ORDER BY sequence DESC
LIMIT ?
"""

_SELECT_LAST_SEQUENCE = """
SELECT COALESCE(MAX(sequence), 0) FROM memory_entries WHERE conversation_id = ?
"""

_INSERT = """
INSERT INTO memory_entries (conversation_id, sequence, role, content)
VALUES (?, ?, ?, ?)
"""


class _Parameters(tuple[object, ...]):
    """Parâmetros SQL omitidos do `repr`.

    O aiosqlite registra as chamadas em nível DEBUG, incluindo os argumentos;
    sem isto, o conteúdo das mensagens chegaria aos logs.
    """

    def __repr__(self) -> str:
        return "<omitted>"


class _Connection(aiosqlite.Connection):
    """Conexão que só devolve o controle depois de encerrada por completo.

    O aiosqlite 0.22 não garante isso quando a abertura falha ou é cancelada, nem
    sob cancelamentos repetidos: a conexão poderia ficar aberta, e sua thread,
    usar um event loop já encerrado.
    """

    def __init__(self, database_path: str) -> None:
        super().__init__(self._open, iter_chunk_size=64)
        self._database_path = database_path
        self._opened: sqlite3.Connection | None = None
        self._stopping: asyncio.Future[object] | None = None

    def _open(self) -> sqlite3.Connection:
        # isolation_level=None: as transações são somente as explícitas.
        self._opened = sqlite3.connect(
            self._database_path, timeout=_BUSY_TIMEOUT_SECONDS, isolation_level=None
        )
        return self._opened

    def _close_opened(self) -> None:
        if self._opened is not None:
            self._opened.close()

    def stop(self) -> asyncio.Future[object] | None:
        # Executado na thread da conexão, antes de ela parar. Fechar de novo uma
        # conexão já fechada não tem efeito.
        self._tx.put_nowait((None, self._close_opened))
        self._stopping = super().stop()

        # `shield`: cancelar quem aguarda não pode aparentar o fim da thread.
        return self._stopping and asyncio.shield(self._stopping)

    async def __aenter__(self) -> "_Connection":
        try:
            await super().__aenter__()
        except BaseException:
            await self._wait_until_stopped()
            raise

        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        try:
            await self.close()
        finally:
            await self._wait_until_stopped()

    async def _wait_until_stopped(self) -> None:
        """Aguarda a thread mesmo se cancelado; o cancelamento é repassado ao fim."""
        cancellation: asyncio.CancelledError | None = None

        while self._stopping is not None and not self._stopping.done():
            try:
                await asyncio.wait({self._stopping})
            except asyncio.CancelledError as exc:
                cancellation = exc

        if cancellation is not None:
            raise cancellation


class SQLiteMemoryProvider(IMemoryProvider):
    """Memória persistida em um arquivo SQLite local (ADR-027).

    Cada operação abre e encerra a própria conexão: não há estado compartilhado
    entre tarefas nem recurso a ser fechado por quem usa o provider. O arquivo e
    a tabela são criados no primeiro uso; o diretório precisa existir.

    Um cancelamento só é entregue depois que a chamada em andamento termina e a
    conexão é encerrada; com o banco bloqueado, isso pode levar até o tempo máximo
    de espera. Durante ou após o COMMIT, ele não informa se o conjunto foi gravado:
    repetir a operação pode duplicá-lo. A gravação nunca é parcial.
    """

    def __init__(self, database_path: str | Path) -> None:
        path = str(database_path)

        # Bancos temporários do SQLite se perderiam ao fim de cada operação.
        if not path.strip() or path == ":memory:":
            raise ValueError("SQLite database_path must be a file path.")

        self._database_path = path

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        validate_read(conversation_id, limit)

        parameters = _Parameters(
            (conversation_id.value, min(limit, _MAX_SQLITE_INTEGER))
        )

        try:
            async with _Connection(self._database_path) as connection:
                await connection.execute(_CREATE_TABLE)
                rows = await connection.execute_fetchall(_SELECT_LATEST, parameters)
        except sqlite3.Error as exc:
            raise MemoryProviderError("SQLite failed to read memory entries.") from exc

        # A consulta seleciona da mais recente para a mais antiga.
        return tuple(reversed(_to_entries(rows)))

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        validate_append(conversation_id, entries)

        if not entries:
            return

        try:
            async with _Connection(self._database_path) as connection:
                await connection.execute(_CREATE_TABLE)
                # IMMEDIATE obtém o bloqueio de escrita antes de ler a última
                # sequência. Sem COMMIT, por falha ou cancelamento, o encerramento
                # da conexão reverte a transação.
                await connection.execute("BEGIN IMMEDIATE")
                ((last_sequence,),) = await connection.execute_fetchall(
                    _SELECT_LAST_SEQUENCE, _Parameters((conversation_id.value,))
                )
                await connection.executemany(
                    _INSERT,
                    _Parameters(
                        (
                            conversation_id.value,
                            sequence,
                            entry.role.value,
                            entry.content,
                        )
                        for sequence, entry in enumerate(
                            entries, start=last_sequence + 1
                        )
                    ),
                )
                await connection.commit()
        except sqlite3.Error as exc:
            raise MemoryProviderError(
                "SQLite failed to append memory entries."
            ) from exc


def _to_entries(rows: Iterable[tuple[str, str, int]]) -> list[MemoryEntry]:
    try:
        return [
            MemoryEntry(role=MessageRole(role), content=content, sequence=sequence)
            for role, content, sequence in rows
        ]
    except (TypeError, ValueError) as exc:
        raise MemoryProviderError("SQLite returned an invalid memory entry.") from exc
