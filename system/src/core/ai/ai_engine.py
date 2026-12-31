from contextlib import suppress

from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderMessage,
    AIProviderMessageRole,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.ai.exceptions import (
    AIProviderAuthenticationError,
    AIProviderError,
    AIProviderInvalidResponseError,
    AIProviderRateLimitError,
    AIProviderRequestError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)
from core.ai.logging import logger
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.memory_entry import MemoryEntry
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, Result, SuccessResult


# Mensagens seguras: não expõem detalhes internos do provider (ADR-025).
_UNSUPPORTED_CONTENT = ControlledFailureResult(
    content="No momento, só consigo processar mensagens de texto.",
    code="ai_unsupported_content",
)

_EMPTY_RESPONSE = ControlledFailureResult(
    content="Não foi possível gerar uma resposta.",
    code="ai_empty_response",
)

_FINISH_REASON_FAILURES: dict[AIProviderFinishReason, ControlledFailureResult] = {
    AIProviderFinishReason.OUTPUT_LIMIT_REACHED: ControlledFailureResult(
        content="A resposta excedeu o tamanho permitido e não foi concluída.",
        code="ai_output_limit_reached",
    ),
    AIProviderFinishReason.CONTENT_FILTERED: ControlledFailureResult(
        content="A resposta foi bloqueada por um filtro de conteúdo.",
        code="ai_content_filtered",
    ),
    AIProviderFinishReason.OTHER: ControlledFailureResult(
        content="A geração da resposta não foi concluída normalmente.",
        code="ai_provider_other_finish_reason",
    ),
}

_UNAVAILABLE_CONTENT = (
    "O serviço de inteligência artificial está indisponível no momento."
)

_PROVIDER_FAILURES: dict[type[AIProviderError], ControlledFailureResult] = {
    AIProviderAuthenticationError: ControlledFailureResult(
        content=_UNAVAILABLE_CONTENT,
        code="ai_provider_authentication_error",
    ),
    AIProviderRateLimitError: ControlledFailureResult(
        content=(
            "O serviço de inteligência artificial atingiu seu limite de uso. "
            "Tente novamente mais tarde."
        ),
        code="ai_provider_rate_limit",
    ),
    AIProviderTimeoutError: ControlledFailureResult(
        content="O serviço de inteligência artificial demorou demais para responder.",
        code="ai_provider_timeout",
    ),
    AIProviderUnavailableError: ControlledFailureResult(
        content=_UNAVAILABLE_CONTENT,
        code="ai_provider_unavailable",
    ),
    AIProviderInvalidResponseError: ControlledFailureResult(
        content="O serviço de inteligência artificial retornou uma resposta inválida.",
        code="ai_provider_invalid_response",
    ),
    AIProviderRequestError: ControlledFailureResult(
        content="O serviço de inteligência artificial não aceitou a solicitação.",
        code="ai_provider_request_rejected",
    ),
}


def _to_provider_message(entry: MemoryEntry) -> AIProviderMessage:
    # `sequence` pertence ao armazenamento e não é exposta ao provider.
    return AIProviderMessage(
        role=AIProviderMessageRole(entry.role.value), content=entry.content
    )


class AIEngine(Executor):
    def __init__(self, provider: IAIProvider) -> None:
        self._provider = provider

    async def execute(self, request: Request, context: Context) -> Result:
        message = request.message

        if not isinstance(message.content, str):
            return _UNSUPPORTED_CONTENT

        # O histórico contém somente turnos anteriores (ADR-027): a mensagem atual é
        # acrescentada por último, sempre como mensagem do usuário.
        provider_request = AIProviderRequest(
            messages=(
                *(_to_provider_message(entry) for entry in context.memory_entries),
                AIProviderMessage(
                    role=AIProviderMessageRole.USER, content=message.content
                ),
            )
        )

        try:
            response = await self._provider.generate(provider_request)
        except tuple(_PROVIDER_FAILURES) as exc:
            failure = next(
                result
                for error_type, result in _PROVIDER_FAILURES.items()
                if isinstance(exc, error_type)
            )
            self._log_failure(failure.code, exc, request.interaction_id)
            return failure

        return self._to_result(response)

    @staticmethod
    def _to_result(response: AIProviderResponse) -> Result:
        if response.finish_reason is not AIProviderFinishReason.COMPLETED:
            return _FINISH_REASON_FAILURES[response.finish_reason]

        if response.content is None or not response.content.strip():
            return _EMPTY_RESPONSE

        return SuccessResult(content=response.content)

    @staticmethod
    def _log_failure(
        code: str, exc: AIProviderError, interaction_id: str | None
    ) -> None:
        # Somente os tipos: textos de erro do provider podem conter trechos da
        # mensagem ou da credencial. Falha de logging não altera o resultado.
        with suppress(Exception):
            logger.error(
                "AI Provider failure: code=%s error=%s cause=%s interaction_id=%s",
                code,
                type(exc).__name__,
                type(exc.__cause__).__name__ if exc.__cause__ else None,
                interaction_id,
            )
