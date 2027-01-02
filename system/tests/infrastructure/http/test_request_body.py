"""Exercita o middleware em ASGI puro, com controle de cada bloco e cabeçalho."""

import asyncio
import json

import pytest
from starlette.types import Message, Receive, Scope, Send

from infrastructure.http.request_body import MAX_BODY_SIZE, RequestBodyMiddleware


LIMIT = 10


class Exchange:
    def __init__(self, chunks: list[bytes], content_length: bytes | None) -> None:
        self.incoming: list[Message] = [
            {
                "type": "http.request",
                "body": chunk,
                "more_body": index < len(chunks) - 1,
            }
            for index, chunk in enumerate(chunks)
        ]
        self.headers = (
            [] if content_length is None else [(b"content-length", content_length)]
        )
        self.reads = 0
        self.delivered: list[bytes] = []
        self.following: list[Message] = []
        self.sent: list[Message] = []

    async def receive(self) -> Message:
        self.reads += 1
        return self.incoming.pop(0) if self.incoming else {"type": "http.disconnect"}

    async def send(self, message: Message) -> None:
        self.sent.append(message)

    async def app(self, scope: Scope, receive: Receive, send: Send) -> None:
        message = await receive()
        assert message["more_body"] is False
        self.delivered.append(message["body"])
        self.following.append(await receive())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    @property
    def status(self) -> int | None:
        return self.sent[0]["status"] if self.sent else None


def exchange(
    *chunks: bytes, content_length: bytes | None = None, limit: int = LIMIT
) -> Exchange:
    current = Exchange(list(chunks), content_length)
    scope = {"type": "http", "method": "POST", "headers": current.headers}
    asyncio.run(
        RequestBodyMiddleware(current.app, limit)(scope, current.receive, current.send)
    )
    return current


@pytest.mark.parametrize("content_length", [None, b"10", b"1", b"abc", b"-5", b""])
@pytest.mark.parametrize(
    "chunks", [(b"a" * 9,), (b"a" * 10,), (b"a" * 4, b"", b"b" * 6), (b"",)]
)
def test_body_up_to_the_limit_is_delivered_whole(chunks, content_length):
    result = exchange(*chunks, content_length=content_length)

    assert result.status == 200
    assert result.delivered == [b"".join(chunks)]
    # Depois do corpo, a aplicação volta a receber os eventos do servidor.
    assert result.following == [{"type": "http.disconnect"}]


@pytest.mark.parametrize("content_length", [None, b"1", b"10", b"abc", b"-5"])
@pytest.mark.parametrize("chunks", [(b"a" * 11,), (b"a" * 10, b"b"), (b"a" * 6,) * 2])
def test_body_above_the_limit_is_refused_whatever_the_header_says(
    chunks, content_length
):
    result = exchange(*chunks, content_length=content_length)

    assert result.status == 413
    assert result.delivered == []
    assert json.loads(result.sent[1]["body"])["error"]["code"] == "payload_too_large"


def test_declared_size_above_the_limit_is_refused_without_reading():
    result = exchange(b"a", content_length=b"11")

    assert result.status == 413
    assert result.reads == 0


def test_reading_stops_as_soon_as_the_limit_is_exceeded():
    result = exchange(*[b"a" * 6] * 100)

    assert result.status == 413
    assert result.reads == 2


def test_disconnection_during_the_upload_never_reaches_the_application():
    current = Exchange([b"a", b"b"], None)
    current.incoming.pop()

    asyncio.run(
        RequestBodyMiddleware(current.app, LIMIT)(
            {"type": "http", "method": "POST", "headers": []},
            current.receive,
            current.send,
        )
    )

    assert current.delivered == []
    assert current.sent == []


def test_other_protocols_pass_through():
    seen = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        seen.append((scope["type"], receive, send))

    asyncio.run(RequestBodyMiddleware(app)({"type": "lifespan"}, "receive", "send"))

    assert seen == [("lifespan", "receive", "send")]


@pytest.mark.parametrize(
    "body", ["ação 😀".encode(), b"\xef\xbb\xbf{}", b"", b"{"]
)
def test_utf8_body_is_delivered_unchanged(body):
    assert exchange(body, limit=100).delivered == [body]


@pytest.mark.parametrize(
    "body",
    [
        b"\xff",
        b"\xc3",
        b"\xed\xa0\x80",
        *('{"a": 1}'.encode(name) for name in ("utf-16", "utf-16-le", "utf-32-be")),
    ],
    ids=["byte", "truncado", "surrogate", "utf16_bom", "utf16_sem_bom", "utf32"],
)
def test_body_in_another_encoding_is_refused(body):
    result = exchange(body, limit=100)

    assert result.status == 400
    assert result.delivered == []
    assert json.loads(result.sent[1]["body"])["error"]["code"] == "malformed_body"


def test_character_split_between_chunks_is_valid():
    assert exchange(b"\xc3", b"\xa3").delivered == ["ã".encode()]


def test_default_limit():
    assert MAX_BODY_SIZE == 100_000
    assert exchange(b"a" * 100_000, limit=MAX_BODY_SIZE).status == 200
    assert exchange(b"a" * 100_001, limit=MAX_BODY_SIZE).status == 413
