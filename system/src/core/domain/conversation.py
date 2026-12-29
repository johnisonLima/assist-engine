from dataclasses import dataclass


@dataclass(frozen=True)
class ConversationId:
    """Identidade opaca de uma conversa, fornecida externamente (ADR-027)."""

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise TypeError("ConversationId value must be text.")

        if not self.value.strip():
            raise ValueError("ConversationId value cannot be empty.")
