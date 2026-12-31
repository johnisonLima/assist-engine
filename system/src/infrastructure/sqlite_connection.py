"""Conexão SQLite compartilhada pelos adapters; interna à infraestrutura (ADR-034).

Contém somente a conexão e seus recursos: SQL, esquema, mapeamento e conversão de
erros pertencem a cada adapter.
"""

import asyncio
import sqlite3
from pathlib import Path
from types import TracebackType

import aiosqlite


# Espera máxima por um bloqueio mantido por outra conexão.
_BUSY_TIMEOUT_SECONDS = 5.0


class SQLParameters(tuple[object, ...]):
    """Parâmetros SQL omitidos do `repr`.

    O aiosqlite registra as chamadas em nível DEBUG, incluindo os argumentos;
    sem isto, os dados consultados ou gravados chegariam aos logs.
    """

    def __repr__(self) -> str:
        return "<omitted>"


class SQLiteConnection(aiosqlite.Connection):
    """Conexão que só devolve o controle depois de encerrada por completo.

    O aiosqlite 0.22 não garante isso quando a abertura falha ou é cancelada, nem
    sob cancelamentos repetidos: a conexão poderia ficar aberta, e sua thread,
    usar um event loop já encerrado.

    Com `read_only=False`, o arquivo é criado se não existir. Com `read_only=True`,
    o banco precisa existir, e a conexão não cria o arquivo nem altera o conteúdo
    ou o esquema.

    Os erros são os do `sqlite3`: convertê-los cabe a quem usa a conexão.
    """

    def __init__(self, database_path: str, *, read_only: bool) -> None:
        super().__init__(self._open, iter_chunk_size=64)
        self._database_path = database_path
        self._read_only = read_only
        self._opened: sqlite3.Connection | None = None
        self._stopping: asyncio.Future[object] | None = None

    def _open(self) -> sqlite3.Connection:
        database = self._database_path

        if self._read_only:
            database = _existing_database_uri(database)

        # isolation_level=None: as transações são somente as explícitas.
        self._opened = sqlite3.connect(
            database,
            timeout=_BUSY_TIMEOUT_SECONDS,
            isolation_level=None,
            uri=self._read_only,
        )

        if self._read_only:
            self._opened.execute("PRAGMA query_only = ON")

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

    async def __aenter__(self) -> "SQLiteConnection":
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


def _existing_database_uri(database_path: str) -> str:
    """URI que só abre um arquivo existente.

    `mode=ro` não serve: impediria recuperar o journal deixado por um processo
    interrompido durante uma gravação, e a leitura falharia.
    """
    # Em uma URI, o SQLite ignora o que segue o NUL e abriria outro arquivo.
    if "\0" in database_path:
        raise ValueError("SQLite database_path cannot contain a null character.")

    return f"{Path(database_path).absolute().as_uri()}?mode=rw"
