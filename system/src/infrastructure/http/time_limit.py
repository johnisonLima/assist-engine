import asyncio
from collections.abc import Coroutine
from typing import TypeVar


# Em segundos. Comporta uma geração longa e as novas tentativas rápidas do SDK da
# OpenAI, que sozinho esperaria até 600 s por tentativa.
REQUEST_TIMEOUT = 60.0

T = TypeVar("T")


class ProcessingTimeoutError(Exception):
    """A solicitação foi cancelada por exceder o tempo máximo."""


async def run_with_time_limit(operation: Coroutine[object, object, T], limit: float) -> T:
    """Aguarda a operação e a cancela quando o limite é excedido.

    Só retorna depois que a operação termina de fato: o cancelamento pode esperar o
    encerramento de um recurso, e a espera total pode passar do limite. Um resultado
    obtido nesse intervalo é aproveitado, e uma falha é propagada.

    Não usa `wait_for`, que confundiria um `TimeoutError` da própria operação com o
    limite excedido.
    """
    task = asyncio.ensure_future(operation)

    try:
        await asyncio.wait({task}, timeout=limit)
    except asyncio.CancelledError:
        # Quem aguardava foi cancelado: a operação não pode continuar sozinha.
        await _cancel(task)
        raise

    if not task.done():
        await _cancel(task)

        if task.cancelled():
            raise ProcessingTimeoutError

    return task.result()


async def _cancel(task: "asyncio.Future[T]") -> None:
    task.cancel()
    await asyncio.wait({task})

    # Consultar a exceção evita que o asyncio a registre, com sua mensagem.
    if not task.cancelled():
        task.exception()
