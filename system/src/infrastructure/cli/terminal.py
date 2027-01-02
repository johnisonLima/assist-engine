"""Leitura e apresentação no terminal (ADR-036, D18 e D19)."""

import re
import signal
import sys
from typing import TextIO

from infrastructure.cli.input_validation import InvalidInputError, validate_input


_PROMPT = "> "

# No Linux, o modo canônico guarda até 4.096 bytes por linha, incluída a quebra, e
# descarta o restante sem avisar.
_CANONICAL_LINE_BYTES = 4_095

# C0, exceto tabulação e quebra de linha; DEL; e C1.
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def neutralize(text: str) -> str:
    """Substitui os caracteres de controle que o terminal interpretaria."""
    text = text.replace("\r\n", "\n")
    return _CONTROL_CHARACTERS.sub("\N{REPLACEMENT CHARACTER}", text)


class Terminal:
    """Respostas vão para a saída padrão, e avisos, para a saída de erros."""

    def __init__(self) -> None:
        self._has_readline = _enable_readline()

    def read(self) -> str:
        """Lê e valida uma mensagem.

        Levanta `InvalidInputError` para uma entrada recusada, `EOFError` no fim da
        entrada e `KeyboardInterrupt` com Ctrl+C.
        """
        text = self._read_line()

        if text is None:
            raise InvalidInputError("A mensagem contém texto que não é UTF-8 válido.")

        validate_input(text)

        if self._may_be_truncated(text):
            raise InvalidInputError(
                "A linha atingiu o limite deste terminal e pode estar incompleta. "
                "Envie uma mensagem menor."
            )

        return text

    def show_response(self, content: str) -> None:
        _write(sys.stdout, f"\n{content}\n")

    def show_notice(self, text: str) -> None:
        _write(sys.stderr, f"[aviso] {text}")

    def end_line(self) -> None:
        """Separa o prompt interrompido do que vier depois."""
        _write(sys.stdout, "")

    @staticmethod
    def _read_line() -> str | None:
        # O `asyncio.run` trata o primeiro Ctrl+C cancelando a tarefa, o que não
        # interromperia esta leitura, que é bloqueante.
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)

        try:
            return input(_PROMPT)
        except UnicodeDecodeError:
            # Carrega o texto recebido: não pode ser encadeada.
            return None
        finally:
            signal.signal(signal.SIGINT, previous)

    def _may_be_truncated(self, text: str) -> bool:
        # O `input` só usa o readline quando as duas pontas são um terminal.
        if not sys.stdin.isatty() or (self._has_readline and sys.stdout.isatty()):
            return False

        size = len(text.encode(sys.stdin.encoding, errors="replace"))
        return size >= _CANONICAL_LINE_BYTES


def _enable_readline() -> bool:
    try:
        # A importação basta para que `input` passe a usá-lo.
        import readline  # noqa: F401
    except ImportError:
        return False

    return True


def _write(stream: TextIO, text: str) -> None:
    # Um caractere que o terminal não representa é substituído, e não uma falha.
    encoding = stream.encoding or "utf-8"
    safe = neutralize(text).encode(encoding, errors="replace").decode(encoding)
    print(safe, file=stream, flush=True)
