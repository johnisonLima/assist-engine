import asyncio
import logging

import pytest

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
) -> Result:
    request = Request(message=Message(content=content, role=role))
    return asyncio.run(AIEngine(provider).execute(request, Context()))


def completed(content: str | None) -> AIProviderResponse:
    return AIProviderResponse(
        content=content, finish_reason=AIProviderFinishReason.COMPLETED
    )


def test_ai_engine_is_an_executor():
    assert isinstance(AIEngine(StubProvider(completed("Oi"))), Executor)


@pytest.mark.parametrize(
    "role, expected",
    [
        (MessageRole.USER, AIProviderMessageRole.USER),
        (MessageRole.ASSISTANT, AIProviderMessageRole.ASSISTANT),
    ],
)
def test_ai_engine_projects_only_request_message(role, expected):
    provider = StubProvider(completed("Oi"))

    execute(provider, content="  Olá, Assist!  ", role=role)

    assert provider.received == [
        AIProviderRequest(
            messages=(AIProviderMessage(role=expected, content="  Olá, Assist!  "),)
        )
    ]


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

    result = execute(provider, content=b"\x89PNG")

    assert isinstance(result, ControlledFailureResult)
    assert result.code == "ai_unsupported_content"
    assert provider.received == []
