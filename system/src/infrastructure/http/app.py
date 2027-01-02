"""Fábrica da aplicação HTTP (ADRs 035 e 037)."""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import TypedDict

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware

from application.chat_service import IChatService
from infrastructure.http.errors import (
    UnexpectedErrorMiddleware,
    handle_http_exception,
    handle_processing_timeout,
    handle_validation_error,
)
from infrastructure.http.request_body import RequestBodyMiddleware
from infrastructure.http.routes import router
from infrastructure.http.time_limit import REQUEST_TIMEOUT, ProcessingTimeoutError
from infrastructure.http.web import router as web_router


ChatServiceOpener = Callable[[], AbstractAsyncContextManager[IChatService]]


class AppState(TypedDict):
    """Dependências disponíveis às rotas por `request.state`."""

    chat_service: IChatService
    request_timeout: float


def create_app(
    open_chat_service: ChatServiceOpener, request_timeout: float = REQUEST_TIMEOUT
) -> FastAPI:
    """Cria uma aplicação independente, com `POST /v1/chat` e os arquivos da interface.

    `open_chat_service` é chamado a cada inicialização, nunca na criação. O contexto
    retornado entrega o serviço pronto e libera seus recursos no encerramento. Uma
    falha ao abri-lo impede a aplicação de iniciar.
    """

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[AppState]:
        async with open_chat_service() as chat_service:
            yield {"chat_service": chat_service, "request_timeout": request_timeout}

    # A documentação automática é uma exposição pública ainda não decidida.
    app = FastAPI(
        title="Assist Engine",
        lifespan=lifespan,
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        # Uma barra final a mais é outra rota, não um redirecionamento.
        redirect_slashes=False,
        # O primeiro é o mais externo e cobre também os demais.
        middleware=[
            Middleware(UnexpectedErrorMiddleware),
            Middleware(RequestBodyMiddleware),
        ],
        exception_handlers={
            RequestValidationError: handle_validation_error,
            HTTPException: handle_http_exception,
            ProcessingTimeoutError: handle_processing_timeout,
        },
    )
    app.include_router(router)
    app.include_router(web_router)

    return app
