"""Exercita o SDK real da OpenAI sobre um transporte HTTP simulado, sem rede."""

import asyncio
import json
from collections.abc import Callable
from json import JSONDecodeError

import httpx2
import openai
import pytest

from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderMessage,
    AIProviderMessageRole,
    AIProviderRequest,
    AIProviderResponse,
)
from core.ai.exceptions import (
    AIProviderAuthenticationError,
    AIProviderInvalidResponseError,
    AIProviderRateLimitError,
    AIProviderRequestError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)
from infrastructure.ai.openai_provider import OpenAIProvider, OpenAIProviderConfig


CONFIG = OpenAIProviderConfig(api_key="test-key", model="test-model")

REQUEST = AIProviderRequest(
    messages=(
        AIProviderMessage(role=AIProviderMessageRole.USER, content="Olá"),
        AIProviderMessage(role=AIProviderMessageRole.ASSISTANT, content="Oi"),
    )
)

Handler = Callable[[httpx2.Request], httpx2.Response]


def generate(
    handler: Handler, provider_request: AIProviderRequest = REQUEST
) -> AIProviderResponse:
    async def run() -> AIProviderResponse:
        async with openai.AsyncOpenAI(
            api_key=CONFIG.api_key,
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
        ) as client:
            return await OpenAIProvider(CONFIG, client=client).generate(
                provider_request
            )

    return asyncio.run(run())


def completion(
    content: object = "Oi!", finish_reason: object = "stop", **message: object
) -> dict[str, object]:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": "test-model",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": content, **message},
            }
        ],
    }


def test_request_is_translated_without_extra_parameters():
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=completion())

    generate(handler)

    [request] = sent
    assert request.url.path == "/v1/chat/completions"
    assert json.loads(request.content) == {
        "model": "test-model",
        "messages": [
            {"role": "user", "content": "Olá"},
            {"role": "assistant", "content": "Oi"},
        ],
    }


# A igualdade com o enum obriga um papel novo a declarar seu mapeamento aqui.
OPENAI_ROLES = {
    AIProviderMessageRole.SYSTEM: "system",
    AIProviderMessageRole.USER: "user",
    AIProviderMessageRole.ASSISTANT: "assistant",
}


def test_every_contract_role_is_mapped_explicitly():
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=completion())

    assert set(OPENAI_ROLES) == set(AIProviderMessageRole)

    generate(
        handler,
        AIProviderRequest(
            messages=tuple(
                AIProviderMessage(role=role, content=f"texto {role.name}")
                for role in OPENAI_ROLES
            )
        ),
    )

    [request] = sent
    assert json.loads(request.content)["messages"] == [
        {"role": expected, "content": f"texto {role.name}"}
        for role, expected in OPENAI_ROLES.items()
    ]


def test_unknown_role_fails_before_the_external_call():
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json=completion())

    message = AIProviderMessage(role=AIProviderMessageRole.USER, content="Olá")
    request = AIProviderRequest(messages=(message,))
    # O contrato recusa papéis inválidos: simula um papel futuro sem mapeamento.
    object.__setattr__(message, "role", "tool")

    with pytest.raises(ValueError, match="Unsupported AI Provider message role"):
        generate(handler, request)

    assert sent == []


@pytest.mark.parametrize(
    "openai_reason, expected",
    [
        ("stop", AIProviderFinishReason.COMPLETED),
        ("length", AIProviderFinishReason.OUTPUT_LIMIT_REACHED),
        ("content_filter", AIProviderFinishReason.CONTENT_FILTERED),
        ("tool_calls", AIProviderFinishReason.OTHER),
        ("motivo_futuro", AIProviderFinishReason.OTHER),
    ],
)
def test_response_is_normalized(openai_reason, expected):
    response = generate(
        lambda _: httpx2.Response(200, json=completion("Oi!", openai_reason))
    )

    assert response == AIProviderResponse(content="Oi!", finish_reason=expected)


@pytest.mark.parametrize("content", [None, "", "   "])
def test_absent_or_blank_content_is_preserved(content):
    response = generate(lambda _: httpx2.Response(200, json=completion(content)))

    assert response.content == content


def test_refusal_text_is_normal_content():
    response = generate(
        lambda _: httpx2.Response(
            200, json=completion(None, refusal="Não posso ajudar.")
        )
    )

    assert response == AIProviderResponse(
        content="Não posso ajudar.", finish_reason=AIProviderFinishReason.COMPLETED
    )


@pytest.mark.parametrize(
    "status, expected, cause",
    [
        (400, AIProviderRequestError, openai.BadRequestError),
        (401, AIProviderAuthenticationError, openai.AuthenticationError),
        (403, AIProviderAuthenticationError, openai.PermissionDeniedError),
        (404, AIProviderRequestError, openai.NotFoundError),
        (408, AIProviderTimeoutError, openai.APIStatusError),
        (422, AIProviderRequestError, openai.UnprocessableEntityError),
        (429, AIProviderRateLimitError, openai.RateLimitError),
        (500, AIProviderUnavailableError, openai.InternalServerError),
        (503, AIProviderUnavailableError, openai.InternalServerError),
    ],
)
def test_status_errors_are_translated_with_cause(status, expected, cause):
    with pytest.raises(expected) as error:
        generate(lambda _: httpx2.Response(status, json={"error": {"message": "x"}}))

    assert type(error.value) is expected
    assert isinstance(error.value.__cause__, cause)


@pytest.mark.parametrize(
    "transport_error, expected, cause",
    [
        (httpx2.ReadTimeout, AIProviderTimeoutError, openai.APITimeoutError),
        (httpx2.ConnectError, AIProviderUnavailableError, openai.APIConnectionError),
    ],
)
def test_transport_errors_are_translated_with_cause(transport_error, expected, cause):
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise transport_error("falha", request=request)

    with pytest.raises(expected) as error:
        generate(handler)

    assert isinstance(error.value.__cause__, cause)


@pytest.mark.parametrize(
    "body",
    [
        {},
        [],
        {"choices": None},
        {"choices": []},
        {"choices": "abc"},
        {"choices": ["abc"]},
        {"choices": [{"finish_reason": "stop"}]},
        {"choices": [{"message": {"content": "Oi"}}]},
        completion("Oi", finish_reason=None),
        completion(content=5),
        completion(content=["Oi"]),
    ],
)
def test_structurally_invalid_responses_are_rejected(body):
    with pytest.raises(AIProviderInvalidResponseError):
        generate(lambda _: httpx2.Response(200, json=body))


def test_non_json_response_is_rejected():
    with pytest.raises(AIProviderInvalidResponseError):
        generate(lambda _: httpx2.Response(200, text="<html></html>"))


def test_malformed_json_is_rejected_with_cause():
    with pytest.raises(AIProviderInvalidResponseError) as error:
        generate(
            lambda _: httpx2.Response(
                200, text="{", headers={"content-type": "application/json"}
            )
        )

    assert isinstance(error.value.__cause__, JSONDecodeError)


def test_unexpected_errors_propagate():
    def handler(_: httpx2.Request) -> httpx2.Response:
        raise RuntimeError("inesperado")

    with pytest.raises(Exception) as error:
        generate(handler)

    assert isinstance(error.value, RuntimeError)


@pytest.mark.parametrize("values", [("", "m"), (" ", "m"), ("k", ""), ("k", " ")])
def test_config_rejects_empty_values(values):
    with pytest.raises(ValueError):
        OpenAIProviderConfig(*values)


def test_config_representation_hides_api_key():
    assert "test-key" not in repr(CONFIG)


def test_provider_closes_the_client_it_created(monkeypatch):
    created: list[openai.AsyncOpenAI] = []

    class SpyClient(openai.AsyncOpenAI):
        def __init__(self, **options: object) -> None:
            super().__init__(**options)
            created.append(self)

    monkeypatch.setattr("infrastructure.ai.openai_provider.AsyncOpenAI", SpyClient)

    async def run() -> None:
        provider = OpenAIProvider(CONFIG)
        assert not created[0].is_closed()
        await provider.aclose()
        # Encerrar de novo não tem efeito.
        await provider.aclose()

    asyncio.run(run())

    (client,) = created
    assert client.is_closed()


def test_provider_does_not_close_a_received_client():
    async def run() -> None:
        async with openai.AsyncOpenAI(api_key=CONFIG.api_key) as client:
            await OpenAIProvider(CONFIG, client=client).aclose()
            assert not client.is_closed()

    asyncio.run(run())
