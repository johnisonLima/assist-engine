"""Servidor Uvicorn real e SDK real da OpenAI, diante de uma OpenAI local simulada."""

import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import uvicorn

import main
from composition_root import open_chat_service
from infrastructure.http.app import create_app


MAIN = Path(main.__file__)
API_KEY = "sk-SEGREDO"
DEADLINE = 20


def wait_for(condition: Callable[[], object]) -> object:
    limit = time.monotonic() + DEADLINE
    while not (value := condition()):
        assert time.monotonic() < limit, "tempo esgotado"
        time.sleep(0.02)
    return value


class FakeOpenAI(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), FakeOpenAIHandler)
        self.received: list[list[str]] = []
        self.connections = 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/v1"


class FakeOpenAIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: FakeOpenAI

    def setup(self) -> None:
        super().setup()
        self.server.connections += 1

    def finish(self) -> None:
        self.server.connections -= 1
        super().finish()

    def log_message(self, *_: object) -> None:
        pass

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        texts = [message["content"] for message in body["messages"]]
        self.server.received.append(texts)
        if texts[-1] == "trave":
            # Sem resposta: só termina quando o cliente fecha a conexão.
            self.connection.settimeout(DEADLINE)
            self.connection.recv(1)
            self.close_connection = True
            return
        status, answer = 200, {
            "id": "c",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": f"re: {texts[-1]}"},
                }
            ],
        }
        if texts[-1] == "negue":
            status, answer = 401, {"error": {"message": API_KEY}}
        data = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def openai_server() -> Iterator[FakeOpenAI]:
    with FakeOpenAI() as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        yield server
        server.shutdown()
        thread.join(DEADLINE)


def chat(port: int, text: str, conversation_id: str | None = None) -> tuple[int, dict]:
    """Envia a requisição por um socket, sem biblioteca HTTP."""
    payload = {"message": text, "conversation_id": conversation_id}
    body = json.dumps(payload).encode()
    head = (
        "POST /v1/chat HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
    )
    received = b""
    with socket.create_connection(("127.0.0.1", port), DEADLINE) as connection:
        connection.sendall(head.encode() + body)
        while chunk := connection.recv(65536):
            received += chunk
    headers, _, content = received.partition(b"\r\n\r\n")
    return int(headers.split()[1]), json.loads(content)


def fetch(port: int, path: str) -> tuple[int, str]:
    connection = HTTPConnection("127.0.0.1", port, timeout=DEADLINE)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


@contextmanager
def official_server(
    tmp_path: Path, *arguments: str, **variables: str
) -> Iterator[tuple[subprocess.Popen, Path]]:
    log = tmp_path / "server.log"
    inherited = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("OPENAI_", "MEMORY_", "KNOWLEDGE_"))
    }
    with log.open("wb") as output:
        process = subprocess.Popen(
            [sys.executable, str(MAIN), *arguments],
            env={**inherited, **variables},
            stdout=output,
            stderr=output,
            cwd=tmp_path,
        )
        try:
            yield process, log
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(DEADLINE)


def test_official_command_serves_a_conversation_and_shuts_down(openai_server, tmp_path):
    with official_server(
        tmp_path,
        "--port=0",
        OPENAI_API_KEY=API_KEY,
        OPENAI_MODEL="m",
        OPENAI_BASE_URL=openai_server.url,
        OPENAI_ALLOW_INSECURE_BASE_URL="1",
        MEMORY_DATABASE_PATH=str(tmp_path / "memory.db"),
        MEMORY_HISTORY_LIMIT="4",
    ) as (process, log):
        match = wait_for(
            lambda: re.search(r"running on http://127\.0\.0\.1:(\d+)", log.read_text())
        )
        port = int(match[1])
        # Porta 0: o sistema escolhe uma livre, nunca a padrão.
        assert port != 8000

        # A interface vem da mesma origem e não aciona o provider.
        status, page = fetch(port, "/")
        assert (status, "<title>Assist Engine</title>" in page) == (200, True)
        for resource in ("/static/app.js", "/static/styles.css"):
            assert resource in page
            assert fetch(port, resource)[0] == 200
        assert openai_server.received == []

        status, answer = chat(port, "Olá 😀", "a")
        assert (status, answer["content"]) == (200, "re: Olá 😀")
        assert chat(port, "dois", "a")[0] == 200
        assert openai_server.received == [
            ["Olá 😀"],
            ["Olá 😀", "re: Olá 😀", "dois"],
        ]

        status, answer = chat(port, "negue", "a")
        assert (status, answer.keys()) == (200, {"id", "content"})
        status, answer = chat(port, " ")
        assert (status, answer["error"]["code"]) == (422, "invalid_request")

        # O cliente da OpenAI mantém a conexão aberta até o encerramento.
        assert openai_server.connections == 1
        process.send_signal(signal.SIGTERM)
        process.wait(DEADLINE)
        wait_for(lambda: openai_server.connections == 0)

    output = log.read_text()
    assert "Application shutdown complete." in output
    assert "ai_provider_authentication_error" in output
    assert "Traceback" not in output
    assert API_KEY not in output
    assert "Olá" not in output


@pytest.mark.parametrize(
    ("variables", "message"),
    [
        ({}, "Environment variable OPENAI_API_KEY is required."),
        (
            {
                "OPENAI_API_KEY": API_KEY,
                "OPENAI_MODEL": "m",
                "MEMORY_HISTORY_LIMIT": "4",
            },
            "Environment variable MEMORY_DATABASE_PATH is required.",
        ),
        (
            {
                "OPENAI_API_KEY": API_KEY,
                "OPENAI_MODEL": "m",
                "OPENAI_BASE_URL": f"https://user:{API_KEY}@h.test/v1",
            },
            "OpenAI base_url cannot contain credentials.",
        ),
        (
            {
                "OPENAI_API_KEY": API_KEY,
                "OPENAI_MODEL": "m",
                "OPENAI_BASE_URL": "http://127.0.0.1:9/v1",
            },
            "OpenAI base_url must use HTTPS.",
        ),
    ],
)
def test_official_command_does_not_start_with_invalid_configuration(
    tmp_path, variables, message
):
    with official_server(tmp_path, "--port=0", **variables) as (process, log):
        assert process.wait(DEADLINE) == 3

    output = log.read_text()
    assert message in output
    assert "running on" not in output
    assert API_KEY not in output


def test_importing_the_entry_point_loads_neither_the_server_nor_the_providers():
    code = (
        "import sys, main; "
        "sys.exit(bool({'uvicorn', 'fastapi', 'openai', 'composition_root'}"
        " & set(sys.modules)))"
    )

    subprocess.run([sys.executable, "-c", code], cwd=MAIN.parent, check=True)


def test_missing_api_dependencies_are_explained(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])
    monkeypatch.setitem(sys.modules, "uvicorn", None)

    with pytest.raises(SystemExit, match=r"uvicorn.*\[api\]"):
        main.main()


def test_timeout_releases_the_connection_to_the_provider(openai_server):
    environ = {
        "OPENAI_API_KEY": API_KEY,
        "OPENAI_MODEL": "m",
        "OPENAI_BASE_URL": openai_server.url,
        "OPENAI_ALLOW_INSECURE_BASE_URL": "1",
    }
    app = create_app(lambda: open_chat_service(environ), request_timeout=0.5)
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_config=None))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        wait_for(lambda: server.started)
        port = server.servers[0].sockets[0].getsockname()[1]

        status, answer = chat(port, "trave")

        assert (status, answer["error"]["code"]) == (504, "processing_timeout")
        wait_for(lambda: openai_server.connections == 0)
        # Uma única tentativa: o cancelamento também interrompe as do SDK.
        assert openai_server.received == [["trave"]]
        assert chat(port, "Oi")[0] == 200
    finally:
        server.should_exit = True
        thread.join(DEADLINE)

    assert not thread.is_alive()
