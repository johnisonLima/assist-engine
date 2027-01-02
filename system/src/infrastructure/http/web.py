"""Entrega dos arquivos da interface web (ADR-037)."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse


_STATIC = Path(__file__).parent / "static"

_HEADERS = {
    # As três últimas diretivas não são cobertas por `default-src`.
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    # O navegador revalida os arquivos e não combina versões diferentes deles.
    "Cache-Control": "no-cache",
}

# Uma rota por arquivo: nenhum caminho recebido chega ao sistema de arquivos, e os
# status 404 e 405 da API não mudam, como ocorreria com um diretório montado.
router = APIRouter()


@router.get("/")
async def page() -> FileResponse:
    return _file("index.html", "text/html")


@router.get("/static/app.js")
async def script() -> FileResponse:
    return _file("app.js", "text/javascript")


@router.get("/static/styles.css")
async def styles() -> FileResponse:
    return _file("styles.css", "text/css")


def _file(name: str, media_type: str) -> FileResponse:
    # Tipo explícito: com `nosniff`, o navegador recusa um tipo incorreto, e a dedução
    # pela extensão depende da configuração do sistema.
    return FileResponse(_STATIC / name, media_type=media_type, headers=_HEADERS)
