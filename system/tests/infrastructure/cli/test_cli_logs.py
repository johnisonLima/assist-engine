import logging
import stat

import pytest

from infrastructure.cli import logs
from infrastructure.cli.logs import log_unexpected


@pytest.fixture(autouse=True)
def root(monkeypatch):
    """Logger raiz restaurado ao final."""
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    yield root
    for handler in root.handlers:
        if type(handler).__module__ == logs.__name__:
            handler.close()


def configure_logging(environ: dict[str, str]) -> bool:
    # Sem os handlers que o pytest acrescenta na execução de cada teste: na CLI
    # eles não existem, e aqui impediriam o Python de escrever no terminal.
    root = logging.getLogger()
    for handler in root.handlers[:]:
        if type(handler).__module__ != logs.__name__:
            root.removeHandler(handler)
    return logs.configure_logging(environ)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "cli.log"


def mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def fail(message: str) -> Exception:
    try:
        try:
            raise KeyError(message)
        except KeyError as exc:
            raise RuntimeError(message) from exc
    except RuntimeError as exc:
        return exc


@pytest.mark.parametrize("configured", [{}, {"CLI_LOG_PATH": "  "}])
def test_default_path_is_private(monkeypatch, tmp_path, configured):
    monkeypatch.setenv("HOME", str(tmp_path))

    assert configure_logging(configured)

    path = tmp_path / ".local/state/assist-engine/cli.log"
    assert mode(path) == 0o600
    assert mode(path.parent) == 0o700


def test_configured_path_replaces_the_default(monkeypatch, tmp_path, path):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    assert configure_logging({"CLI_LOG_PATH": str(path)})

    assert path.exists()
    assert not (tmp_path / "home").exists()


def test_an_existing_file_is_kept_and_becomes_private(path):
    path.write_text("anterior\n")
    path.chmod(0o644)

    configure_logging({"CLI_LOG_PATH": str(path)})
    log_unexpected(RuntimeError())

    assert mode(path) == 0o600
    assert path.read_text().startswith("anterior\n")
    assert "RuntimeError" in path.read_text()


def test_rotation_is_limited_and_private(monkeypatch, tmp_path, path):
    monkeypatch.setattr(logs, "_MAX_BYTES", 300)
    configure_logging({"CLI_LOG_PATH": str(path)})

    for _ in range(50):
        log_unexpected(RuntimeError())

    files = sorted(tmp_path.iterdir())
    assert [file.name for file in files] == [
        "cli.log",
        "cli.log.1",
        "cli.log.2",
        "cli.log.3",
    ]
    assert {mode(file) for file in files} == {0o600}


def test_configuring_twice_does_not_duplicate_records(root, path):
    configure_logging({"CLI_LOG_PATH": str(path)})
    configure_logging({"CLI_LOG_PATH": str(path)})

    log_unexpected(RuntimeError())

    assert len(root.handlers) == 1
    assert path.read_text().count("Unexpected CLI failure") == 1


def test_exceptions_are_described_by_type_and_location_only(path, capsys):
    configure_logging({"CLI_LOG_PATH": str(path)})
    exc = fail("SEGREDO")

    log_unexpected(exc)
    # Como o registro principal do Pipeline.
    logging.getLogger("assist_engine.pipeline").error("falhou", exc_info=exc)

    text = path.read_text()
    assert text.count("RuntimeError\n") == 2
    assert text.count("caused by KeyError\n") == 2
    assert text.count(f"{__file__}:") == 4
    assert "SEGREDO" not in text
    assert capsys.readouterr() == ("", "")


def test_a_traceback_cached_by_another_formatter_is_not_used(path):
    configure_logging({"CLI_LOG_PATH": str(path)})
    exc = fail("SEGREDO")
    record = logging.LogRecord(
        "n", logging.ERROR, "f", 1, "falhou", None, (type(exc), exc, None)
    )
    logging.Formatter().format(record)
    assert "SEGREDO" in record.exc_text

    logging.getLogger().handle(record)

    assert "SEGREDO" not in path.read_text()
    assert "SEGREDO" in record.exc_text


def test_debug_records_of_libraries_are_not_written(path):
    configure_logging({"CLI_LOG_PATH": str(path)})
    library = logging.getLogger("biblioteca_de_teste")
    library.setLevel(logging.DEBUG)

    library.debug("conteúdo")
    library.info("conteúdo")

    assert path.read_text() == ""


@pytest.mark.parametrize("target", ["ausente/cli.log", ".", "/dev/null", "a\0b"])
def test_unusable_file_discards_the_records_without_using_the_terminal(
    tmp_path, capsys, target
):
    assert not configure_logging({"CLI_LOG_PATH": str(tmp_path / target)})

    log_unexpected(RuntimeError())
    logging.getLogger("outro").error("falhou")

    assert capsys.readouterr() == ("", "")


def test_a_failure_to_write_does_not_reach_the_terminal(monkeypatch, root, path, capsys):
    configure_logging({"CLI_LOG_PATH": str(path)})
    monkeypatch.setattr(
        root.handlers[0], "format", lambda _: (_ for _ in ()).throw(OSError("SEGREDO"))
    )

    log_unexpected(RuntimeError())

    assert capsys.readouterr() == ("", "")
