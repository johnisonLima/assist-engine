import builtins
import io
import signal
import sys

import pytest

from infrastructure.cli.input_validation import InvalidInputError
from infrastructure.cli.terminal import Terminal, neutralize


class Stream(io.TextIOWrapper):
    def __init__(self, encoding: str = "utf-8", tty: bool = True) -> None:
        super().__init__(io.BytesIO(), encoding=encoding)
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


@pytest.fixture
def typed(monkeypatch):
    """Define o que `input` devolve ou levanta."""

    def set_line(line: object) -> None:
        def fake_input(_: str) -> str:
            if isinstance(line, BaseException):
                raise line
            return line

        monkeypatch.setattr(builtins, "input", fake_input)

    return set_line


@pytest.mark.parametrize(
    "text", ["Olá 😀", "um\ndois\n\n\ttrês", "á\u00a0é", "", "[31m"]
)
def test_neutralize_preserves_legitimate_text(text):
    assert neutralize(text) == text


def test_neutralize_replaces_every_control_character():
    controls = [*range(0x20), *range(0x7F, 0xA0)]
    preserved = {"\t", "\n"}

    for character in map(chr, controls):
        expected = character if character in preserved else "\ufffd"
        assert neutralize(f"a{character}b") == f"a{expected}b"


def test_neutralize_accepts_a_carriage_return_only_in_a_line_break():
    assert neutralize("a\r\nb\rc") == "a\nb\ufffdc"


def test_read_returns_the_text_unchanged(typed):
    typed("  Olá \x1b[31m ")

    assert Terminal().read() == "  Olá \x1b[31m "


def test_read_refuses_invalid_input(typed):
    typed("  ")

    with pytest.raises(InvalidInputError):
        Terminal().read()


def test_undecodable_bytes_are_an_invalid_input_without_the_received_text(typed):
    typed(UnicodeDecodeError("utf-8", b"SEGREDO\xff", 7, 8, "invalid"))

    with pytest.raises(InvalidInputError, match="UTF-8") as caught:
        Terminal().read()

    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None


@pytest.mark.parametrize("outcome", ["Oi", EOFError(), KeyboardInterrupt()])
def test_ctrl_c_interrupts_the_read_and_the_previous_handler_returns(
    monkeypatch, typed, outcome
):
    during = []

    def handler(*_: object) -> None: ...

    typed(outcome)
    fake_input = builtins.input
    monkeypatch.setattr(
        builtins,
        "input",
        lambda prompt: during.append(signal.getsignal(signal.SIGINT))
        or fake_input(prompt),
    )
    original = signal.signal(signal.SIGINT, handler)

    try:
        try:
            Terminal().read()
        except (EOFError, KeyboardInterrupt) as exc:
            assert exc is outcome
        assert signal.getsignal(signal.SIGINT) is handler
    finally:
        signal.signal(signal.SIGINT, original)

    assert during == [signal.default_int_handler]


@pytest.mark.parametrize(
    ("readline", "stdin_tty", "stdout_tty", "text", "accepted"),
    [
        (False, True, True, "a" * 4094, True),
        (False, True, True, "a" * 4095, False),
        # O limite do terminal é em bytes.
        (False, True, True, "é" * 2048, False),
        (True, True, True, "a" * 10_000, True),
        # Com a saída redirecionada, `input` não usa o readline.
        (True, True, False, "a" * 4095, False),
        (False, False, True, "a" * 10_000, True),
    ],
)
def test_a_line_that_may_be_truncated_is_refused(
    monkeypatch, typed, readline, stdin_tty, stdout_tty, text, accepted
):
    if not readline:
        monkeypatch.setitem(sys.modules, "readline", None)
    monkeypatch.setattr(sys, "stdin", Stream(tty=stdin_tty))
    monkeypatch.setattr(sys, "stdout", Stream(tty=stdout_tty))
    typed(text)

    if accepted:
        assert Terminal().read() == text
    else:
        with pytest.raises(InvalidInputError, match="incompleta"):
            Terminal().read()


def test_responses_and_notices_use_different_outputs_and_are_neutralized(capsys):
    terminal = Terminal()

    terminal.show_response("um\x1b[2J\ndois")
    terminal.show_notice("cuidado\x07")

    output = capsys.readouterr()
    assert output.out == "\num\ufffd[2J\ndois\n\n"
    assert output.err == "[aviso] cuidado\ufffd\n"


def test_a_character_the_terminal_cannot_represent_is_replaced(monkeypatch):
    stream = Stream("latin-1")
    monkeypatch.setattr(sys, "stdout", stream)

    Terminal().show_response("é 😀 \x9b")

    assert stream.buffer.getvalue() == b"\n\xe9 ? ?\n\n"
