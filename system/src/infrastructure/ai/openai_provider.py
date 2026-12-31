from dataclasses import dataclass, field
from json import JSONDecodeError

import openai
from openai import AsyncOpenAI
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionAssistantMessageParam,
    ChatCompletionMessage,
    ChatCompletionMessageParam,
    ChatCompletionSystemMessageParam,
    ChatCompletionUserMessageParam,
)
from openai.types.chat.chat_completion import Choice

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
    AIProviderInvalidResponseError,
    AIProviderRateLimitError,
    AIProviderRequestError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)


_FINISH_REASONS = {
    "stop": AIProviderFinishReason.COMPLETED,
    "length": AIProviderFinishReason.OUTPUT_LIMIT_REACHED,
    "content_filter": AIProviderFinishReason.CONTENT_FILTERED,
}

_REQUEST_TIMEOUT_STATUS = 408


@dataclass(frozen=True)
class OpenAIProviderConfig:
    api_key: str = field(repr=False)
    model: str

    def __post_init__(self) -> None:
        if not self.api_key.strip():
            raise ValueError("OpenAI api_key cannot be empty.")

        if not self.model.strip():
            raise ValueError("OpenAI model cannot be empty.")


class OpenAIProvider(IAIProvider):
    """Adapter de `IAIProvider` para a API Chat Completions da OpenAI."""

    def __init__(
        self,
        config: OpenAIProviderConfig,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._model = config.model
        self._client = client or AsyncOpenAI(api_key=config.api_key)

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        messages = [_to_openai_message(message) for message in request.messages]

        try:
            completion = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
            )
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            raise AIProviderAuthenticationError(
                "OpenAI rejected authentication or authorization."
            ) from exc
        except openai.RateLimitError as exc:
            raise AIProviderRateLimitError("OpenAI rate limit or quota reached.") from exc
        except openai.APITimeoutError as exc:
            raise AIProviderTimeoutError("OpenAI request timed out.") from exc
        except (openai.APIConnectionError, openai.InternalServerError) as exc:
            raise AIProviderUnavailableError("OpenAI is unavailable.") from exc
        except (openai.APIResponseValidationError, JSONDecodeError) as exc:
            raise AIProviderInvalidResponseError(
                "OpenAI returned a malformed response."
            ) from exc
        except openai.APIStatusError as exc:
            if exc.status_code == _REQUEST_TIMEOUT_STATUS:
                raise AIProviderTimeoutError("OpenAI request timed out.") from exc

            raise AIProviderRequestError("OpenAI rejected the request.") from exc

        return _to_provider_response(completion)


def _to_openai_message(message: AIProviderMessage) -> ChatCompletionMessageParam:
    if message.role is AIProviderMessageRole.SYSTEM:
        return ChatCompletionSystemMessageParam(role="system", content=message.content)

    if message.role is AIProviderMessageRole.USER:
        return ChatCompletionUserMessageParam(role="user", content=message.content)

    if message.role is AIProviderMessageRole.ASSISTANT:
        return ChatCompletionAssistantMessageParam(
            role="assistant", content=message.content
        )

    # Um papel novo no contrato exige um mapeamento explícito (ADR-021).
    raise ValueError(f"Unsupported AI Provider message role: {message.role!r}.")


def _to_provider_response(completion: object) -> AIProviderResponse:
    # O SDK não valida o corpo recebido por padrão: campos podem estar ausentes
    # ou com tipos divergentes dos declarados.
    if not isinstance(completion, ChatCompletion) or not isinstance(
        completion.choices, list
    ):
        raise AIProviderInvalidResponseError("OpenAI response has no choices.")

    if not completion.choices or not isinstance(completion.choices[0], Choice):
        raise AIProviderInvalidResponseError("OpenAI response has no valid choice.")

    choice = completion.choices[0]

    if not isinstance(choice.message, ChatCompletionMessage):
        raise AIProviderInvalidResponseError("OpenAI choice has no message.")

    if not isinstance(choice.finish_reason, str):
        raise AIProviderInvalidResponseError("OpenAI choice has no finish reason.")

    # A OpenAI pode entregar o texto de uma recusa em campo próprio; para o
    # contrato, uma recusa textual é conteúdo normal (ADR-025).
    content = choice.message.content
    if content is None:
        content = choice.message.refusal

    if content is not None and not isinstance(content, str):
        raise AIProviderInvalidResponseError("OpenAI message content is not text.")

    return AIProviderResponse(
        content=content,
        finish_reason=_FINISH_REASONS.get(
            choice.finish_reason, AIProviderFinishReason.OTHER
        ),
    )
