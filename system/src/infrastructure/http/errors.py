"""Tratamento centralizado de erros HTTP (ADR-035).

As respostas derivam somente do código do erro. Falhas controladas do Core não passam
por aqui: chegam como `Response` e são entregues com status 200.
"""

import logging
import traceback
from collections.abc import Mapping
from contextlib import suppress

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from application.failures import has_primary_record
from infrastructure.http.schemas import ErrorCode, ErrorResponse


logger = logging.getLogger("assist_engine.http")

_STATUS_CODES = {
    # Nesta API, somente a leitura do corpo produz o status 400.
    400: ErrorCode.MALFORMED_BODY,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
}


def error_response(
    status: int, code: ErrorCode, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        ErrorResponse.from_code(code).model_dump(mode="json"),
        status_code=status,
        headers=headers,
    )


async def handle_validation_error(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    # Somente o tipo é consultado: os erros também contêm os valores recebidos.
    if any(error["type"] == "json_invalid" for error in exc.errors()):
        return error_response(400, ErrorCode.MALFORMED_BODY)

    return error_response(422, ErrorCode.INVALID_REQUEST)


async def handle_http_exception(_: Request, exc: HTTPException) -> JSONResponse:
    status = exc.status_code
    default = (
        ErrorCode.INTERNAL_ERROR if status >= 500 else ErrorCode.INVALID_REQUEST
    )
    # `detail` e os demais cabeçalhos não são repassados. O nome de um cabeçalho não
    # diferencia maiúsculas de minúsculas, mas `exc.headers` é um mapeamento comum.
    allow = next(
        (
            value
            for name, value in (exc.headers or {}).items()
            if name.lower() == "allow"
        ),
        None,
    )

    return error_response(
        status,
        _STATUS_CODES.get(status, default),
        headers={"Allow": allow} if allow else None,
    )


async def handle_processing_timeout(_: Request, __: Exception) -> JSONResponse:
    with suppress(Exception):
        logger.error("HTTP request cancelled: processing time limit exceeded")

    return error_response(504, ErrorCode.PROCESSING_TIMEOUT)


class UnexpectedErrorMiddleware:
    """Fronteira externa das exceções inesperadas.

    Não as relança: o servidor registraria a mesma falha outra vez, com a mensagem da
    exceção, que pode conter dados da solicitação.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        response_started = False

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            response_started = True
            await send(message)

        try:
            await self._app(scope, receive, tracked_send)
        except Exception as exc:
            if not has_primary_record(exc):
                _log_unexpected(exc)

            # Com a resposta iniciada, o servidor encerra a conexão incompleta.
            if not response_started:
                response = error_response(500, ErrorCode.INTERNAL_ERROR)
                await response(scope, receive, send)


def _log_unexpected(exc: Exception) -> None:
    # Falha de logging não altera a resposta.
    with suppress(Exception):
        logger.error("Unexpected HTTP failure: %s", _describe(exc))


def _describe(exc: BaseException) -> str:
    """Descreve a falha e suas causas por tipo e localização, sem as mensagens."""
    descriptions: list[str] = []
    current: BaseException | None = exc
    seen: set[int] = set()

    while current is not None and id(current) not in seen:
        seen.add(id(current))
        frames = "".join(
            f"\n  {frame.filename}:{frame.lineno} in {frame.name}"
            for frame in traceback.extract_tb(current.__traceback__)
        )
        descriptions.append(f"{type(current).__name__}{frames}")

        if current.__cause__ is not None or current.__suppress_context__:
            current = current.__cause__
        else:
            current = current.__context__

    return "\ncaused by ".join(descriptions)
