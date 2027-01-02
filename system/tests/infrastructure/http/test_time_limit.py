import asyncio
import logging

import pytest

from infrastructure.http.time_limit import (
    REQUEST_TIMEOUT,
    ProcessingTimeoutError,
    run_with_time_limit,
)


SHORT = 0.02


async def no_other_task() -> bool:
    await asyncio.sleep(0)
    return asyncio.all_tasks() == {asyncio.current_task()}


def test_default_limit():
    assert REQUEST_TIMEOUT == 60


def test_result_and_failure_within_the_limit_are_returned_unchanged():
    # Um TimeoutError da própria operação não é o limite excedido.
    error = TimeoutError("da operação")

    async def succeed() -> str:
        return "ok"

    async def fail() -> str:
        raise error

    assert asyncio.run(run_with_time_limit(succeed(), 5)) == "ok"
    with pytest.raises(TimeoutError) as caught:
        asyncio.run(run_with_time_limit(fail(), 5))
    assert caught.value is error


def test_exceeded_limit_waits_for_the_cleanup_and_leaves_no_task():
    events: list[str] = []

    async def operation() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(SHORT)
            events.append("recurso encerrado")

    async def run() -> None:
        with pytest.raises(ProcessingTimeoutError):
            await run_with_time_limit(operation(), SHORT)
        assert events == ["recurso encerrado"]
        assert await no_other_task()

    asyncio.run(run())


def test_result_obtained_during_the_cancellation_is_used():
    async def operation() -> str:
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            return "pronto"

    assert asyncio.run(run_with_time_limit(operation(), SHORT)) == "pronto"


def test_failure_during_the_cancellation_is_not_reported_as_timeout():
    async def operation() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            raise OSError("falha ao encerrar")

    with pytest.raises(OSError, match="falha ao encerrar"):
        asyncio.run(run_with_time_limit(operation(), SHORT))


@pytest.mark.parametrize("fails", [False, True])
def test_cancelling_the_caller_cancels_the_operation(caplog, fails):
    caplog.set_level(logging.DEBUG)
    events: list[str] = []

    async def operation() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(SHORT)
            events.append("recurso encerrado")
            if fails:
                raise OSError("SEGREDO")

    async def run() -> None:
        caller = asyncio.create_task(run_with_time_limit(operation(), 5))
        await asyncio.sleep(SHORT)
        caller.cancel()
        with pytest.raises(asyncio.CancelledError):
            await caller
        assert events == ["recurso encerrado"]
        assert await no_other_task()

    asyncio.run(run())
    assert "SEGREDO" not in caplog.text
