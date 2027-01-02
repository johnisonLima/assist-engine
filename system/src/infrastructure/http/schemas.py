"""Contratos JSON da API HTTP (ADR-035)."""

from enum import Enum
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, computed_field
from pydantic_core import PydanticCustomError

from core.domain.response import Response


# Em caracteres Unicode. Cerca de quatro páginas de texto: comporta uma pergunta com
# contexto colado e limita o custo de cada turno, que volta a ser enviado ao modelo
# como histórico. Mesmo com todos os caracteres escapados, o corpo fica abaixo de
# 100 KB.
MAX_MESSAGE_LENGTH = 8_000

# Comporta UUID (36) e SHA-256 em hexadecimal (64) com prefixo. O valor faz parte da
# chave primária da memória e se repete em cada entrada.
MAX_CONVERSATION_ID_LENGTH = 128


def _require_utf8(text: str) -> str:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        # A exceção original carrega o texto completo e não pode ser encadeada.
        pass
    else:
        return text

    raise PydanticCustomError("invalid_unicode", "Text must be valid Unicode.")


def _require_not_blank(text: str) -> str:
    # Somente verifica: o valor segue sem nenhuma alteração.
    if not text.strip():
        raise PydanticCustomError("blank_text", "Text cannot be blank.")

    return text


_Utf8Text = Annotated[str, AfterValidator(_require_utf8)]
_RequiredText = Annotated[_Utf8Text, AfterValidator(_require_not_blank)]


class _Schema(BaseModel):
    """Recusa campos extras e conversões de tipo; omite valores em erros."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


class ChatRequest(_Schema):
    """Entrada do chat. `conversation_id` ausente ou nulo dispensa a memória."""

    # Fora do repr, para que o conteúdo não chegue a logs.
    message: _RequiredText = Field(max_length=MAX_MESSAGE_LENGTH, repr=False)
    conversation_id: _RequiredText | None = Field(
        default=None, max_length=MAX_CONVERSATION_ID_LENGTH, repr=False
    )


class ChatResponse(_Schema):
    """Saída do chat, sem a classificação do resultado (ADR-023)."""

    id: UUID
    content: _Utf8Text = Field(repr=False)

    @classmethod
    def from_response(cls, response: Response) -> "ChatResponse":
        return cls(id=response.id, content=response.content)


class ErrorCode(Enum):
    """Códigos públicos e estáveis: um valor publicado não muda de significado."""

    INVALID_REQUEST = "invalid_request"
    MALFORMED_BODY = "malformed_body"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    PROCESSING_TIMEOUT = "processing_timeout"
    INTERNAL_ERROR = "internal_error"


_ERROR_MESSAGES = {
    ErrorCode.INVALID_REQUEST: "A solicitação é inválida.",
    ErrorCode.MALFORMED_BODY: "O corpo da solicitação não é um JSON válido em UTF-8.",
    ErrorCode.PAYLOAD_TOO_LARGE: "O corpo da solicitação excede o tamanho permitido.",
    ErrorCode.NOT_FOUND: "O recurso solicitado não existe.",
    ErrorCode.METHOD_NOT_ALLOWED: "O método não é permitido para este recurso.",
    ErrorCode.PROCESSING_TIMEOUT: "O processamento excedeu o tempo máximo.",
    ErrorCode.INTERNAL_ERROR: "Não foi possível processar a solicitação.",
}


class ErrorDetail(_Schema):
    """A mensagem deriva do código: não há como incluir detalhes do erro."""

    code: ErrorCode

    @computed_field
    @property
    def message(self) -> str:
        return _ERROR_MESSAGES[self.code]


class ErrorResponse(_Schema):
    """Envelope de todos os erros HTTP."""

    error: ErrorDetail

    @classmethod
    def from_code(cls, code: ErrorCode) -> "ErrorResponse":
        return cls(error=ErrorDetail(code=code))
