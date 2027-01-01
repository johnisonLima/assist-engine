import sqlite3
from collections.abc import Iterable
from pathlib import Path

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider
from infrastructure.memory.validation import validate_append, validate_read
from infrastructure.sqlite_connection import SQLiteConnection, SQLParameters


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

        parameters = SQLParameters(
            (conversation_id.value, min(limit, _MAX_SQLITE_INTEGER))
        )

        try:
            async with SQLiteConnection(
                self._database_path, read_only=False
            ) as connection:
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
            async with SQLiteConnection(
                self._database_path, read_only=False
            ) as connection:
                await connection.execute(_CREATE_TABLE)
                # IMMEDIATE obtém o bloqueio de escrita antes de ler a última
                # sequência. Sem COMMIT, por falha ou cancelamento, o encerramento
                # da conexão reverte a transação.
                await connection.execute("BEGIN IMMEDIATE")
                ((last_sequence,),) = await connection.execute_fetchall(
                    _SELECT_LAST_SEQUENCE, SQLParameters((conversation_id.value,))
                )
                await connection.executemany(
                    _INSERT,
                    SQLParameters(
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
