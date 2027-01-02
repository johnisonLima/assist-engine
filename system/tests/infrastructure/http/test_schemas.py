import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from application.chat_service import IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.response import Response
from infrastructure.http.app import create_app
from infrastructure.http.request_body import MAX_BODY_SIZE
from infrastructure.http.schemas import (
    MAX_CONVERSATION_ID_LENGTH,
    MAX_MESSAGE_LENGTH,
    ChatRequest,
    ChatResponse,
    ErrorCode,
    ErrorDetail,
    ErrorResponse,
)


SECRET = "SEGREDO"
SURROGATE = "\ud800"

TEXTS = {
    "ascii": "Hello, world!",
    "acentos": "Ação, coração e às vezes não",
    "decomposto": "a\u0301c\u0327a\u0303o",
    "unicode": "日本語 العربية Ελληνικά",
    "emoji": "👍🏽 👨‍👩‍👧 🇧🇷",
    "espacos": "  \n\tcom bordas\r\n  ",
    "escapes": 'aspas " barra \\ <b> \u2028 \x00',
}

INVALID_TEXTS = {
    "vazio": "",
    "espacos": "   ",
    "quebras": "\n\t\r",
    "espaco_unicode": "\u00a0\u2003",
    "surrogate_alto": f"{SECRET}{SURROGATE}",
    "surrogate_baixo": f"{SECRET}\udc00",
    "surrogates_invertidos": "\ude00\ud83d",
    "inteiro": 1,
    "decimal": 1.5,
    "booleano": True,
    "lista": [SECRET],
    "objeto": {"texto": SECRET},
}

INVALID_PAYLOADS = {
    "sem_message": {},
    "sem_message_com_conversa": {"conversation_id": "c"},
    "message_nula": {"message": None},
    "message_longa": {"message": "a" * (MAX_MESSAGE_LENGTH + 1)},
    "message_longa_emoji": {"message": "😀" * (MAX_MESSAGE_LENGTH + 1)},
    "conversa_longa": {
        "message": "Oi",
        "conversation_id": "c" * (MAX_CONVERSATION_ID_LENGTH + 1),
    },
    "campo_extra": {"message": "Oi", "extra": SECRET},
    "campo_extra_nulo": {"message": "Oi", "extra": None},
    "nome_extra_surrogate": {"message": "Oi", SURROGATE: SECRET},
    "nome_em_outra_caixa": {"Message": "Oi"},
    "interaction_id": {"message": "Oi", "interaction_id": "i"},
    "lista": [{"message": "Oi"}],
    "texto": "Oi",
    "nulo": None,
    **{f"message_{name}": {"message": value} for name, value in INVALID_TEXTS.items()},
    **{
        f"conversa_{name}": {"message": "Oi", "conversation_id": value}
        for name, value in INVALID_TEXTS.items()
    },
}


def by_name(cases: dict[str, object]):
    return pytest.mark.parametrize("case", cases.values(), ids=cases.keys())


# Entrada


@by_name(TEXTS)
@pytest.mark.parametrize("ensure_ascii", [True, False])
def test_valid_text_is_preserved_exactly(case, ensure_ascii):
    payload = {"message": case, "conversation_id": case}

    request = ChatRequest.model_validate_json(
        json.dumps(payload, ensure_ascii=ensure_ascii)
    )

    assert request == ChatRequest.model_validate(payload)
    assert request.message == case
    assert request.conversation_id == case


@pytest.mark.parametrize("payload", [{}, {"conversation_id": None}])
def test_conversation_id_is_optional(payload):
    request = ChatRequest.model_validate({"message": "Oi", **payload})

    assert request.conversation_id is None


@pytest.mark.parametrize("character", ["a", "ã", "😀"])
def test_limits_are_inclusive_and_count_characters(character):
    for size in (-1, 0):
        request = ChatRequest(
            message=character * (MAX_MESSAGE_LENGTH + size),
            conversation_id=character * (MAX_CONVERSATION_ID_LENGTH + size),
        )
        assert len(request.message) == MAX_MESSAGE_LENGTH + size


def test_limits_are_the_approved_ones():
    # Reduzir um limite quebra clientes; ampliar aumenta custo e tamanho do corpo.
    assert (MAX_MESSAGE_LENGTH, MAX_CONVERSATION_ID_LENGTH) == (8_000, 128)


@by_name(INVALID_PAYLOADS)
def test_invalid_payload_is_rejected_from_objects_and_from_json(case):
    with pytest.raises(ValidationError):
        ChatRequest.model_validate(case)
    with pytest.raises(ValidationError):
        ChatRequest.model_validate_json(json.dumps(case))


@pytest.mark.parametrize("body", [b"", b"{", b'{"message": "\xff"}'])
def test_malformed_json_is_rejected(body):
    with pytest.raises(ValidationError):
        ChatRequest.model_validate_json(body)


@by_name(INVALID_PAYLOADS)
def test_validation_error_text_does_not_reveal_the_input(case):
    with pytest.raises(ValidationError) as caught:
        ChatRequest.model_validate(case)

    assert SECRET not in str(caught.value)
    # Uma causa encadeada, como UnicodeEncodeError, carregaria o texto recebido.
    assert caught.value.__cause__ is None
    for error in caught.value.errors():
        assert "error" not in error.get("ctx", {})


@pytest.mark.parametrize("field", ["message", "conversation_id"])
def test_invalid_unicode_and_blank_text_have_their_own_error(field):
    for text, expected in ((" ", "blank_text"), (SURROGATE, "invalid_unicode")):
        with pytest.raises(ValidationError) as caught:
            ChatRequest.model_validate({"message": "Oi", field: text})
        (error,) = caught.value.errors()
        assert error["loc"] == (field,)
        # O Pydantic também pode recusar o surrogate antes, ao verificar o tamanho.
        assert error["type"] in {expected, "string_unicode"}


def test_request_is_immutable_and_its_repr_omits_the_content():
    request = ChatRequest(message=SECRET, conversation_id=SECRET)

    with pytest.raises(ValidationError):
        request.message = "outra"
    assert SECRET not in repr(request)
    assert SECRET not in str(request)


# Saída


@by_name(TEXTS)
def test_response_is_serialized_with_only_id_and_content(case):
    response = Response(content=case)

    body = ChatResponse.from_response(response).model_dump_json()

    assert json.loads(body) == {"id": str(response.id), "content": case}
    assert body.encode("utf-8").decode("utf-8") == body


def test_uuid_is_serialized_in_the_canonical_form():
    identifier = UUID("12345678-1234-5678-1234-567812345678")

    dumped = ChatResponse(id=identifier, content="Oi").model_dump(mode="json")

    assert dumped["id"] == "12345678-1234-5678-1234-567812345678"


def test_long_content_is_not_truncated():
    content = "😀" * (MAX_MESSAGE_LENGTH * 10)

    body = ChatResponse.from_response(Response(content=content)).model_dump_json()

    assert json.loads(body)["content"] == content


def test_empty_content_is_impossible_by_the_core_contract():
    with pytest.raises(ValueError):
        Response(content="")


def test_response_rejects_unauthorized_fields():
    with pytest.raises(ValidationError):
        ChatResponse(id=uuid4(), content="Oi", code="ai_provider_timeout")


def test_content_without_utf8_representation_fails_without_revealing_it():
    with pytest.raises(ValidationError) as caught:
        ChatResponse.from_response(Response(content=f"{SECRET}{SURROGATE}"))

    assert SECRET not in str(caught.value)


def test_response_repr_omits_the_content():
    assert SECRET not in repr(ChatResponse(id=uuid4(), content=SECRET))


# Erros


@pytest.mark.parametrize("code", ErrorCode)
def test_every_error_has_the_same_envelope(code):
    body = json.loads(ErrorResponse.from_code(code).model_dump_json())

    assert body == {"error": {"code": code.value, "message": body["error"]["message"]}}
    assert body["error"]["message"].strip()


def test_error_codes_are_stable():
    assert {code.value for code in ErrorCode} == {
        "invalid_request",
        "malformed_body",
        "payload_too_large",
        "not_found",
        "method_not_allowed",
        "processing_timeout",
        "internal_error",
    }


@pytest.mark.parametrize("extra", [{"message": SECRET}, {"detail": SECRET}])
def test_error_cannot_carry_details(extra):
    with pytest.raises(ValidationError):
        ErrorDetail(code=ErrorCode.INTERNAL_ERROR, **extra)
    with pytest.raises(ValidationError):
        ErrorResponse(error=ErrorDetail(code=ErrorCode.INTERNAL_ERROR), **extra)


# Integração com o framework, por uma rota que existe somente no teste


class SpyChatService(IChatService):
    def __init__(self) -> None:
        self.received: list[tuple[str, ConversationId | None]] = []

    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        self.received.append((message.content, conversation_id))
        return Response(content=message.content)


@pytest.fixture(scope="module")
def probe():
    service = SpyChatService()

    @asynccontextmanager
    async def opener() -> AsyncIterator[IChatService]:
        yield service

    app = create_app(opener)

    @app.post("/probe")
    async def route(body: ChatRequest, request: Request) -> ChatResponse:
        identity = body.conversation_id
        return ChatResponse.from_response(
            await request.state.chat_service.send(
                Message(content=body.message, role=MessageRole.USER),
                None if identity is None else ConversationId(identity),
            )
        )

    @app.get("/error")
    async def error() -> ErrorResponse:
        return ErrorResponse.from_code(ErrorCode.INTERNAL_ERROR)

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, service


@pytest.fixture
def http(probe):
    client, service = probe
    service.received.clear()
    return client, service.received


def post(client: TestClient, body: bytes):
    return client.post(
        "/probe", content=body, headers={"content-type": "application/json"}
    )


@by_name(INVALID_PAYLOADS)
def test_invalid_payload_never_reaches_the_application_layer(http, case):
    client, received = http

    response = post(client, json.dumps(case).encode())

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert received == []


@pytest.mark.parametrize(
    ("body", "status"), [(b"", 422), (b"{", 400), (b'{"message": "\xff"}', 400)]
)
def test_malformed_body_never_reaches_the_application_layer(http, body, status):
    client, received = http

    assert post(client, body).status_code == status
    assert received == []


@by_name(TEXTS)
def test_valid_text_makes_the_round_trip_unchanged(http, case):
    client, received = http

    response = post(
        client, json.dumps({"message": case, "conversation_id": case}).encode()
    )

    assert response.status_code == 200
    assert response.json().keys() == {"id", "content"}
    assert response.json()["content"] == case
    assert received == [(case, ConversationId(case))]


def test_largest_valid_request_is_accepted(http):
    client, received = http
    payload = {
        "message": "😀" * MAX_MESSAGE_LENGTH,
        "conversation_id": "😀" * MAX_CONVERSATION_ID_LENGTH,
    }
    body = json.dumps(payload).encode()

    assert post(client, body).status_code == 200
    assert len(received) == 1
    assert len(body) < MAX_BODY_SIZE


def test_error_envelope_is_serialized_by_the_framework(http):
    client, _ = http

    assert client.get("/error").json() == {
        "error": {
            "code": "internal_error",
            "message": "Não foi possível processar a solicitação.",
        }
    }


def test_every_schema_refuses_extra_fields():
    for schema in (ChatRequest, ChatResponse, ErrorDetail, ErrorResponse):
        assert issubclass(schema, BaseModel)
        assert schema.model_config["extra"] == "forbid"


def test_values_are_never_converted_between_types():
    with pytest.raises(ValidationError):
        ChatRequest(message=b"Oi")
    with pytest.raises(ValidationError):
        ChatResponse(id=str(uuid4()), content="Oi")
    with pytest.raises(ValidationError):
        ErrorDetail(code="internal_error")
