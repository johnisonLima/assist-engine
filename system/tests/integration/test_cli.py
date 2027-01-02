"""CLI real em um terminal real, diante de uma OpenAI local simulada."""

import os
import re
import select
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

import composition_root
from test_server import API_KEY, DEADLINE, FakeOpenAI, openai_server, wait_for  # noqa: F401


pty = pytest.importorskip("pty", reason="exige um terminal Unix")

# Abrir o terminal em uma nova sessão o torna o controlador dela: só assim Ctrl+C
# gera o sinal, como em um uso real.
LAUNCHER = (
    "import os, sys; os.close(os.open(os.ttyname(0), os.O_RDWR)); "
    "os.execv(sys.executable, [sys.executable, '-m', 'infrastructure.cli'])"
)


class Cli:
    def __init__(self, environ: dict[str, str]) -> None:
        self._master, slave = pty.openpty()
        self.process = subprocess.Popen(
            [sys.executable, "-c", LAUNCHER],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=environ,
            start_new_session=True,
        )
        os.close(slave)
        self._received = b""
        self.output = ""

    def expect(self, pattern: str) -> str:
        """Aguarda o padrão na saída ainda não consumida e a consome até ele."""
        limit = time.monotonic() + DEADLINE
        while True:
            text = self._received.decode("utf-8", errors="ignore")
            if match := re.search(pattern, text):
                consumed = text[: match.end()]
                self._received = text[match.end() :].encode()
                self.output += consumed
                return consumed
            assert time.monotonic() < limit, text
            if select.select([self._master], [], [], 0.1)[0]:
                try:
                    self._received += os.read(self._master, 65536)
                except OSError:
                    # O Linux sinaliza assim que o outro lado foi fechado.
                    pytest.fail(f"a CLI terminou: {text}")

    def send(self, data: str | bytes) -> None:
        os.write(self._master, data.encode() if isinstance(data, str) else data)

    def wait(self) -> int:
        try:
            code = self.process.wait(DEADLINE)
            while select.select([self._master], [], [], 0)[0]:
                try:
                    chunk = os.read(self._master, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                self._received += chunk
            self.output += self._received.decode("utf-8", errors="replace")
            return code
        finally:
            self.close()

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(DEADLINE)
        if self._master >= 0:
            os.close(self._master)
            self._master = -1


@pytest.fixture
def start(openai_server: FakeOpenAI, tmp_path: Path) -> Iterator[Callable[..., Cli]]:  # noqa: F811
    started: list[Cli] = []
    inherited = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("OPENAI_", "MEMORY_", "KNOWLEDGE_", "CLI_"))
    }

    def start_cli(**variables: str) -> Cli:
        cli = Cli(
            {
                **inherited,
                "HOME": str(tmp_path),
                "TERM": "xterm",
                "LC_ALL": "C.UTF-8",
                "PYTHONPATH": str(Path(composition_root.__file__).parent),
                "OPENAI_API_KEY": API_KEY,
                "OPENAI_MODEL": "m",
                "OPENAI_BASE_URL": openai_server.url,
                "OPENAI_ALLOW_INSECURE_BASE_URL": "1",
                **variables,
            }
        )
        started.append(cli)
        return cli

    yield start_cli

    for cli in started:
        cli.close()


@pytest.fixture
def log(tmp_path: Path) -> Path:
    return tmp_path / ".local/state/assist-engine/cli.log"


def test_conversation_with_memory_ends_with_ctrl_d(start, openai_server, tmp_path, log):  # noqa: F811
    cli = start(
        MEMORY_DATABASE_PATH=str(tmp_path / "memory.db"),
        MEMORY_HISTORY_LIMIT="4",
        # Sem a configuração da CLI, o SDK escreveria no terminal.
        OPENAI_LOG="debug",
    )
    cli.expect("> ")
    cli.send("Olá 😀\n")
    cli.expect("re: Olá 😀")
    cli.expect("> ")
    cli.send("negue\n")
    cli.expect("> $")
    cli.send("dois\n")
    cli.expect("re: dois")
    cli.expect("> ")
    cli.send(b"\x04")

    assert cli.wait() == 0
    # A falha controlada não é gravada na memória.
    assert openai_server.received[-1] == ["Olá 😀", "re: Olá 😀", "dois"]
    assert "memória não está configurada" not in cli.output
    assert "assist_engine" not in cli.output
    assert "DEBUG" not in cli.output
    text = log.read_text()
    assert "ai_provider_authentication_error" in text
    assert "DEBUG" not in text
    for secret in (API_KEY, "Olá", "dois"):
        assert secret not in text


def test_without_memory_each_message_is_isolated_and_informed(start, openai_server):  # noqa: F811
    cli = start()
    cli.expect("memória não está configurada")
    for text in ("um", "dois"):
        cli.expect("> ")
        cli.send(f"{text}\n")
        cli.expect(f"re: {text}")
    cli.expect("> ")
    cli.send(b"\x03")

    assert cli.wait() == 0
    assert openai_server.received == [["um"], ["dois"]]
    assert "Traceback" not in cli.output


def test_ctrl_c_during_processing_releases_the_provider(start, openai_server):  # noqa: F811
    cli = start()
    cli.expect("> ")
    cli.send("trave\n")
    wait_for(lambda: openai_server.received)
    cli.send(b"\x03")

    assert cli.wait() == 0
    wait_for(lambda: openai_server.connections == 0)
    assert "Traceback" not in cli.output
    assert "[aviso] A conversa" not in cli.output


def test_long_and_invalid_lines_do_not_become_other_messages(start, openai_server):  # noqa: F811
    pytest.importorskip("readline")
    cli = start()
    cli.expect("> ")
    for size in (10_000, 10_001):
        for _ in range(size // 500):
            cli.send("a" * 500)
        cli.send("a" * (size % 500) + "\n")
        cli.expect("re: a+" if size == 10_000 else "tem 10001 caracteres")
        cli.expect("\n> ")
    cli.send(b"ab\xffcd\n")
    cli.expect("UTF-8")
    cli.expect("> ")
    cli.send("fim\n")
    cli.expect("re: fim")
    cli.expect("> ")
    cli.send(b"\x04")

    assert cli.wait() == 0
    assert openai_server.received == [["a" * 10_000], ["fim"]]


def test_response_does_not_control_the_terminal(start):
    cli = start()
    cli.expect("> ")
    # Ctrl+V insere o caractere seguinte literalmente.
    cli.send(b"\x16\x1b[2Jfim\n")
    response = cli.expect(r"re: .*fim")

    assert "re: \ufffd[2Jfim" in response


def test_invalid_configuration_shows_only_the_variable(start):
    cli = start(MEMORY_HISTORY_LIMIT="SEGREDO")

    assert cli.wait() == 1
    assert "Verifique a variável MEMORY_DATABASE_PATH." in cli.output
    assert "SEGREDO" not in cli.output
    assert "Traceback" not in cli.output
