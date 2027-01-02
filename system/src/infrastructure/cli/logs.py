"""Registros técnicos da CLI, somente em arquivo (ADR-036, D14)."""

import copy
import logging
import os
import traceback
from collections.abc import Mapping
from contextlib import suppress
from io import TextIOWrapper
from logging.handlers import RotatingFileHandler
from pathlib import Path


logger = logging.getLogger("assist_engine.cli")

_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3


def configure_logging(environ: Mapping[str, str]) -> bool:
    """Direciona os registros ao arquivo e informa se ele pôde ser usado.

    Deve preceder a importação da composição: com `OPENAI_LOG`, o SDK da OpenAI
    acrescentaria um handler no terminal se não encontrasse outro.
    """
    root = logging.getLogger()

    for handler in root.handlers[:]:
        if isinstance(handler, (_PrivateFileHandler, _DiscardHandler)):
            root.removeHandler(handler)
            handler.close()

    try:
        root.addHandler(_open_handler(environ))
    except (OSError, RuntimeError, ValueError):
        # Sem nenhum handler, o Python escreveria os registros no terminal.
        root.addHandler(_DiscardHandler())
        return False

    return True


def log_unexpected(exc: BaseException) -> None:
    # Falha de logging não altera o tratamento do erro.
    with suppress(Exception):
        logger.error("Unexpected CLI failure: %s", _describe(exc))


class _DiscardHandler(logging.NullHandler):
    """Descarta os registros quando o arquivo não pode ser usado."""


class _PrivateFileHandler(RotatingFileHandler):
    """Arquivo com rotação, acessível somente ao usuário que executa a CLI."""

    def _open(self) -> TextIOWrapper:
        stream = open(
            self.baseFilename,
            self.mode,
            encoding=self.encoding,
            errors=self.errors,
            opener=lambda path, flags: os.open(path, flags, 0o600),
        )

        try:
            # O arquivo pode já existir com outras permissões.
            os.chmod(self.baseFilename, 0o600)
        except OSError:
            stream.close()
            raise

        return stream

    def handleError(self, record: logging.LogRecord) -> None:
        # O padrão escreve o traceback e a mensagem no terminal.
        pass


class _SafeFormatter(logging.Formatter):
    """Descreve exceções sem suas mensagens, que podem conter dados da conversa."""

    def format(self, record: logging.LogRecord) -> str:
        # Outro formatter pode ter guardado no registro o traceback completo.
        record = copy.copy(record)
        record.exc_text = None
        return super().format(record)

    def formatException(self, ei: tuple) -> str:
        return _describe(ei[1])


def _open_handler(environ: Mapping[str, str]) -> logging.Handler:
    configured = environ.get("CLI_LOG_PATH", "")

    if configured.strip():
        path = Path(configured)
    else:
        path = Path.home() / ".local" / "state" / "assist-engine" / "cli.log"
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    # As permissões de um dispositivo, como /dev/null, não podem ser alteradas.
    if path.exists() and not path.is_file():
        raise ValueError("CLI log path must be a regular file.")

    handler = _PrivateFileHandler(
        path,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
        errors="backslashreplace",
    )
    # Níveis inferiores de bibliotecas podem incluir conteúdo das solicitações.
    handler.setLevel(logging.WARNING)
    handler.setFormatter(_SafeFormatter(_FORMAT))
    return handler


def _describe(exc: BaseException | None) -> str:
    """Descreve a falha e suas causas por tipo e localização, sem as mensagens."""
    descriptions: list[str] = []
    seen: set[int] = set()

    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        frames = "".join(
            f"\n  {frame.filename}:{frame.lineno} in {frame.name}"
            for frame in traceback.extract_tb(exc.__traceback__)
        )
        descriptions.append(f"{type(exc).__name__}{frames}")

        if exc.__cause__ is not None or exc.__suppress_context__:
            exc = exc.__cause__
        else:
            exc = exc.__context__

    return "\ncaused by ".join(descriptions)
