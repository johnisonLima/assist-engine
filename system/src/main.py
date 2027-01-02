"""Inicialização oficial da API HTTP: `python src/main.py`, a partir de `system/`."""

import argparse
import logging
import os


# Não há autenticação: a API só atende a própria máquina.
_HOST = "127.0.0.1"
_DEFAULT_PORT = 8000
_MAX_PORT = 65535

# Somado ao tempo máximo de uma requisição, cobre o cancelamento com o SQLite
# bloqueado. Limita a espera do encerramento por conexões que não terminam.
_SHUTDOWN_MARGIN_SECONDS = 15


def _port(text: str) -> int:
    try:
        port = int(text)
    except ValueError:
        port = None

    if port is None or not 0 <= port <= _MAX_PORT:
        raise argparse.ArgumentTypeError(
            f"a porta deve ser um número inteiro de 0 a {_MAX_PORT}"
        )

    return port


def main() -> None:
    parser = argparse.ArgumentParser(description="Inicia a API HTTP do Assist Engine.")
    parser.add_argument("--port", type=_port, default=_DEFAULT_PORT)
    port = parser.parse_args().port

    try:
        import uvicorn

        from infrastructure.http.app import create_app
        from infrastructure.http.time_limit import REQUEST_TIMEOUT
    except ModuleNotFoundError as exc:
        raise SystemExit(
            f"Dependência ausente: {exc.name}. Instale a API com: "
            'pip install -e ".[api]"'
        ) from None

    from composition_root import open_chat_service

    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # A composição ocorre na inicialização do servidor; se falhar, ele não inicia.
    uvicorn.run(
        create_app(lambda: open_chat_service(os.environ)),
        host=_HOST,
        port=port,
        timeout_graceful_shutdown=int(REQUEST_TIMEOUT) + _SHUTDOWN_MARGIN_SECONDS,
    )


if __name__ == "__main__":
    main()
