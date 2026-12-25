from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum


class AIProviderMessageRole(Enum):
    USER = "user"
    ASSISTANT = "assistant"


class AIProviderFinishReason(Enum):
    COMPLETED = "completed"
    OUTPUT_LIMIT_REACHED = "output_limit_reached"
    CONTENT_FILTERED = "content_filtered"
    OTHER = "other"


@dataclass(frozen=True)
class AIProviderMessage:
    role: AIProviderMessageRole
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, AIProviderMessageRole):
            raise TypeError("AIProviderMessage role must be an AIProviderMessageRole.")

        if not isinstance(self.content, str):
            raise TypeError("AIProviderMessage content must be text.")

        if not self.content.strip():
            raise ValueError("AIProviderMessage content cannot be empty.")


@dataclass(frozen=True)
class AIProviderRequest:
    messages: tuple[AIProviderMessage, ...]

    def __post_init__(self) -> None:
        # Uma lista recebida não pode permitir mutação posterior do contrato.
        object.__setattr__(self, "messages", tuple(self.messages))

        if not self.messages:
            raise ValueError("AIProviderRequest messages cannot be empty.")

        if not all(isinstance(item, AIProviderMessage) for item in self.messages):
            raise TypeError("AIProviderRequest messages must be AIProviderMessage.")


@dataclass(frozen=True)
class AIProviderResponse:
    content: str | None
    finish_reason: AIProviderFinishReason

    def __post_init__(self) -> None:
        if self.content is not None and not isinstance(self.content, str):
            raise TypeError("AIProviderResponse content must be text or None.")

        if not isinstance(self.finish_reason, AIProviderFinishReason):
            raise TypeError(
                "AIProviderResponse finish_reason must be an AIProviderFinishReason."
            )


class IAIProvider(ABC):
    """Porta do Core para geração textual por um provider de IA (ADR-021)."""

    @abstractmethod
    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        ...
