"""Destino real das chamadas, do HTTP da API até servidores locais simulados."""

import json
import logging
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from composition_root import open_chat_service
from infrastructure.http.app import create_app


API_KEY = "sk-SEGREDO"
MESSAGE = "MENSAGEM-SEGREDO"
COMPLETION = {
    "id": "c",
    "object": "chat.completion",
    "created": 0,
    "model": "m",
    "choices": [
        {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": "Oi!"},
        }
    ],
}


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, status: int = 200, location: str | None = None) -> None:
        super().__init__(("127.0.0.1", 0), LocalHandler)
        self.status = status
        self.location = location
        self.received: list[str] = []
        self.thread = threading.Thread(target=self.serve_forever, args=(0.02,))
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/v1"

    def stop(self) -> None:
        self.shutdown()
        self.thread.join()
        self.server_close()


class LocalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: LocalServer

    def log_message(self, *_: object) -> None:
        pass

    def respond(self) -> None:
        self.rfile.read(int(self.headers.get("content-length", 0)))
        self.server.received.append(f"{self.command} {self.path}")
        body = json.dumps(COMPLETION).encode()
        self.send_response(self.server.status)
        if self.server.location is not None:
            self.send_header("location", self.server.location)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = respond


@pytest.fixture
def start() -> Iterator[Callable[..., LocalServer]]:
    servers: list[LocalServer] = []

    def start_server(*arguments: object) -> LocalServer:
        servers.append(LocalServer(*arguments))
        return servers[-1]

    yield start_server

    for server in servers:
        server.stop()


def ask(server: LocalServer):
    environ = {
        "OPENAI_API_KEY": API_KEY,
        "OPENAI_MODEL": "m",
        "OPENAI_BASE_URL": server.url,
        "OPENAI_ALLOW_INSECURE_BASE_URL": "1",
    }
    with TestClient(create_app(lambda: open_chat_service(environ))) as client:
        return client.post("/v1/chat", json={"message": MESSAGE})


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_redirect_is_not_followed_and_is_a_controlled_failure(start, status, caplog):
    caplog.set_level(logging.DEBUG)
    destination = start()
    origin = start(status, f"{destination.url}/chat/completions")

    response = ask(origin)

    # Uma única chamada ao destino configurado, e nenhuma ao indicado por ele.
    assert origin.received == ["POST /v1/chat/completions"]
    assert destination.received == []
    assert response.status_code == 200
    assert response.json().keys() == {"id", "content"}
    assert response.json()["content"] != "Oi!"
    assert "ai_provider_request_rejected" in caplog.text
    assert "SEGREDO" not in caplog.text + response.text
    assert destination.url not in response.text


def test_loopback_call_does_not_go_through_an_environment_proxy(start, monkeypatch):
    proxy, origin = start(), start()
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{proxy.server_port}")
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)

    assert ask(origin).json()["content"] == "Oi!"
    assert origin.received == ["POST /v1/chat/completions"]
    assert proxy.received == []
