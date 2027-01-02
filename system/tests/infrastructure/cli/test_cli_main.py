"""Ponto de entrada, com a composição e a leitura substituídas."""

import builtins
import logging
import sys
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager

import pytest

import composition_root
from application.chat_service import IChatService
from core.domain.response import Response
from infrastructure.cli import __main__ as entry
from infrastructure.cli import logs


MEMORY = {"MEMORY_DATABASE_PATH": "/x/SEGREDO.db", "MEMORY_HISTORY_LIMIT": "4"}


class EchoService(IChatService):
    async def send(self, message, conversation_id=None) -> Response:
        return Response(content=f"re: {message.content}")


class Composition:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.startup_error: BaseException | None = None
        self.closing_error: Exception | None = None

    @asynccontextmanager
    async def open(self, _: Mapping[str, str]) -> AsyncIterator[IChatService]:
        if self.startup_error is not None:
            raise self.startup_error
        self.events.append("aberta")
        try:
            yield EchoService()
        finally:
            self.events.append("encerrada")
            if self.closing_error is not None:
                raise self.closing_error


@pytest.fixture(autouse=True)
def root_logger(monkeypatch) -> Iterator[None]:
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    yield
    for handler in root.handlers:
        if type(handler).__module__ == logs.__name__:
            handler.close()


@pytest.fixture
def composition(monkeypatch, tmp_path) -> Composition:
    composition = Composition()
    monkeypatch.setattr(composition_root, "open_chat_service", composition.open)
    monkeypatch.setattr(sys, "argv", ["cli"])
    monkeypatch.setenv("CLI_LOG_PATH", str(tmp_path / "cli.log"))
    for name in MEMORY:
        monkeypatch.delenv(name, raising=False)

    lines = iter(["um"])

    def fake_input(_: str) -> str:
        for line in lines:
            return line
        raise EOFError

    monkeypatch.setattr(builtins, "input", fake_input)
    return composition


def test_conversation_opens_the_composition_once_and_closes_it(composition, capsys):
    assert entry.main() == 0

    assert composition.events == ["aberta", "encerrada"]
    assert "re: um" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("variables", "informed"),
    [({}, True), ({name: "  " for name in MEMORY}, True), (MEMORY, False)],
)
def test_missing_memory_is_informed(
    monkeypatch, composition, capsys, variables, informed
):
    for name, value in variables.items():
        monkeypatch.setenv(name, value)

    entry.main()

    output = capsys.readouterr()
    assert ("memória não está configurada" in output.err) is informed
    assert "SEGREDO" not in output.out + output.err


@pytest.mark.parametrize(
    ("error", "notice"),
    [
        (
            ValueError("Environment variable OPENAI_MODEL is required. SEGREDO"),
            "Verifique a variável OPENAI_MODEL.",
        ),
        (ValueError("OpenAI base_url SEGREDO"), "Verifique a configuração."),
        # Outro tipo ou outra posição não seguem o formato da composição.
        (OSError("Environment variable SEGREDO is"), "Verifique a configuração."),
        (ValueError("x Environment variable SEGREDO is"), "Verifique a configuração."),
    ],
)
def test_startup_failure_shows_only_a_known_variable(
    composition, capsys, tmp_path, error, notice
):
    composition.startup_error = error

    assert entry.main() == 1

    output = capsys.readouterr()
    assert output.err == f"[aviso] Não foi possível iniciar. {notice}\n"
    assert output.out == ""
    log = (tmp_path / "cli.log").read_text()
    assert type(error).__name__ in log
    assert "SEGREDO" not in log


def test_variable_is_recognized_in_the_real_composition(monkeypatch, capsys, tmp_path):
    # Protege o formato das mensagens, que a composição não oferece como contrato.
    monkeypatch.setattr(sys, "argv", ["cli"])
    monkeypatch.setenv("CLI_LOG_PATH", str(tmp_path / "cli.log"))
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("OPENAI_MODEL", "m")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("MEMORY_DATABASE_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv("MEMORY_HISTORY_LIMIT", "SEGREDO")

    assert entry.main() == 1

    assert "Verifique a variável MEMORY_HISTORY_LIMIT." in capsys.readouterr().err


def test_failure_after_opening_is_not_reported_as_configuration(composition, capsys):
    composition.closing_error = ValueError("Environment variable SEGREDO is")

    assert entry.main() == 1

    error = capsys.readouterr().err
    assert "encerrada por uma falha inesperada" in error
    assert "SEGREDO" not in error
    assert "variável" not in error


def test_ctrl_c_during_startup_only_ends(composition, capsys):
    composition.startup_error = KeyboardInterrupt()

    assert entry.main() == 0

    assert capsys.readouterr().err == ""


def test_unusable_log_is_informed_without_the_path(
    monkeypatch, composition, capsys, tmp_path
):
    monkeypatch.setenv("CLI_LOG_PATH", str(tmp_path / "SEGREDO" / "cli.log"))

    assert entry.main() == 0

    output = capsys.readouterr()
    assert "arquivo de log não pôde ser usado" in output.err
    assert "SEGREDO" not in output.err
    assert "re: um" in output.out


def test_unsupported_arguments_are_refused_before_anything_starts(
    monkeypatch, composition, capsys
):
    monkeypatch.setattr(sys, "argv", ["cli", "--message=Oi"])

    with pytest.raises(SystemExit) as caught:
        entry.main()

    assert caught.value.code == 2
    assert composition.events == []
