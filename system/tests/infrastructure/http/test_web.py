"""Entrega dos arquivos da interface web (ADR-037)."""

import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import infrastructure.http.web as web
from application.chat_service import IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message
from core.domain.response import Response
from infrastructure.http.app import create_app


STATIC = Path(web.__file__).parent / "static"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/static/styles.css": ("styles.css", "text/css; charset=utf-8"),
}
NOT_FOUND = {
    "error": {"code": "not_found", "message": "O recurso solicitado não existe."}
}


class SpyChatService(IChatService):
    def __init__(self) -> None:
        self.received: list[str] = []

    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        self.received.append(message.content)
        return Response(content="Oi")


@pytest.fixture
def service() -> SpyChatService:
    return SpyChatService()


@pytest.fixture
def client(service) -> Iterator[TestClient]:
    @asynccontextmanager
    async def opener() -> AsyncIterator[IChatService]:
        yield service

    with TestClient(create_app(opener)) as client:
        yield client


@pytest.mark.parametrize("path", FILES)
def test_file_is_delivered_with_its_type(client, path):
    name, content_type = FILES[path]

    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"] == content_type
    assert response.content == (STATIC / name).read_bytes()


def test_every_static_file_has_a_route():
    assert {path.name for path in STATIC.iterdir()} == {
        name for name, _ in FILES.values()
    }


@pytest.mark.parametrize("path", FILES)
def test_security_headers(client, path):
    headers = client.get(path).headers
    directives = [
        directive.split() for directive in headers["content-security-policy"].split(";")
    ]

    # A igualdade recusa qualquer origem ou exceção acrescentada à política.
    assert {name: sources for name, *sources in directives} == {
        "default-src": ["'none'"],
        "script-src": ["'self'"],
        "style-src": ["'self'"],
        "connect-src": ["'self'"],
        "base-uri": ["'none'"],
        "form-action": ["'none'"],
        "frame-ancestors": ["'none'"],
    }
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-cache"


def test_page_respects_its_own_policy():
    # O navegador bloquearia em silêncio o que a política não permite.
    page = (STATIC / "index.html").read_text(encoding="utf-8")

    assert set(re.findall(r'(?:src|href)="([^"]*)"', page)) == set(FILES) - {"/"}
    assert re.findall(r"<script[^>]*>(.*?)</script>", page, re.DOTALL) == [""]
    assert not re.search(r"<style|\sstyle=|\son\w+=", page)


@pytest.mark.parametrize(
    "path",
    [
        "/index.html",
        "/static",
        "/static/",
        "/static/index.html",
        "/static/missing.js",
        "/static/app.js/",
        "/static/../web.py",
        "/static/%2e%2e/web.py",
        "/static/..%2fweb.py",
        "/static/app.js%00",
    ],
)
def test_other_paths_are_404_in_the_error_envelope(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.json() == NOT_FOUND


@pytest.mark.parametrize("path", FILES)
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_other_methods_are_405_with_allow(client, path, method):
    response = client.request(method, path)

    assert response.status_code == 405
    # Conforme a versão do framework, HEAD também é oferecido.
    assert "GET" in response.headers["allow"].split(", ")
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_chat_contract_is_preserved(client, service):
    refused = client.get("/v1/chat")
    answered = client.post("/v1/chat", json={"message": "Olá"})

    assert (refused.status_code, refused.headers["allow"]) == (405, "POST")
    assert answered.status_code == 200
    assert answered.json().keys() == {"id", "content"}
    assert service.received == ["Olá"]
    # A política pertence às respostas da interface, não às da API.
    assert "content-security-policy" not in answered.headers


def test_files_do_not_use_the_chat_service():
    def opener():
        pytest.fail("o serviço não deveria ser aberto")

    # Sem `with`, o lifespan não é executado: nenhum serviço está disponível.
    client = TestClient(create_app(opener))

    assert [client.get(path).status_code for path in FILES] == [200] * len(FILES)
