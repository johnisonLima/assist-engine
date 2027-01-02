import re
from dataclasses import dataclass, field
from ipaddress import IPv6Address
from json import JSONDecodeError
from urllib.parse import SplitResult, urlsplit

import openai
from openai import AsyncOpenAI, DefaultAsyncHttpxClient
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

OFFICIAL_BASE_URL = "https://api.openai.com/v1"

_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

# Somente os caracteres da RFC 3986. Com eles e com a forma estrita do host, a URL
# tem uma única interpretação, aqui e no cliente HTTP.
_URL = re.compile(r"(?:[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=-]|%[0-9A-Fa-f]{2})+")
_LABEL = r"[A-Za-z0-9_](?:[A-Za-z0-9_-]*[A-Za-z0-9_])?"
_AUTHORITY = re.compile(
    rf"(?:{_LABEL}(?:\.{_LABEL})*\.?|\[[0-9A-Fa-f:.]+\])(?::[0-9]+)?"
)


@dataclass(frozen=True)
class OpenAIProviderConfig:
    api_key: str = field(repr=False)
    model: str
    # Fora do repr: o caminho de um gateway pode identificar uma conta.
    base_url: str = field(default=OFFICIAL_BASE_URL, repr=False)
    allow_insecure_base_url: bool = False

    def __post_init__(self) -> None:
        if not self.api_key.strip():
            raise ValueError("OpenAI api_key cannot be empty.")

        if not self.model.strip():
            raise ValueError("OpenAI model cannot be empty.")

        _validate_base_url(self.base_url, self.allow_insecure_base_url)


class OpenAIProvider(IAIProvider):
    """Adapter de `IAIProvider` para a API Chat Completions da OpenAI."""

    def __init__(
        self,
        config: OpenAIProviderConfig,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._model = config.model
        self._client = client or _create_client(config)
        self._owns_client = client is None

    async def aclose(self) -> None:
        """Encerra o cliente criado pelo provider.

        Um cliente recebido pertence a quem o forneceu e permanece aberto.
        """
        if self._owns_client:
            await self._client.close()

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


def _validate_base_url(url: str, allow_insecure: bool) -> None:
    """Recusa destinos inseguros ou ambíguos.

    As mensagens não incluem a URL, que pode conter credenciais.
    """
    parts = _split_url(url)

    if parts is None:
        raise ValueError("OpenAI base_url is malformed.")

    if parts.scheme not in ("https", "http"):
        raise ValueError("OpenAI base_url must be an HTTPS URL.")

    if "@" in parts.netloc:
        raise ValueError("OpenAI base_url cannot contain credentials.")

    # O SDK acrescenta o caminho da operação ao fim da URL.
    if "?" in url or "#" in url:
        raise ValueError("OpenAI base_url cannot contain a query or a fragment.")

    if not _has_valid_authority(parts):
        raise ValueError("OpenAI base_url has an invalid host or port.")

    if parts.scheme == "http" and not (
        allow_insecure and parts.hostname in _LOOPBACK_HOSTS
    ):
        raise ValueError(
            "OpenAI base_url must use HTTPS. HTTP is restricted to loopback hosts "
            "and requires explicit authorization."
        )


def _split_url(url: str) -> SplitResult | None:
    if not _URL.fullmatch(url):
        return None

    try:
        return urlsplit(url)
    except ValueError:
        return None


def _has_valid_authority(parts: SplitResult) -> bool:
    if not _AUTHORITY.fullmatch(parts.netloc):
        return False

    try:
        if parts.netloc.startswith("["):
            IPv6Address(parts.hostname or "")

        return parts.port != 0
    except ValueError:
        return False


def _create_client(config: OpenAIProviderConfig) -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=config.api_key,
        # Sempre explícita: sem ela, o SDK leria OPENAI_BASE_URL por conta própria.
        base_url=config.base_url,
        # Mantém o tempo máximo e os limites de conexão do SDK, que por padrão segue
        # redirecionamentos e reenvia o conteúdo da conversa ao novo destino.
        http_client=DefaultAsyncHttpxClient(
            follow_redirects=False,
            # Em HTTP, um proxy do ambiente receberia a credencial em texto claro,
            # fora do loopback. Em HTTPS, ele só encaminha a conexão cifrada.
            trust_env=urlsplit(config.base_url).scheme == "https",
        ),
    )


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
