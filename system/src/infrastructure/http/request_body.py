from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from infrastructure.http.errors import error_response
from infrastructure.http.schemas import ErrorCode


# Em bytes. A maior solicitação válida, com todos os caracteres escapados, ocupa cerca
# de 97,6 KB; o restante comporta a formatação do JSON.
MAX_BODY_SIZE = 100_000


class RequestBodyMiddleware:
    """Recusa corpos grandes demais ou que não são UTF-8 antes da leitura do JSON.

    O Content-Length só antecipa a recusa: o que decide é a contagem dos bytes
    recebidos. No máximo, `max_size` bytes e um bloco do servidor ficam em memória.
    """

    def __init__(self, app: ASGIApp, max_size: int = MAX_BODY_SIZE) -> None:
        self._app = app
        self._max_size = max_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        too_large = error_response(413, ErrorCode.PAYLOAD_TOO_LARGE)

        if _declared_size(scope) > self._max_size:
            await too_large(scope, receive, send)
            return

        body = bytearray()
        more_body = True

        while more_body:
            message = await receive()

            if message["type"] != "http.request":
                # O cliente desconectou antes de concluir o envio.
                return

            body += message.get("body", b"")
            more_body = message.get("more_body", False)

            if len(body) > self._max_size:
                await too_large(scope, receive, send)
                return

        if not _is_utf8_text(body):
            malformed = error_response(400, ErrorCode.MALFORMED_BODY)
            await malformed(scope, receive, send)
            return

        delivered = False

        async def replay() -> Message:
            nonlocal delivered

            if delivered:
                return await receive()

            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self._app(scope, replay, send)


def _declared_size(scope: Scope) -> int:
    try:
        return int(Headers(scope=scope).get("content-length", "0"))
    except ValueError:
        return 0


def _is_utf8_text(body: bytearray) -> bool:
    # O leitor de JSON do Python aceita surrogates codificados e detecta UTF-16 e
    # UTF-32. Sem BOM, esses formatos contêm bytes nulos, inválidos em JSON.
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return False

    return 0 not in body
