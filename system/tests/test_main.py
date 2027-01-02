"""Argumentos da linha de comando, sem abrir portas nem recursos reais."""

import sys
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

import pytest
import uvicorn
from fastapi.testclient import TestClient

import composition_root
import main
from application.chat_service import IChatService


@pytest.fixture
def events(monkeypatch) -> list[object]:
    """Registra a porta recebida pelo servidor e a abertura da composição."""
    recorded: list[object] = []

    @asynccontextmanager
    async def open_chat_service(_: Mapping[str, str]) -> AsyncIterator[IChatService]:
        recorded.append("open_chat_service")
        yield None

    def run(app, *, port: int, **_: object) -> None:
        recorded.append(port)
        # Executa o lifespan, como o servidor faria.
        with TestClient(app):
            pass

    monkeypatch.setattr(composition_root, "open_chat_service", open_chat_service)
    monkeypatch.setattr(uvicorn, "run", run)
    return recorded


def run_main(monkeypatch, *arguments: str) -> None:
    monkeypatch.setattr(sys, "argv", ["main.py", *arguments])
    main.main()


@pytest.mark.parametrize("port", [0, 1, 65535])
def test_valid_port_reaches_the_server(monkeypatch, events, port):
    run_main(monkeypatch, f"--port={port}")

    assert events == [port, "open_chat_service"]


def test_default_port(monkeypatch, events):
    run_main(monkeypatch)

    assert events == [8000, "open_chat_service"]


@pytest.mark.parametrize("port", ["-1", "65536", "99999", "abc", "80.5", ""])
def test_invalid_port_is_refused_before_anything_starts(
    monkeypatch, capsys, events, port
):
    with pytest.raises(SystemExit) as caught:
        run_main(monkeypatch, f"--port={port}")

    assert caught.value.code == 2
    assert "de 0 a 65535" in capsys.readouterr().err
    assert events == []
