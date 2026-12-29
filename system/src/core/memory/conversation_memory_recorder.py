from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.domain.request import Request
from core.domain.result import (
    NeedsInputResult,
    NegativeResult,
    Result,
    SuccessResult,
)
from core.memory.memory_provider import IMemoryProvider
from core.memory.memory_recorder import IMemoryRecorder


# Variantes que representam diálogo. As demais, como ControlledFailureResult, não
# gravam nenhuma das mensagens do turno (ADR-027).
_RECORDED_RESULTS = (SuccessResult, NegativeResult, NeedsInputResult)


class ConversationMemoryRecorder(IMemoryRecorder):
    """Converte o turno em entradas de diálogo e as grava em uma única operação."""

    def __init__(self, provider: IMemoryProvider) -> None:
        self._provider = provider

    async def record(
        self, conversation_id: ConversationId, request: Request, result: Result
    ) -> None:
        if not isinstance(result, _RECORDED_RESULTS):
            return

        await self._provider.append_entries(
            conversation_id,
            (
                MemoryEntry(role=MessageRole.USER, content=request.message.content),
                MemoryEntry(role=MessageRole.ASSISTANT, content=result.content),
            ),
        )
