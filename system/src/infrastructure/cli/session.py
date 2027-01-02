"""Interação contínua entre o terminal e a Application Layer (ADR-036)."""

import asyncio
from typing import Protocol
from uuid import uuid4

from application.chat_service import IChatService
from application.failures import has_primary_record
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from infrastructure.cli.input_validation import InvalidInputError
from infrastructure.cli.logs import log_unexpected


# A CLI não conhece os recursos do serviço: a repetição é o indício observável de que
# ficaram inutilizáveis (D16).
MAX_CONSECUTIVE_FAILURES = 3


class SessionTerminal(Protocol):
    def read(self) -> str: ...

    def show_response(self, content: str) -> None: ...

    def show_notice(self, text: str) -> None: ...

    def end_line(self) -> None: ...


async def run_session(chat_service: IChatService, terminal: SessionTerminal) -> bool:
    """Conduz uma conversa até o usuário encerrá-la.

    Devolve False quando ela é encerrada por falhas inesperadas consecutivas.
    """
    conversation_id = ConversationId(str(uuid4()))
    failures = 0

    while True:
        # Entrega um cancelamento pendente antes de bloquear na leitura.
        await asyncio.sleep(0)

        try:
            text = terminal.read()
        except InvalidInputError as exc:
            terminal.show_notice(str(exc))
            continue
        except (EOFError, KeyboardInterrupt):
            terminal.end_line()
            return True

        try:
            response = await chat_service.send(
                Message(content=text, role=MessageRole.USER), conversation_id
            )
        except Exception as exc:
            if not has_primary_record(exc):
                log_unexpected(exc)

            failures += 1

            if failures == MAX_CONSECUTIVE_FAILURES:
                terminal.show_notice(
                    "As falhas se repetiram, e a conversa foi encerrada."
                )
                return False

            terminal.show_notice("Não foi possível processar a mensagem.")
            continue

        failures = 0
        terminal.show_response(response.content)
