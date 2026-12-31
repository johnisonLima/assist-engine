import ast
import asyncio
import logging
from dataclasses import replace
from pathlib import Path

import pytest

from core.ai import ai_engine
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderMessage,
    AIProviderMessageRole,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.ai.exceptions import (
    AIProviderAuthenticationError,
    AIProviderError,
    AIProviderInvalidResponseError,
    AIProviderRateLimitError,
    AIProviderRequestError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.memory_entry import MemoryEntry
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, Result, SuccessResult


class StubProvider(IAIProvider):
    def __init__(self, outcome: AIProviderResponse | Exception) -> None:
        self.outcome = outcome
        self.received: list[AIProviderRequest] = []

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        self.received.append(request)
        # Cede o controle ao loop: só funciona se o Executor aguardar de fato.
        await asyncio.sleep(0)

        if isinstance(self.outcome, Exception):
            raise self.outcome

        return self.outcome


def execute(
    provider: IAIProvider,
    content: object = "Olá, Assist!",
    role: MessageRole = MessageRole.USER,
    context: Context = Context(),
) -> Result:
    request = Request(message=Message(content=content, role=role))
    return asyncio.run(AIEngine(provider).execute(request, context))


def completed(content: str | None) -> AIProviderResponse:
    return AIProviderResponse(
        content=content, finish_reason=AIProviderFinishReason.COMPLETED
    )


def test_ai_engine_is_an_executor():
    assert isinstance(AIEngine(StubProvider(completed("Oi"))), Executor)


# Projeção das mensagens


def project(
    *history: MemoryEntry, current: str = "atual", role: MessageRole = MessageRole.USER
) -> list[tuple[AIProviderMessageRole, str]]:
    provider = StubProvider(completed("Oi"))

    context = Context(memory_entries=history)
    execute(provider, content=current, role=role, context=context)

    [request] = provider.received
    assert type(request) is AIProviderRequest
    assert all(type(message) is AIProviderMessage for message in request.messages)
    return [(message.role, message.content) for message in request.messages]


def user(content: str, sequence: int | None = None) -> MemoryEntry:
    return MemoryEntry(role=MessageRole.USER, content=content, sequence=sequence)


def assistant(content: str, sequence: int | None = None) -> MemoryEntry:
    return MemoryEntry(role=MessageRole.ASSISTANT, content=content, sequence=sequence)


USER = AIProviderMessageRole.USER
ASSISTANT = AIProviderMessageRole.ASSISTANT


# A mensagem atual é sempre do usuário, inclusive como o Recorder a grava (ADR-027).
@pytest.mark.parametrize("role", list(MessageRole))
def test_without_history_only_the_current_message_is_sent(role):
    assert project(current="  Olá, Assist!  ", role=role) == [
        (USER, "  Olá, Assist!  ")
    ]


@pytest.mark.parametrize(
    "entry, expected",
    [
        (user("anterior"), (USER, "anterior")),
        (assistant("anterior"), (ASSISTANT, "anterior")),
    ],
)
def test_single_previous_message_keeps_its_role(entry, expected):
    assert project(entry) == [expected, (USER, "atual")]


def test_history_precedes_the_current_message_in_order():
    history = (user("p1"), assistant("r1"), user("p2"), assistant("r2"))

    assert project(*history) == [
        (USER, "p1"),
        (ASSISTANT, "r1"),
        (USER, "p2"),
        (ASSISTANT, "r2"),
        (USER, "atual"),
    ]


def test_whole_history_is_sent():
    # O limite pertence à recuperação; o AI Engine não faz outro corte.
    history = [entry for n in range(50) for entry in (user(f"p{n}"), assistant(f"r{n}"))]

    sent = project(*history)

    assert [content for _, content in sent] == [e.content for e in history] + ["atual"]


def test_sequence_neither_reorders_nor_reaches_the_provider():
    # O AI Engine confia na ordem do Context; a sequência é do armazenamento.
    unordered = (user("p1", 9), assistant("r1", 3))
    unsequenced = (user("p1"), assistant("r1"))

    assert project(*unordered) == project(*unsequenced)
    assert project(*unordered) == [(USER, "p1"), (ASSISTANT, "r1"), (USER, "atual")]


def test_repeated_text_is_neither_removed_nor_added():
    # Repetir uma pergunta é uma nova mensagem, não uma duplicação.
    assert project(user("oi"), assistant("oi"), current="oi") == [
        (USER, "oi"),
        (ASSISTANT, "oi"),
        (USER, "oi"),
    ]


def test_history_content_is_preserved():
    text = "  linha 1\n\n\tlinha 2 — ação 🚀 <b>&amp;</b> \x00  " + "x" * 20_000

    assert project(user(text), assistant(text))[:2] == [(USER, text), (ASSISTANT, text)]


def test_context_is_not_modified():
    context = Context(memory_entries=(user("p1", 1), assistant("r1", 2)))
    before = replace(context)

    execute(StubProvider(completed("Oi")), context=context)

    assert context == before


def test_ai_engine_does_not_know_the_memory_components():
    tree = ast.parse(Path(ai_engine.__file__).read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imports |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            imports |= {alias.name for alias in node.names}

    assert imports
    assert not {name for name in imports if name.startswith("core.memory")}


# Resultado


def test_completed_text_becomes_success_result():
    assert execute(StubProvider(completed("Oi!"))) == SuccessResult(content="Oi!")


def test_textual_refusal_is_normal_content():
    result = execute(StubProvider(completed("Não posso ajudar com isso.")))

    assert result == SuccessResult(content="Não posso ajudar com isso.")


@pytest.mark.parametrize("content", [None, "", "   ", "\n\t"])
def test_completed_without_valid_text_is_controlled_failure(content):
    result = execute(StubProvider(completed(content)))

    assert isinstance(result, ControlledFailureResult)
    assert result.code == "ai_empty_response"


@pytest.mark.parametrize("content", [None, "Texto parcial"])
@pytest.mark.parametrize(
    "finish_reason, code",
    [
        (AIProviderFinishReason.OUTPUT_LIMIT_REACHED, "ai_output_limit_reached"),
        (AIProviderFinishReason.CONTENT_FILTERED, "ai_content_filtered"),
        (AIProviderFinishReason.OTHER, "ai_provider_other_finish_reason"),
    ],
)
def test_other_finish_reasons_are_controlled_failures(finish_reason, code, content):
    result = execute(
        StubProvider(AIProviderResponse(content=content, finish_reason=finish_reason))
    )

    assert isinstance(result, ControlledFailureResult)
    assert result.code == code
    assert "Texto parcial" not in result.content


@pytest.mark.parametrize(
    "error_type, code",
    [
        (AIProviderAuthenticationError, "ai_provider_authentication_error"),
        (AIProviderRateLimitError, "ai_provider_rate_limit"),
        (AIProviderTimeoutError, "ai_provider_timeout"),
        (AIProviderUnavailableError, "ai_provider_unavailable"),
        (AIProviderInvalidResponseError, "ai_provider_invalid_response"),
        (AIProviderRequestError, "ai_provider_request_rejected"),
    ],
)
def test_known_provider_errors_become_controlled_failures(error_type, code, caplog):
    error = error_type("detalhe sigiloso")
    error.__cause__ = ConnectionError("credencial sigilosa")

    result = execute(StubProvider(error))

    assert isinstance(result, ControlledFailureResult)
    assert result.code == code
    assert "sigilos" not in result.content

    # Um único registro principal, sem os textos das exceções.
    [record] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert code in record.getMessage()
    assert "ConnectionError" in record.getMessage()
    assert "sigilos" not in caplog.text


@pytest.mark.parametrize(
    "error", [RuntimeError("inesperado"), AIProviderError("base não enumerada")]
)
def test_unexpected_errors_propagate(error):
    with pytest.raises(type(error)) as raised:
        execute(StubProvider(error))

    assert raised.value is error


def test_non_textual_content_is_rejected_without_calling_provider():
    provider = StubProvider(completed("Oi"))

    result = execute(
        provider,
        content=b"\x89PNG",
        context=Context(memory_entries=(user("anterior"),)),
    )

    assert isinstance(result, ControlledFailureResult)
    assert result.code == "ai_unsupported_content"
    assert provider.received == []
