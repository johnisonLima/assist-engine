"""Leitura segura dos documentos de uma pasta local (ADR-030)."""

import errno
import logging
import os
import stat
import sys
import unicodedata
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn, TypeVar

from infrastructure.knowledge.exceptions import KnowledgeIngestionError


logger = logging.getLogger("assist_engine.knowledge")

T = TypeVar("T")

# Somente sistemas em que a suíte de ingestão foi executada. A presença dos
# recursos POSIX não basta para incluir outro sistema.
_SUPPORTED_PLATFORMS = frozenset({"linux"})
_EXTENSIONS = (".txt", ".md")


@dataclass(frozen=True)
class KnowledgeDocument:
    """Documento lido e normalizado. Todos os textos são dados não confiáveis."""

    document_id: str
    title: str
    source: str
    content: str = field(repr=False)


def load_documents(root: Path) -> tuple[KnowledgeDocument, ...]:
    """Lê todos os documentos abaixo de `root`, ordenados por `document_id`.

    Qualquer documento inválido aborta a leitura com `KnowledgeIngestionError`.
    """
    if sys.platform not in _SUPPORTED_PLATFORMS:
        _fail("operating system is not supported")

    root_fd, reason = _attempt(
        lambda: os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    )

    if root_fd is None:
        _fail(f"cannot open the root directory: {reason}")

    documents: dict[str, KnowledgeDocument] = {}

    try:
        ignored = _load_directory(root_fd, "", documents)
    finally:
        os.close(root_fd)

    if not documents:
        _fail("no documents found")

    # Somente contagens: nomes e conteúdo são dados externos. Falha de logging
    # não interrompe a execução.
    with suppress(Exception):
        logger.info(
            "Knowledge documents loaded: documents=%d ignored_files=%d",
            len(documents),
            ignored,
        )

    return tuple(documents[document_id] for document_id in sorted(documents))


def _load_directory(
    directory_fd: int, prefix: str, documents: dict[str, KnowledgeDocument]
) -> int:
    names, reason = _attempt(lambda: os.listdir(directory_fd))

    if names is None:
        _fail(f"cannot list directory: {reason}", prefix)

    ignored = 0

    # A ordem fixa também torna determinístico qual falha é informada.
    for name in sorted(names):
        if name.startswith("."):
            continue

        path = prefix + name
        status, reason = _attempt(
            lambda: os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        )

        if status is None:
            _fail(f"cannot inspect item: {reason}", path)

        if stat.S_ISLNK(status.st_mode):
            _fail("symbolic links are not allowed", path)

        if stat.S_ISDIR(status.st_mode):
            child_fd = _open(name, directory_fd, path, os.O_DIRECTORY)

            try:
                ignored += _load_directory(child_fd, f"{path}/", documents)
            finally:
                os.close(child_fd)
        elif not name.lower().endswith(_EXTENSIONS):
            ignored += 1
        elif not stat.S_ISREG(status.st_mode):
            _fail("not a regular file", path)
        else:
            document = _load_document(name, directory_fd, path)

            if document.document_id in documents:
                _fail("duplicate document_id", path)

            documents[document.document_id] = document

    return ignored


def _load_document(name: str, directory_fd: int, path: str) -> KnowledgeDocument:
    if not _is_utf8_encodable(path):
        _fail("path is not valid UTF-8", path)

    document_id = unicodedata.normalize("NFC", path)
    title = os.path.splitext(document_id.rpartition("/")[2])[0]

    if not title.strip():
        _fail("file name has no title", path)

    data = _read_file(name, directory_fd, path)
    content, reason = _attempt(lambda: data.decode("utf-8"))

    if content is None:
        _fail(f"invalid content: {reason}", path)

    content = content.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")

    if "\0" in content:
        _fail("invalid content: NUL character", path)

    if not content.strip():
        _fail("invalid content: no text", path)

    return KnowledgeDocument(
        document_id=document_id, title=title, source=document_id, content=content
    )


def _read_file(name: str, directory_fd: int, path: str) -> bytes:
    file_fd = _open(name, directory_fd, path)

    try:
        # O item pode ter sido trocado depois da inspeção; vale o que foi aberto.
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            _fail("not a regular file", path)

        with open(file_fd, "rb", closefd=False) as file:
            data, reason = _attempt(file.read)
    finally:
        os.close(file_fd)

    if data is None:
        _fail(f"cannot read file: {reason}", path)

    return data


def _open(name: str, directory_fd: int, path: str, extra_flags: int = 0) -> int:
    # O_NOFOLLOW recusa um link criado após a inspeção; O_NONBLOCK impede que um
    # FIFO trave a abertura. As constantes não existem em todos os sistemas e por
    # isso não são lidas na importação do módulo.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC | extra_flags
    opened_fd, reason = _attempt(lambda: os.open(name, flags, dir_fd=directory_fd))

    if opened_fd is None:
        _fail(f"cannot open item: {reason}", path)

    return opened_fd


def _attempt(operation: Callable[[], T]) -> tuple[T | None, str]:
    # Devolve somente um motivo seguro. OSError carrega caminhos e
    # UnicodeDecodeError carrega o conteúdo; fora deste `except`, a falha pode ser
    # levantada sem mantê-las como causa ou contexto.
    try:
        return operation(), ""
    except OSError as exc:
        return None, errno.errorcode.get(exc.errno, "OSError")
    except UnicodeDecodeError as exc:
        return None, f"invalid UTF-8 at byte {exc.start}"


def _fail(reason: str, path: str = "") -> NoReturn:
    # `repr` escapa quebras de linha e caracteres de controle do nome.
    location = f" ({path!r})" if path else ""

    raise KnowledgeIngestionError(f"Knowledge ingestion failed: {reason}{location}.")


def _is_utf8_encodable(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
