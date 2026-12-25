from dataclasses import dataclass

from core.domain.message import Message


@dataclass(frozen=True)
class Request:
    """Solicitação preparada pela Application Layer para o Core.

    `interaction_id` é opaco ao Core e está presente somente quando houver uma
    interação previamente validada pela Application Layer.
    """

    message: Message
    interaction_id: str | None = None

    def __post_init__(self) -> None:
        if self.interaction_id is not None and not self.interaction_id.strip():
            raise ValueError("Request interaction_id cannot be empty.")
