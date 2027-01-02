"""Respostas e registros de erro, por rotas que existem somente no teste."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from starlette.types import Message as ASGIMessage

from application.chat_service import ChatService, IChatService
from composition_root import compose_application
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.message import Message, MessageRole
from core.domain.request import Request as CoreRequest
from core.domain.response import Response
from core.domain.result import ControlledFailureResult, Result
from core.pipeline.exceptions import PipelineStepError
from infrastructure.http.app import create_app
from infrastructure.http.request_body import MAX_BODY_SIZE
from infrastructure.http.schemas import ChatRequest, ChatResponse


SECRET = "sk-SEGREDO"
JSON = {"content-type": "application/json"}


class StubExecutor(Executor):
    async def execute(self, request: CoreRequest, context: Context) -> Result:
        return ControlledFailureResult(content="Indisponível.", code=SECRET)


@asynccontextmanager
async def opener() -> AsyncIterator[IChatService]:
    yield ChatService(
        compose_application(fallback_executor=StubExecutor()).orchestrator
    )


@pytest.fixture
def records(caplog) -> Callable[[], list[logging.LogRecord]]:
    caplog.set_level(logging.DEBUG)

    def relevant() -> list[logging.LogRecord]:
        # O cliente de testes registra as próprias requisições.
        return [r for r in caplog.records if not r.name.startswith(("http", "asyncio"))]

    return relevant


@pytest.fixture
def serve() -> Iterator[Callable[..., TestClient]]:
    """Publica um handler em /probe. Uma exceção que escape reprova o teste."""
    clients: list[TestClient] = []

    def start(handler: Callable, **options: object) -> TestClient:
        app = create_app(opener)
        app.add_api_route("/probe", handler, methods=["POST"], **options)
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield start

    for client in clients:
        client.__exit__(None, None, None)


async def accept(body: ChatRequest) -> ChatResponse:
    return ChatResponse.from_response(Response(content=body.message))


def assert_error(response, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    assert response.json().keys() == {"error"}
    assert response.json()["error"].keys() == {"code", "message"}
    assert response.json()["error"]["code"] == code
    assert SECRET not in response.text
    assert SECRET not in str(response.headers)


def shown(records: list[logging.LogRecord]) -> str:
    formatter = logging.Formatter()
    return "\n".join(formatter.format(record) for record in records)


# Entrada


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": ""},
        {"message": 1},
        {"message": [SECRET]},
        {"message": f"{SECRET}\ud800"},
        {"message": "Oi", "conversation_id": f"{SECRET}\udc00"},
        {"message": "Oi", SECRET: SECRET},
        {"message": "Oi", "\ud800": SECRET},
        {"message": SECRET * 1_000},
        [SECRET],
    ],
)
def test_invalid_input_is_422_and_is_not_logged(serve, records, payload):
    response = serve(accept).post("/probe", content=json.dumps(payload), headers=JSON)

    assert_error(response, 422, "invalid_request")
    assert SECRET not in shown(records())


@pytest.mark.parametrize(
    "body",
    [
        b"{",
        b"sk-SEGREDO",
        b'{"message": "sk-SEGREDO',
        b'{"message": "sk-SEGREDO\xff"}',
        b'{"message": "\xed\xa0\x80"}',
        b"[" * 90_000,
        b'{"message": ' + b"1" * 90_000 + b"}",
    ],
    ids=[
        "aberto",
        "texto",
        "string_aberta",
        "utf8",
        "surrogate_em_utf8",
        "aninhado",
        "numero_enorme",
    ],
)
def test_undecodable_body_is_400_and_is_not_logged(serve, records, body):
    response = serve(accept).post("/probe", content=body, headers=JSON)

    assert_error(response, 400, "malformed_body")
    assert SECRET not in shown(records())


@pytest.mark.parametrize(
    "content_type", [None, "text/plain", "application/x-www-form-urlencoded", "inválido"]
)
def test_body_that_is_not_declared_as_json_is_422(serve, content_type):
    headers = {} if content_type is None else {"content-type": content_type.encode()}

    response = serve(accept).post(
        "/probe", content=b'{"message": "sk-SEGREDO"}', headers=headers
    )

    assert_error(response, 422, "invalid_request")


def test_body_size_is_limited_before_the_json_is_read(serve):
    client = serve(accept)
    body = b'{"message": "Oi"}'

    def post(size: int):
        return client.post("/probe", content=body.ljust(size), headers=JSON)

    assert post(MAX_BODY_SIZE).status_code == 200
    assert_error(post(MAX_BODY_SIZE + 1), 413, "payload_too_large")
    # Também sem Content-Length e com conteúdo que não é JSON.
    chunks = (b"{" * 1_000 for _ in range(101))
    assert_error(
        client.post("/probe", content=chunks, headers=JSON), 413, "payload_too_large"
    )


# Rotas


@pytest.mark.parametrize("path", ["/static", f"/{SECRET}", "/probe/", "/docs"])
def test_unknown_route_is_404(serve, path):
    response = serve(accept).post(path, follow_redirects=False)

    assert_error(response, 404, "not_found")


def test_method_not_allowed_is_405_and_informs_the_allowed_ones(serve):
    response = serve(accept).get("/probe")

    assert_error(response, 405, "method_not_allowed")
    assert response.headers["allow"] == "POST"


@pytest.mark.parametrize("name", ["Allow", "allow", "ALLOW", "aLLoW"])
def test_allow_is_forwarded_whatever_its_capitalization(serve, name):
    async def fail() -> None:
        raise HTTPException(405, headers={"X-Detail": SECRET, name: "GET, POST"})

    response = serve(fail).post("/probe")

    assert_error(response, 405, "method_not_allowed")
    assert response.headers["allow"] == "GET, POST"
    assert "x-detail" not in response.headers


@pytest.mark.parametrize("headers", [None, {}, {"X-Allow": SECRET, "Allowed": SECRET}])
def test_405_without_allow_keeps_the_envelope(serve, headers):
    async def fail() -> None:
        raise HTTPException(405, headers=headers)

    response = serve(fail).post("/probe")

    assert_error(response, 405, "method_not_allowed")
    assert response.headers.keys() == {"content-type", "content-length"}


@pytest.mark.parametrize(
    ("status", "code"), [(418, "invalid_request"), (503, "internal_error")]
)
def test_other_http_exceptions_use_the_envelope_without_details(serve, status, code):
    async def fail() -> None:
        raise HTTPException(status, detail=SECRET, headers={"X-Detail": SECRET})

    response = serve(fail).post("/probe")

    assert_error(response, status, code)
    assert "x-detail" not in response.headers


# Falhas internas


def raise_runtime_error() -> None:
    raise RuntimeError(SECRET)


def raise_unicode_error() -> None:
    f"{SECRET}\ud800".encode()


def raise_chained() -> None:
    try:
        raise_runtime_error()
    except RuntimeError as exc:
        raise OSError(f"/var/{SECRET}.db") from exc


def raise_during_handling() -> None:
    try:
        raise_runtime_error()
    except RuntimeError:
        raise KeyError(SECRET)


def build_invalid_uuid() -> None:
    ChatResponse(id=SECRET, content="Oi")


def build_invalid_unicode() -> None:
    ChatResponse.from_response(Response(content=f"{SECRET}\ud800"))


@pytest.mark.parametrize(
    ("fail", "names"),
    [
        (raise_runtime_error, ["RuntimeError"]),
        (raise_unicode_error, ["UnicodeEncodeError"]),
        (raise_chained, ["OSError", "RuntimeError"]),
        (raise_during_handling, ["KeyError", "RuntimeError"]),
        (build_invalid_uuid, ["ValidationError"]),
        (build_invalid_unicode, ["ValidationError"]),
    ],
)
def test_unexpected_failure_is_500_with_one_safe_record(serve, records, fail, names):
    async def handler() -> None:
        fail()

    response = serve(handler).post("/probe")

    assert_error(response, 500, "internal_error")
    (record,) = [r for r in records() if r.levelno >= logging.WARNING]
    assert record.name == "assist_engine.http"
    text = shown([record])
    assert SECRET not in text
    # A origem de cada falha da cadeia continua identificável.
    assert [text.count(name) >= 1 for name in names] == [True] * len(names)
    assert f"in {fail.__name__}" in text
    assert text.count("caused by") == len(names) - 1


@pytest.mark.parametrize("chunks_before_failure", [0, 1])
def test_failure_while_the_server_delivers_the_body_is_500_with_one_safe_record(
    records, chunks_before_failure
):
    # A falha ocorre na leitura do corpo, antes das rotas. Em ASGI puro, porque o
    # cliente de testes não permite que a entrega do corpo falhe.
    chunks = [{"type": "http.request", "body": b"{", "more_body": True}]
    incoming = chunks * chunks_before_failure
    sent: list[ASGIMessage] = []

    async def receive() -> ASGIMessage:
        if incoming:
            return incoming.pop()
        raise RuntimeError(SECRET)

    async def send(message: ASGIMessage) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/chat",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
    }

    # Uma exceção que escape da aplicação reprova o teste.
    asyncio.run(create_app(opener)(scope, receive, send))

    start, body = sent
    assert start["status"] == 500
    assert (b"content-type", b"application/json") in start["headers"]
    assert json.loads(body["body"])["error"]["code"] == "internal_error"
    (record,) = [r for r in records() if r.levelno >= logging.WARNING]
    assert record.name == "assist_engine.http"
    assert SECRET not in shown([record]) + str(sent)


@pytest.mark.parametrize(
    "content",
    [{"id": SECRET, "content": "Oi"}, {"id": None}, {"content": SECRET}, object()],
)
def test_response_that_violates_the_schema_is_500(serve, records, content):
    async def handler() -> object:
        return content

    response = serve(handler, response_model=ChatResponse).post("/probe")

    assert_error(response, 500, "internal_error")
    assert SECRET not in shown(records())


def test_response_that_cannot_be_encoded_is_500(serve, records):
    async def handler() -> dict[str, str]:
        return {"content": f"{SECRET}\ud800"}

    response = serve(handler).post("/probe")

    assert_error(response, 500, "internal_error")
    assert SECRET not in shown(records())


def test_failure_already_recorded_by_the_pipeline_is_not_recorded_again(
    serve, records
):
    async def handler() -> None:
        raise PipelineStepError(SECRET)

    response = serve(handler).post("/probe")

    assert_error(response, 500, "internal_error")
    assert [r for r in records() if r.levelno >= logging.WARNING] == []


def test_logging_failure_does_not_change_the_response(serve, monkeypatch):
    def broken(*_: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr("infrastructure.http.errors.logger.error", broken)

    async def handler() -> None:
        raise_runtime_error()

    assert_error(serve(handler).post("/probe"), 500, "internal_error")


def test_failure_after_the_response_started_is_recorded_and_not_replaced(
    serve, records
):
    async def content() -> AsyncIterator[bytes]:
        yield b"parte"
        raise RuntimeError(SECRET)

    async def handler() -> StreamingResponse:
        return StreamingResponse(content())

    response = serve(handler).post("/probe")

    assert response.status_code == 200
    assert "error" not in response.text
    assert [r.name for r in records() if r.levelno >= logging.WARNING] == [
        "assist_engine.http"
    ]
    assert SECRET not in shown(records())


def test_application_keeps_serving_after_a_failure(serve):
    async def handler(body: ChatRequest) -> ChatResponse:
        if body.message == "falhe":
            raise_runtime_error()
        return await accept(body)

    client = serve(handler)

    assert client.post("/probe", json={"message": "falhe"}).status_code == 500
    assert client.post("/probe", json={"message": "Oi"}).status_code == 200


# Falhas controladas


def test_controlled_failure_remains_a_200_response(serve, records):
    async def handler(body: ChatRequest, request: Request) -> ChatResponse:
        message = Message(content=body.message, role=MessageRole.USER)
        return ChatResponse.from_response(
            await request.state.chat_service.send(message)
        )

    response = serve(handler).post("/probe", json={"message": "Oi"})

    assert response.status_code == 200
    assert response.json().keys() == {"id", "content"}
    assert response.json()["content"] == "Indisponível."
    assert SECRET not in response.text
    assert SECRET not in shown(records())
