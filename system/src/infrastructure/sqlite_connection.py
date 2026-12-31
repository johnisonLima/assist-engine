"""Conexão SQLite compartilhada pelos adapters; interna à infraestrutura (ADR-034).

Contém somente a conexão e seus recursos: SQL, esquema, mapeamento e conversão de
erros pertencem a cada adapter.
"""

import asyncio
import sqlite3
from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Any

import aiosqlite


# Espera máxima por um bloqueio mantido por outra conexão.
_BUSY_TIMEOUT_SECONDS = 5.0

# Tudo o que uma conexão somente leitura pode executar. A lista é de permissões:
# qualquer outra ação, inclusive as de versões futuras do SQLite, é recusada.
_READ_ONLY_ACTIONS = frozenset(
    {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
        sqlite3.SQLITE_TRANSACTION,
    }
)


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
    o banco precisa existir, e nenhum comando SQL altera o conteúdo, o esquema ou a
    configuração do banco, nem cria outros bancos:

    - o authorizer só aceita consultas e transações de leitura. Todo PRAGMA é
      recusado, inclusive os de consulta e o que desligaria `query_only`;
    - extensões nativas não podem ser habilitadas nem carregadas, por método ou por
      SQL: seu código não passaria pelo authorizer;
    - o `backup` de outra `SQLiteConnection` não a aceita como destino: a cópia
      substituiria todo o banco sem executar SQL;
    - `query_only` permanece como segunda barreira e impede reservar o banco para
      gravação.

    A recuperação de uma gravação interrompida continua possível: o próprio SQLite
    a executa na primeira leitura, sem passar por essas barreiras. Por isso, o
    arquivo ainda pode mudar por recuperação ou por checkpoint do WAL, sem mudar os
    dados confirmados. Em um banco WAL, a leitura também usa os arquivos auxiliares
    `-wal` e `-shm`, criados se não existirem.

    Limites: a proteção vale para os comandos SQL executados por esta classe. Não é
    uma barreira contra código que acesse a conexão `sqlite3` interna, inclusive
    pela propriedade `connection` de um cursor, nem contra o `backup` iniciado por
    uma conexão de outra classe. Tabelas virtuais que dependem de PRAGMA, como as do
    FTS5, não podem ser consultadas neste modo, e `iterdump` falha pelo mesmo motivo.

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
            # Nesta ordem: o authorizer também recusaria este PRAGMA.
            self._opened.execute("PRAGMA query_only = ON")
            self._opened.set_authorizer(_authorize_read_only)

        return self._opened

    async def set_authorizer(
        self, authorizer_callback: Callable[..., int] | None
    ) -> None:
        # Só há um authorizer por conexão: outro removeria a proteção.
        if self._read_only:
            raise sqlite3.ProgrammingError(
                "The authorizer of a read-only connection cannot be replaced."
            )

        await super().set_authorizer(authorizer_callback)

    async def enable_load_extension(self, value: bool) -> None:
        if self._read_only and value:
            raise sqlite3.ProgrammingError(
                "A read-only connection cannot enable extension loading."
            )

        await super().enable_load_extension(value)

    async def load_extension(self, path: str) -> None:
        # Recusado à parte: o `sqlite3` tenta carregar a extensão por este método
        # mesmo sem a habilitação anterior.
        if self._read_only:
            raise sqlite3.ProgrammingError(
                "A read-only connection cannot load extensions."
            )

        await super().load_extension(path)

    async def backup(
        self, target: aiosqlite.Connection | sqlite3.Connection, **options: Any
    ) -> None:
        # Quem precisa de proteção é o destino; a origem é somente lida.
        if isinstance(target, SQLiteConnection) and target._read_only:
            raise sqlite3.ProgrammingError(
                "A read-only connection cannot be the target of a backup."
            )

        await super().backup(target, **options)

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


def _authorize_read_only(
    action: int, _first: str | None, second: str | None, *_: str | None
) -> int:
    """Consultado pelo SQLite ao preparar cada comando, antes de executá-lo."""
    if action not in _READ_ONLY_ACTIONS:
        return sqlite3.SQLITE_DENY

    # Em SQLITE_FUNCTION, o segundo argumento é o nome registrado da função, qualquer
    # que seja a grafia usada no comando.
    if action == sqlite3.SQLITE_FUNCTION and second == "load_extension":
        return sqlite3.SQLITE_DENY

    return sqlite3.SQLITE_OK


def _existing_database_uri(database_path: str) -> str:
    """URI que só abre um arquivo existente.

    `mode=ro` não serve: impediria recuperar o journal deixado por um processo
    interrompido durante uma gravação, e a leitura falharia.
    """
    # Em uma URI, o SQLite ignora o que segue o NUL e abriria outro arquivo.
    if "\0" in database_path:
        raise ValueError("SQLite database_path cannot contain a null character.")

    return f"{Path(database_path).absolute().as_uri()}?mode=rw"
