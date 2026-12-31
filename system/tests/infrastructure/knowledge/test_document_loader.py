import logging
import os
import signal
import socket
import sys
import traceback
from pathlib import Path

import pytest

from infrastructure.knowledge import document_loader
from infrastructure.knowledge.document_loader import load_documents
from infrastructure.knowledge.exceptions import KnowledgeIngestionError


SECRET = "SEGREDO"


@pytest.fixture
def root(tmp_path) -> Path:
    if sys.platform != "linux":
        pytest.skip("a abertura segura da ingestão é suportada somente em Linux")

    path = tmp_path / f"{SECRET}-raiz"
    path.mkdir()
    return path


@pytest.fixture
def outside(tmp_path) -> Path:
    path = tmp_path / f"{SECRET}-fora"
    path.mkdir()
    (path / "a.md").write_text(f"{SECRET} externo")
    return path


def write(root: Path, name: str, content: str | bytes = "texto") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return path


def assert_rejected(root: Path, reason: str, path: str = "") -> None:
    """Verifica a falha, a ausência de dados sensíveis e de descritores abertos."""
    descriptors = len(os.listdir("/proc/self/fd"))

    with pytest.raises(KnowledgeIngestionError) as caught:
        load_documents(root)

    error = caught.value
    shown = "".join(traceback.format_exception(type(error), error, error.__traceback__))

    assert len(os.listdir("/proc/self/fd")) == descriptors
    assert reason in str(error)
    assert not path or repr(path) in str(error)
    assert error.__cause__ is None
    assert error.__context__ is None
    assert SECRET not in shown + repr(error)


def replace_after_inspection(monkeypatch, name: str, replace) -> list[str]:
    """Executa `replace` entre a inspeção de `name` e sua abertura."""
    original = os.stat
    replaced = []

    def stat(path, *args, **kwargs):
        status = original(path, *args, **kwargs)

        if path == name and kwargs.get("dir_fd") is not None and not replaced:
            replaced.append(name)
            replace()

        return status

    monkeypatch.setattr(document_loader.os, "stat", stat)
    return replaced


def test_reads_txt_and_markdown_from_all_subdirectories(root):
    write(root, "b.TXT", "b")
    write(root, "guia/Manual.v2.md", "manual")
    write(root, "guia/interno/a.Md", "a")

    documents = load_documents(root)

    assert [(d.document_id, d.title, d.source, d.content) for d in documents] == [
        ("b.TXT", "b", "b.TXT", "b"),
        ("guia/Manual.v2.md", "Manual.v2", "guia/Manual.v2.md", "manual"),
        ("guia/interno/a.Md", "a", "guia/interno/a.Md", "a"),
    ]


def test_directory_with_an_accepted_extension_is_a_directory(root):
    write(root, "pasta.md/a.txt")

    assert [d.document_id for d in load_documents(root)] == ["pasta.md/a.txt"]


def test_order_does_not_depend_on_the_listing(root, monkeypatch):
    for name in ("b.md", "a.md", "a/z.md", "a-b.md", "c/a.md"):
        write(root, name)

    listdir = os.listdir
    results = []

    for reverse in (False, True):
        monkeypatch.setattr(
            document_loader.os,
            "listdir",
            lambda path, reverse=reverse: sorted(listdir(path), reverse=reverse),
        )
        results.append(load_documents(root))

    assert results[0] == results[1]
    assert [d.document_id for d in results[0]] == [
        "a-b.md",
        "a.md",
        "a/z.md",
        "b.md",
        "c/a.md",
    ]


def test_reported_failure_does_not_depend_on_the_listing(root, monkeypatch):
    for name in ("a.md", "b.md", "c.md"):
        write(root, name, b"")

    listdir = os.listdir

    for reverse in (False, True):
        with monkeypatch.context() as patch:
            patch.setattr(
                document_loader.os,
                "listdir",
                lambda path, reverse=reverse: sorted(listdir(path), reverse=reverse),
            )
            assert_rejected(root, "no text", "a.md")


def test_only_bom_and_line_endings_are_normalized(root):
    write(root, "a.md", "\ufeff\ufeff  Olá\r\n\tcafe\u0301\r\rfim\n\n".encode())

    (document,) = load_documents(root)

    assert document.content == "\ufeff  Olá\n\tcafe\u0301\n\nfim\n\n"


def test_other_extensions_are_counted_but_never_named(root, caplog):
    write(root, "a.md", f"{SECRET} conteúdo")
    write(root, f"{SECRET}.pdf", b"\xff")
    write(root, f"pasta/{SECRET}")

    with caplog.at_level(logging.DEBUG):
        assert len(load_documents(root)) == 1

    assert [record.getMessage() for record in caplog.records] == [
        "Knowledge documents loaded: documents=1 ignored_files=2"
    ]


def test_hidden_items_are_ignored_even_when_links(root, outside):
    write(root, "a.md")
    write(root, ".oculto.md", b"\xff")
    write(root, ".git/b.md", b"\xff")
    (root / ".link").symlink_to(outside)

    assert [d.document_id for d in load_documents(root)] == ["a.md"]


def test_representation_does_not_expose_content(root):
    write(root, "a.md", SECRET)

    assert SECRET not in repr(load_documents(root))


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "no text"),
        (b" \r\n\t", "no text"),
        (b"\xef\xbb\xbf", "no text"),
        (SECRET.encode() + b"\xff", "invalid UTF-8 at byte 7"),
        (SECRET.encode() + b"\xed\xa0\x80", "invalid UTF-8 at byte 7"),
        (SECRET.encode() + b"\0", "NUL"),
    ],
)
def test_one_invalid_document_rejects_the_whole_base(root, caplog, content, reason):
    write(root, "a.md")
    write(root, "sub/b.md", content)
    write(root, "z.md")

    with caplog.at_level(logging.DEBUG):
        assert_rejected(root, reason, "sub/b.md")

    assert not caplog.records


@pytest.mark.parametrize("names", [(), ("a.pdf",), (".a.md",)])
def test_base_without_documents_is_rejected(root, names):
    for name in names:
        write(root, name)

    assert_rejected(root, "no documents")


def test_invalid_root_is_rejected(root):
    assert_rejected(root / "ausente", "ENOENT")
    assert_rejected(write(root, "a.md"), "ENOTDIR")


def test_root_may_be_a_link(root, tmp_path):
    write(root, "a.md")
    link = tmp_path / "link"
    link.symlink_to(root)

    assert load_documents(link) == load_documents(root)


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0,
    reason="o superusuário ignora permissões",
)
@pytest.mark.parametrize("name", ["sub", "sub/b.md"])
def test_item_without_permission_is_rejected(root, name):
    write(root, "a.md")
    write(root, "sub/b.md")
    (root / name).chmod(0)

    try:
        assert_rejected(root, "EACCES", name)
    finally:
        (root / name).chmod(0o700)


@pytest.mark.parametrize("operation", ["listdir", "stat"])
def test_listing_and_inspection_failures_are_not_silent(root, monkeypatch, operation):
    write(root, "sub/b.md")
    original = getattr(os, operation)
    calls = []

    def failing(path, *args, **kwargs):
        # A segunda chamada por descritor ocorre dentro da subpasta.
        if isinstance(path, int) or kwargs.get("dir_fd") is not None:
            calls.append(path)
            if len(calls) == 2:
                raise OSError(5, SECRET, f"/{SECRET}")

        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(document_loader.os, operation, failing)

        with pytest.raises(KnowledgeIngestionError, match="EIO") as caught:
            load_documents(root)

    assert SECRET not in str(caught.value)
    assert caught.value.__context__ is None


@pytest.mark.parametrize("name", ["link", "link.md", "link.pdf", "sub/link.md"])
@pytest.mark.parametrize("target", ["inside", "outside", "directory", "broken", "loop"])
def test_every_visible_link_is_rejected(root, outside, name, target):
    inside = write(root, "a.md")
    link = root / name
    link.parent.mkdir(exist_ok=True)
    link.symlink_to(
        {
            "inside": inside,
            "outside": outside / "a.md",
            "directory": outside,
            "broken": root / "ausente",
            "loop": link,
        }[target]
    )

    assert_rejected(root, "symbolic links", name)


def test_file_replaced_by_a_link_is_not_followed(root, outside, monkeypatch):
    path = write(root, "sub/b.md")

    def replace():
        path.unlink()
        path.symlink_to(outside / "a.md")

    replaced = replace_after_inspection(monkeypatch, "b.md", replace)

    assert_rejected(root, "ELOOP", "sub/b.md")
    assert replaced


def test_directory_replaced_by_a_link_is_not_followed(root, outside, monkeypatch):
    write(root, "sub/a.md")

    def replace():
        (root / "sub").rename(root / ".sub")
        (root / "sub").symlink_to(outside)

    replaced = replace_after_inspection(monkeypatch, "sub", replace)

    assert_rejected(root, "cannot open item", "sub")
    assert replaced


def test_opened_directory_is_kept_when_its_path_is_replaced(root, outside, monkeypatch):
    write(root, "sub/a.md", "interno")

    def replace():
        (root / "sub").rename(root / ".sub")
        (root / "sub").symlink_to(outside)

    replaced = replace_after_inspection(monkeypatch, "a.md", replace)

    assert [d.content for d in load_documents(root)] == ["interno"]
    assert replaced


def test_file_replaced_by_a_fifo_does_not_block(root, monkeypatch):
    path = write(root, "b.md")

    def replace():
        path.unlink()
        os.mkfifo(path)

    def interrupt(*args):
        raise TimeoutError

    replaced = replace_after_inspection(monkeypatch, "b.md", replace)
    # Uma abertura bloqueante deve reprovar o teste, não travar a suíte.
    previous = signal.signal(signal.SIGALRM, interrupt)
    signal.alarm(5)

    try:
        assert_rejected(root, "not a regular file", "b.md")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)

    assert replaced


def test_special_files_are_rejected_only_with_accepted_extensions(root, monkeypatch):
    write(root, "a.md")
    os.mkfifo(root / "fila")
    assert len(load_documents(root)) == 1

    # Caminho relativo: o de um socket tem tamanho máximo reduzido.
    monkeypatch.chdir(root)
    with socket.socket(socket.AF_UNIX) as server:
        server.bind("b.md")
        assert_rejected(root, "not a regular file", "b.md")


def test_document_id_is_normalized_and_must_be_unique(root):
    write(root, "cafe\u0301.md")
    (document,) = load_documents(root)
    assert (document.document_id, document.title) == ("caf\u00e9.md", "caf\u00e9")

    write(root, "caf\u00e9.md")
    if len(os.listdir(root)) == 1:
        pytest.skip("o sistema de arquivos normaliza os nomes")
    assert_rejected(root, "duplicate document_id")


def test_name_without_utf8_representation_is_rejected(root):
    try:
        write(root, os.fsdecode(b"a\xff.md"))
    except OSError:
        pytest.skip("o sistema de arquivos exige nomes em UTF-8")

    assert_rejected(root, "path is not valid UTF-8", "a\udcff.md")


def test_name_without_title_is_rejected(root):
    write(root, " .md")

    assert_rejected(root, "no title", " .md")


def test_path_is_escaped_in_the_message(root):
    write(root, "a\n\x1b[31m.md", b"")

    with pytest.raises(KnowledgeIngestionError) as caught:
        load_documents(root)

    assert str(caught.value).isprintable()


def test_successful_read_closes_all_descriptors(root):
    write(root, "sub/interno/a.md")
    descriptors = len(os.listdir("/proc/self/fd"))

    load_documents(root)

    assert len(os.listdir("/proc/self/fd")) == descriptors


def test_unexpected_errors_propagate(root, monkeypatch):
    write(root, "sub/a.md")
    descriptors = len(os.listdir("/proc/self/fd"))

    def failing(*args):
        raise RuntimeError("inesperado")

    # Restaurada antes do fim do teste, porque o pytest usa a mesma função.
    with monkeypatch.context() as patch:
        patch.setattr(document_loader.unicodedata, "normalize", failing)

        with pytest.raises(RuntimeError, match="inesperado"):
            load_documents(root)

    assert len(os.listdir("/proc/self/fd")) == descriptors


def test_logging_failure_does_not_interrupt_the_ingestion(root, monkeypatch):
    write(root, "a.md")

    def failing(*args):
        raise RuntimeError

    monkeypatch.setattr(document_loader.logger, "info", failing)

    assert len(load_documents(root)) == 1


@pytest.mark.parametrize("platform", ["darwin", "win32", "freebsd14", "cygwin"])
def test_other_systems_are_refused_before_any_file_access(
    tmp_path, monkeypatch, platform
):
    accesses = []

    with monkeypatch.context() as patch:
        patch.setattr(document_loader.sys, "platform", platform)
        for name in ("open", "stat", "listdir"):
            patch.setattr(document_loader.os, name, lambda *a, **k: accesses.append(a))

        try:
            load_documents(tmp_path)
        except KnowledgeIngestionError as error:
            message = str(error)

    assert "operating system is not supported" in message
    assert not accesses
