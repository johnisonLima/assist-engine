"""Composition Root: único ponto que conhece as implementações concretas."""

from collections.abc import Mapping

from core.ai.ai_engine import AIEngine
from core.application.decision_engine import IDecisionEngine
from core.application.orchestrator import Orchestrator
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.response_builder import ResponseBuilder
from infrastructure.ai.openai_provider import OpenAIProvider, OpenAIProviderConfig


def load_openai_config(environ: Mapping[str, str]) -> OpenAIProviderConfig:
    return OpenAIProviderConfig(
        api_key=_require(environ, "OPENAI_API_KEY"),
        model=_require(environ, "OPENAI_MODEL"),
    )


def compose_ai_engine(config: OpenAIProviderConfig) -> AIEngine:
    """Compõe o AI Engine a ser disponibilizado ao mecanismo de seleção."""
    return AIEngine(provider=OpenAIProvider(config))


def compose_orchestrator(decision_engine: IDecisionEngine) -> Orchestrator:
    """Compõe o Orchestrator.

    O mecanismo de seleção é recebido por contrato, pois o Decision Engine
    concreto ainda não está implementado (ADR-026).
    """
    return Orchestrator(
        context_builder=ContextBuilder(),
        pipeline=Pipeline([]),
        decision_engine=decision_engine,
        response_builder=ResponseBuilder(),
    )


def _require(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "").strip()

    if not value:
        raise ValueError(f"Environment variable {name} is required.")

    return value
