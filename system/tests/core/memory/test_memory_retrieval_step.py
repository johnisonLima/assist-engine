import asyncio
import logging

import pytest

from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from core.memory.logging import logger
from core.memory.memory_provider import IMemoryProvider
from core.memory.memory_retrieval_step import MemoryRetrievalStep
from core.pipeline.exceptions import PipelineStepError
from core.pipeline.pipeline import Pipeline


CONVERSATION = ConversationId("conversa-sigilosa")
INTENT = CapabilityIntent(CapabilityKey("orders.lookup"), {"order": 1})
OLD_ENTRY = MemoryEntry(role=MessageRole.USER, content="antiga", sequence=1)
# Fora de ordem de propósito: o Step não reordena o que recebe.
ENTRIES = (
    MemoryEntry(role=MessageRole.ASSISTANT, content="b", sequence=9),
    MemoryEntry(role=MessageRole.USER, content="a", sequence=8),
)


class StubProvider(IMemoryProvider):
    def __init__(self, outcome: tuple[MemoryEntry, ...] | BaseException) -> None:
        self.outcome = outcome
        self.calls: list[tuple[ConversationId, int]] = []

    async def get_entries(
        self, conversation_id: ConversationId, limit: int
    ) -> tuple[MemoryEntry, ...]:
        self.calls.append((conversation_id, limit))
        await asyncio.sleep(0)
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome

    async def append_entries(
        self, conversation_id: ConversationId, entries: tuple[MemoryEntry, ...]
    ) -> None:
        raise AssertionError("A recuperação não grava entradas.")


def execute(provider: IMemoryProvider, context: Context, limit: int = 7) -> Context:
    return asyncio.run(MemoryRetrievalStep(provider, limit).execute(context))


def memory_failure() -> MemoryProviderError:
    failure = MemoryProviderError("detalhe sigiloso")
    failure.__cause__ = OSError("causa sigilosa")
    return failure


def test_history_is_added_to_a_new_context():
    provider = StubProvider(ENTRIES)
    context = Context(conversation_id=CONVERSATION, capability_intent=INTENT)

    enriched = execute(provider, context)

    assert provider.calls == [(CONVERSATION, 7)]
    assert enriched == Context(
        conversation_id=CONVERSATION, capability_intent=INTENT, memory_entries=ENTRIES
    )
    assert context.memory_entries == ()


def test_context_without_conversation_is_returned_without_reading():
    provider = StubProvider(ENTRIES)
    context = Context(capability_intent=INTENT)

    assert execute(provider, context) is context
    assert provider.calls == []


@pytest.mark.parametrize(
    "limit, error",
    [
        (0, ValueError),
        (-1, ValueError),
        (None, TypeError),
        ("5", TypeError),
        (True, TypeError),
    ],
)
def test_invalid_limit_is_rejected_when_composed(limit, error):
    with pytest.raises(error):
        MemoryRetrievalStep(StubProvider(()), limit)


def test_limit_has_no_default():
    with pytest.raises(TypeError):
        MemoryRetrievalStep(StubProvider(()))


def test_step_does_not_keep_history_between_executions():
    provider = StubProvider(ENTRIES)
    step = MemoryRetrievalStep(provider, 7)

    async def run() -> Context:
        await step.execute(Context(conversation_id=CONVERSATION))
        provider.outcome = ()
        return await step.execute(Context(conversation_id=ConversationId("outra")))

    assert asyncio.run(run()).memory_entries == ()


# Falhas


def test_memory_failure_degrades_to_a_context_without_history():
    context = Context(
        conversation_id=CONVERSATION,
        capability_intent=INTENT,
        memory_entries=(OLD_ENTRY,),
    )

    result = asyncio.run(
        Pipeline([MemoryRetrievalStep(StubProvider(memory_failure()), 7)]).execute(
            context
        )
    )

    assert result == Context(conversation_id=CONVERSATION, capability_intent=INTENT)


def test_memory_failure_is_logged_once_without_sensitive_data(caplog):
    execute(StubProvider(memory_failure()), Context(conversation_id=CONVERSATION))

    (record,) = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert record.name == logger.name
    assert record.getMessage() == (
        "Memory retrieval failure: error=MemoryProviderError cause=OSError"
    )
    # Inclui o traceback, se houvesse um.
    assert "sigilos" not in caplog.text


def test_logging_failure_does_not_prevent_degradation():
    class BrokenHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            raise RuntimeError("Logging unavailable")

    handler = BrokenHandler()
    logger.addHandler(handler)

    try:
        result = execute(
            StubProvider(memory_failure()), Context(conversation_id=CONVERSATION)
        )
    finally:
        logger.removeHandler(handler)

    assert result == Context(conversation_id=CONVERSATION)


def test_unexpected_failure_follows_the_pipeline_policy():
    failure = RuntimeError("inesperada")
    pipeline = Pipeline([MemoryRetrievalStep(StubProvider(failure), 7)])

    with pytest.raises(PipelineStepError) as error:
        asyncio.run(pipeline.execute(Context(conversation_id=CONVERSATION)))

    assert error.value.__cause__ is failure


def test_cancellation_is_not_treated_as_memory_failure(caplog):
    async def run() -> None:
        started = asyncio.Event()

        class WaitingProvider(StubProvider):
            async def get_entries(self, conversation_id, limit):
                started.set()
                await asyncio.Event().wait()

        execution = asyncio.create_task(
            MemoryRetrievalStep(WaitingProvider(()), 7).execute(
                Context(conversation_id=CONVERSATION)
            )
        )
        await asyncio.wait_for(started.wait(), 5)
        execution.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(execution, 5)

    asyncio.run(run())

    assert not caplog.records
