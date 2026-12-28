from dataclasses import dataclass, field

from core.domain.capability import CapabilityIntent


@dataclass(frozen=True)
class Context:
    """Contexto imutável de uma execução (ADR-012)."""

    # Somente nomeado: preserva subclasses que declaram campos obrigatórios.
    capability_intent: CapabilityIntent[object] | None = field(
        default=None, kw_only=True
    )
