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
from core.ai.knowledge_grounding import (
    INSTRUCTIONS_WITH_EVIDENCE,
    INSTRUCTIONS_WITHOUT_EVIDENCE,
    NO_EVIDENCE_ANSWER,
    RETRIEVAL_FAILURE,
    UNGROUNDED_NOTICE,
    append_block,
    format_evidences,
    format_sources,
    is_utf8_encodable,
    require_encodable,
)
from core.ai.knowledge_policy import KnowledgeMode, KnowledgePolicy
from core.ai.logging import logger
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.memory_entry import MemoryEntry
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, Result, SuccessResult
from core.knowledge.exceptions import KnowledgeRetrievalError
from core.knowledge.knowledge_retriever import (
    IKnowledgeRetriever,
    KnowledgeRetrievalRequest,
)


# Mensagens seguras: não expõem detalhes internos do provider (ADR-025).
_UNSUPPORTED_CONTENT = ControlledFailureResult(
    content="No momento, só consigo processar mensagens de texto.",
    code="ai_unsupported_content",
)

_EMPTY_RESPONSE = ControlledFailureResult(
    content="Não foi possível gerar uma resposta.",
    code="ai_empty_response",
)

_RETRIEVAL_FAILED = ControlledFailureResult(
    content=RETRIEVAL_FAILURE,
    code="knowledge.retrieval_failed",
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


def _user_message(content: str) -> AIProviderMessage:
    return AIProviderMessage(role=AIProviderMessageRole.USER, content=content)


def _system_message(content: str) -> AIProviderMessage:
    return AIProviderMessage(role=AIProviderMessageRole.SYSTEM, content=content)


def _append_to_success(result: Result, block: str) -> Result:
    # Falhas controladas nunca recebem aviso nem fontes (ADR-031).
    if not isinstance(result, SuccessResult):
        return result

    return SuccessResult(content=append_block(result.content, block))


class AIEngine(Executor):
    """Gera respostas pelo provider, com recuperação documental opcional (ADR-029).

    `knowledge_retriever` e `knowledge_policy` são informados juntos; sem eles,
    Knowledge fica desabilitado.
    """

    def __init__(
        self,
        provider: IAIProvider,
        knowledge_retriever: IKnowledgeRetriever | None = None,
        knowledge_policy: KnowledgePolicy | None = None,
    ) -> None:
        if (knowledge_retriever is None) != (knowledge_policy is None):
            raise ValueError(
                "AIEngine knowledge_retriever and knowledge_policy must be "
                "provided together."
            )

        self._provider = provider
        self._knowledge_retriever = knowledge_retriever
        self._knowledge_policy = knowledge_policy

    async def execute(self, request: Request, context: Context) -> Result:
        message = request.message

        if not isinstance(message.content, str):
            return _UNSUPPORTED_CONTENT

        # O histórico contém somente turnos anteriores (ADR-027): a mensagem atual é
        # acrescentada por último, sempre como mensagem do usuário.
        history = tuple(_to_provider_message(entry) for entry in context.memory_entries)
        question = _user_message(message.content)

        if self._knowledge_retriever is None or self._knowledge_policy is None:
            return await self._generate((*history, question), request.interaction_id)

        return await self._execute_with_knowledge(
            self._knowledge_retriever,
            self._knowledge_policy,
            history,
            question,
            request.interaction_id,
        )

    async def _execute_with_knowledge(
        self,
        retriever: IKnowledgeRetriever,
        policy: KnowledgePolicy,
        history: tuple[AIProviderMessage, ...],
        question: AIProviderMessage,
        interaction_id: str | None,
    ) -> Result:
        # Verificação própria, e não um `except` sobre a consulta: um ValueError do
        # Retriever é inesperado e se propaga.
        if not is_utf8_encodable(question.content):
            return _UNSUPPORTED_CONTENT

        retrieval_request = KnowledgeRetrievalRequest(
            query=question.content,
            limit=policy.limit,
            max_content_length=policy.max_content_length,
        )

        try:
            retrieval = await retriever.retrieve(retrieval_request)
        except KnowledgeRetrievalError as exc:
            self._log_failure(
                "Knowledge retrieval", _RETRIEVAL_FAILED.code, exc, interaction_id
            )
            return _RETRIEVAL_FAILED

        evidences = retrieval.evidences

        if not evidences:
            if policy.mode is KnowledgeMode.STRICT_GROUNDED:
                return SuccessResult(content=NO_EVIDENCE_ANSWER)

            result = await self._generate(
                (_system_message(INSTRUCTIONS_WITHOUT_EVIDENCE), *history, question),
                interaction_id,
            )
            return _append_to_success(result, UNGROUNDED_NOTICE)

        require_encodable(evidences)

        result = await self._generate(
            (
                _system_message(INSTRUCTIONS_WITH_EVIDENCE),
                *history,
                _user_message(format_evidences(evidences)),
                question,
            ),
            interaction_id,
        )
        return _append_to_success(
            result, format_sources(evidences, policy.max_sources_length)
        )

    async def _generate(
        self, messages: tuple[AIProviderMessage, ...], interaction_id: str | None
    ) -> Result:
        try:
            response = await self._provider.generate(AIProviderRequest(messages))
        except tuple(_PROVIDER_FAILURES) as exc:
            failure = next(
                result
                for error_type, result in _PROVIDER_FAILURES.items()
                if isinstance(exc, error_type)
            )
            self._log_failure("AI Provider", failure.code, exc, interaction_id)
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
        origin: str,
        code: str,
        exc: AIProviderError | KnowledgeRetrievalError,
        interaction_id: str | None,
    ) -> None:
        # Somente os tipos: textos de erro podem conter trechos da mensagem, de
        # documentos ou da credencial. Falha de logging não altera o resultado.
        with suppress(Exception):
            logger.error(
                "%s failure: code=%s error=%s cause=%s interaction_id=%s",
                origin,
                code,
                type(exc).__name__,
                type(exc.__cause__).__name__ if exc.__cause__ else None,
                interaction_id,
            )
