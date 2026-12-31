from dataclasses import dataclass
from enum import Enum


class KnowledgeMode(Enum):
    """Comportamento quando a recuperação não retorna evidências (ADR-031)."""

    STRICT_GROUNDED = "strict_grounded"
    CONVERSATIONAL_WITH_NOTICE = "conversational_with_notice"


@dataclass(frozen=True)
class KnowledgePolicy:
    """Modo e limites do uso de Knowledge pelo AI Engine (ADR-029).

    `limit` e `max_content_length` são repassados ao Retriever.
    `max_sources_length` é o máximo de caracteres dos itens da seção de fontes.
    """

    mode: KnowledgeMode
    limit: int
    max_content_length: int
    max_sources_length: int

    def __post_init__(self) -> None:
        if not isinstance(self.mode, KnowledgeMode):
            raise TypeError("KnowledgePolicy mode must be a KnowledgeMode.")

        for name in ("limit", "max_content_length", "max_sources_length"):
            value = getattr(self, name)

            # bool é subclasse de int, mas não representa uma quantidade.
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"KnowledgePolicy {name} must be an integer.")

            if value < 1:
                raise ValueError(f"KnowledgePolicy {name} must be at least 1.")
