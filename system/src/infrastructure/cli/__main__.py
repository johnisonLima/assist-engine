"""Inicialização da CLI: `python -m infrastructure.cli` (ADR-036)."""

import argparse
import asyncio
import os
import re
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager

from application.chat_service import IChatService
from infrastructure.cli.logs import configure_logging, log_unexpected
from infrastructure.cli.session import run_session
from infrastructure.cli.terminal import Terminal


ChatServiceOpener = Callable[
    [Mapping[str, str]], AbstractAsyncContextManager[IChatService]
]

_MEMORY_VARIABLES = ("MEMORY_DATABASE_PATH", "MEMORY_HISTORY_LIMIT")

# Início das mensagens de configuração da Composition Root. Somente o nome é usado.
_VARIABLE_ERROR = re.compile(r"Environment variable ([A-Z][A-Z0-9_]*) ")


def main() -> int:
    argparse.ArgumentParser(
        prog="python -m infrastructure.cli",
        description="Conversa com o Assist Engine pelo terminal.",
    ).parse_args()

    try:
        has_logs = configure_logging(os.environ)
        terminal = Terminal()

        if not has_logs:
            terminal.show_notice(
                "O arquivo de log não pôde ser usado. Falhas não serão registradas."
            )

        return asyncio.run(_run(os.environ, terminal))
    except KeyboardInterrupt:
        # Ctrl+C durante a inicialização ou o processamento também só encerra.
        print()
        return 0


async def _run(environ: Mapping[str, str], terminal: Terminal) -> int:
    opened = False

    try:
        async with _load_opener()(environ) as chat_service:
            opened = True
            terminal.show_notice("Conversa iniciada. Ctrl+C encerra.")

            if not _has_memory(environ):
                terminal.show_notice(
                    "A memória não está configurada: cada mensagem é tratada "
                    "isoladamente, sem o contexto das anteriores."
                )

            return 0 if await run_session(chat_service, terminal) else 1
    except Exception as exc:
        log_unexpected(exc)
        terminal.show_notice(
            "A conversa foi encerrada por uma falha inesperada."
            if opened
            else _startup_notice(exc)
        )
        return 1


def _load_opener() -> ChatServiceOpener:
    # Depois do logging, por causa do SDK da OpenAI.
    from composition_root import open_chat_service

    return open_chat_service


def _has_memory(environ: Mapping[str, str]) -> bool:
    # A composição já recusou uma configuração parcial.
    return all(environ.get(name, "").strip() for name in _MEMORY_VARIABLES)


def _startup_notice(exc: Exception) -> str:
    # A mensagem original nunca é apresentada: pode conter valores ou caminhos.
    match = _VARIABLE_ERROR.match(str(exc)) if isinstance(exc, ValueError) else None

    if match is None:
        return "Não foi possível iniciar. Verifique a configuração."

    return f"Não foi possível iniciar. Verifique a variável {match[1]}."


if __name__ == "__main__":
    sys.exit(main())
