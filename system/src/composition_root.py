"""Composition Root: único ponto que conhece as implementações concretas."""

from collections.abc import AsyncIterator, Iterable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from application.chat_service import ChatService, IChatService
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import IAIProvider
from core.ai.knowledge_policy import KnowledgeMode, KnowledgePolicy
from core.application.ambiguous_intent_executor import AmbiguousIntentExecutor
from core.application.capability_recognizer import CapabilityRecognizer
from core.application.decision_engine import DecisionEngine, IDecisionEngine
from core.application.executor import Executor
from core.application.orchestrator import Orchestrator
from core.knowledge.knowledge_retriever import IKnowledgeRetriever
from core.memory.conversation_memory_recorder import ConversationMemoryRecorder
from core.memory.memory_provider import IMemoryProvider
from core.memory.memory_recorder import IMemoryRecorder
from core.memory.memory_retrieval_step import MemoryRetrievalStep
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.pipeline_step import PipelineStep
from core.pipeline.response_builder import ResponseBuilder
from core.tools.capabilities import (
    CapabilityBinding,
    ExecutionTarget,
    InMemoryCapabilityBindingCatalog,
    ToolTarget,
)
from core.tools.contracts import Tool, ToolInvocationPort
from core.tools.flows import ToolFlowRunner
from core.tools.invocation import ToolInvocationPortAdapter
from core.tools.registry import InMemoryToolRegistry, ToolRegistry
from core.tools.runner import ToolRunner
from core.tools.tool_engine import ToolEngine
from infrastructure.ai.openai_provider import (
    OFFICIAL_BASE_URL,
    OpenAIProvider,
    OpenAIProviderConfig,
)
from infrastructure.knowledge.in_memory_retriever import InMemoryKnowledgeRetriever
from infrastructure.knowledge.ingestion import (
    KnowledgeIngestionConfig,
    ingest_documents,
)
from infrastructure.knowledge.knowledge_index import KnowledgeIndex
from infrastructure.memory.sqlite_provider import SQLiteMemoryProvider
from infrastructure.tools.order_lookup_capability import (
    ORDER_LOOKUP,
    OrderLookupParameterAdapter,
    OrderLookupResultConverter,
)
from infrastructure.tools.order_lookup_tool import OrderLookupTool
from modules.orders.order_repository import IOrderRepository


_MEMORY_VARIABLES = ("MEMORY_DATABASE_PATH", "MEMORY_HISTORY_LIMIT")
_KNOWLEDGE_VARIABLES = (
    "KNOWLEDGE_ROOT",
    "KNOWLEDGE_CHUNK_SIZE",
    "KNOWLEDGE_CHUNK_OVERLAP",
    "KNOWLEDGE_MODE",
    "KNOWLEDGE_RETRIEVAL_LIMIT",
    "KNOWLEDGE_MAX_CONTENT_LENGTH",
    "KNOWLEDGE_MAX_SOURCES_LENGTH",
)


@dataclass(frozen=True)
class ToolSubsystem:
    """Entradas do subsistema de Tools, sobre um único ToolRunner."""

    tool_engine: ToolEngine
    invocation_port: ToolInvocationPort


@dataclass(frozen=True)
class OrderLookup:
    """Tool de consulta de pedido e o Binding que a torna uma capacidade."""

    tool: Tool
    binding: CapabilityBinding


@dataclass(frozen=True)
class ConversationMemory:
    """Provider único da memória conversacional e o limite de recuperação."""

    provider: IMemoryProvider
    history_limit: int


@dataclass(frozen=True)
class KnowledgeSubsystem:
    """Retriever sobre a base já indexada e a política do seu uso."""

    retriever: IKnowledgeRetriever
    policy: KnowledgePolicy


@dataclass(frozen=True)
class Application:
    """Fluxo principal e a porta de Tools destinada aos Business Modules."""

    orchestrator: Orchestrator
    tool_invocation_port: ToolInvocationPort


def load_openai_config(environ: Mapping[str, str]) -> OpenAIProviderConfig:
    """Lê a configuração da OpenAI, recusando um destino inseguro.

    Sem `OPENAI_BASE_URL`, ou com ela em branco, o destino é o endpoint oficial.
    """
    base_url = environ.get("OPENAI_BASE_URL", "")

    return OpenAIProviderConfig(
        api_key=_require(environ, "OPENAI_API_KEY"),
        model=_require(environ, "OPENAI_MODEL"),
        # Sem remover espaços: uma URL com espaços é recusada, e não corrigida.
        base_url=base_url if base_url.strip() else OFFICIAL_BASE_URL,
        allow_insecure_base_url=environ.get("OPENAI_ALLOW_INSECURE_BASE_URL") == "1",
    )


def compose_ai_engine(
    config: OpenAIProviderConfig, knowledge: KnowledgeSubsystem | None = None
) -> AIEngine:
    """Compõe o AI Engine a ser disponibilizado ao mecanismo de seleção.

    Sem `knowledge`, a recuperação documental fica desabilitada.
    """
    return _build_ai_engine(OpenAIProvider(config), knowledge)


def _build_ai_engine(
    provider: IAIProvider, knowledge: KnowledgeSubsystem | None
) -> AIEngine:
    if knowledge is None:
        return AIEngine(provider=provider)

    return AIEngine(
        provider=provider,
        knowledge_retriever=knowledge.retriever,
        knowledge_policy=knowledge.policy,
    )


def compose_knowledge(environ: Mapping[str, str]) -> KnowledgeSubsystem:
    """Lê, divide e indexa a base documental configurada (ADRs 029 e 030).

    Toda a configuração é validada antes do acesso aos documentos. Configuração ou
    documento inválido interrompe a composição.
    """
    ingestion = KnowledgeIngestionConfig(
        root=Path(_require(environ, "KNOWLEDGE_ROOT")),
        chunk_size=_require_integer(environ, "KNOWLEDGE_CHUNK_SIZE", minimum=1),
        overlap=_require_integer(environ, "KNOWLEDGE_CHUNK_OVERLAP", minimum=0),
    )
    policy = KnowledgePolicy(
        mode=_require_knowledge_mode(environ),
        limit=_require_integer(environ, "KNOWLEDGE_RETRIEVAL_LIMIT", minimum=1),
        max_content_length=_require_integer(
            environ, "KNOWLEDGE_MAX_CONTENT_LENGTH", minimum=1
        ),
        max_sources_length=_require_integer(
            environ, "KNOWLEDGE_MAX_SOURCES_LENGTH", minimum=1
        ),
    )

    # Um trecho maior que o orçamento nunca poderia ser recuperado.
    if ingestion.chunk_size > policy.max_content_length:
        raise ValueError(
            "Environment variable KNOWLEDGE_CHUNK_SIZE cannot exceed "
            "KNOWLEDGE_MAX_CONTENT_LENGTH."
        )

    index = KnowledgeIndex(ingest_documents(ingestion))

    return KnowledgeSubsystem(
        retriever=InMemoryKnowledgeRetriever(index), policy=policy
    )


def compose_sqlite_memory(environ: Mapping[str, str]) -> ConversationMemory:
    """Compõe a memória persistida em SQLite a partir da configuração."""
    database_path = _require(environ, "MEMORY_DATABASE_PATH")
    history_limit = _require(environ, "MEMORY_HISTORY_LIMIT")

    # `isdecimal` também recusa sinais; zero é o único valor inválido restante.
    if not history_limit.isdecimal() or int(history_limit) < 1:
        raise ValueError(
            "Environment variable MEMORY_HISTORY_LIMIT must be a positive integer."
        )

    return ConversationMemory(
        provider=SQLiteMemoryProvider(database_path),
        history_limit=int(history_limit),
    )


def compose_orchestrator(
    decision_engine: IDecisionEngine, memory: ConversationMemory | None = None
) -> Orchestrator:
    """Compõe o Orchestrator com o mecanismo de seleção recebido por contrato.

    Sem `memory`, a memória conversacional fica desabilitada.
    """
    steps: list[PipelineStep] = []
    memory_recorder: IMemoryRecorder | None = None

    if memory is not None:
        steps.append(MemoryRetrievalStep(memory.provider, memory.history_limit))
        memory_recorder = ConversationMemoryRecorder(memory.provider)

    return Orchestrator(
        context_builder=ContextBuilder(),
        pipeline=Pipeline(steps),
        decision_engine=decision_engine,
        response_builder=ResponseBuilder(),
        memory_recorder=memory_recorder,
    )


def compose_order_lookup(repository: IOrderRepository) -> OrderLookup:
    """Compõe a consulta de pedido sobre o Provider recebido (ADR-034).

    A Tool e o Binding são destinados a `compose_application`. O Provider é
    escolhido por quem compõe e não depende da memória conversacional.
    """
    if not isinstance(repository, IOrderRepository):
        raise TypeError("Order lookup repository must be an IOrderRepository.")

    tool = OrderLookupTool(repository)

    return OrderLookup(
        tool=tool,
        binding=CapabilityBinding(
            capability_key=ORDER_LOOKUP,
            execution_target=ToolTarget(tool.tool_id),
            parameter_adapter=OrderLookupParameterAdapter(),
            result_converter=OrderLookupResultConverter(),
        ),
    )


def compose_tools(
    tools: Iterable[Tool], bindings: Iterable[CapabilityBinding]
) -> ToolSubsystem:
    """Compõe o subsistema de Tools, recusando configurações inválidas.

    Levanta erro para Tools inválidas ou duplicadas, chaves de capacidade
    duplicadas e destinos que referenciam Tools não registradas (ADR-010).
    """
    registry = InMemoryToolRegistry()

    for tool in tools:
        registry.register(tool)

    bindings = tuple(bindings)
    catalog = InMemoryCapabilityBindingCatalog(bindings)

    for binding in bindings:
        _require_registered_tools(binding, registry)

    # Instância única: validação e retry são os mesmos em todos os caminhos.
    runner = ToolRunner(registry)

    return ToolSubsystem(
        tool_engine=ToolEngine(
            bindings=catalog, runner=runner, flow_runner=ToolFlowRunner(runner)
        ),
        invocation_port=ToolInvocationPortAdapter(runner),
    )


def compose_application(
    *,
    fallback_executor: Executor,
    tools: Iterable[Tool] = (),
    bindings: Iterable[CapabilityBinding] = (),
    recognizers: Iterable[CapabilityRecognizer[object]] = (),
    memory: ConversationMemory | None = None,
) -> Application:
    """Compõe o fluxo principal, da seleção do Executor à Response.

    `fallback_executor` atende às solicitações sem intenção reconhecida; o AI
    Engine é o último recurso previsto pela ADR-009. Sem `memory`, a memória
    conversacional fica desabilitada.
    """
    subsystem = compose_tools(tools, bindings)
    decision_engine = DecisionEngine(
        recognizers=recognizers,
        capability_executor=subsystem.tool_engine,
        ambiguous_intent_executor=AmbiguousIntentExecutor(),
        fallback_executor=fallback_executor,
    )

    return Application(
        orchestrator=compose_orchestrator(decision_engine, memory),
        tool_invocation_port=subsystem.invocation_port,
    )


@asynccontextmanager
async def open_chat_service(environ: Mapping[str, str]) -> AsyncIterator[IChatService]:
    """Compõe o serviço de chat de produção e encerra seus recursos (ADR-035).

    A OpenAI é obrigatória. Memória e Knowledge ficam desabilitados quando nenhuma
    de suas variáveis está preenchida; uma configuração parcial é recusada.
    """
    # O que pode falhar sem recurso aberto vem antes da criação do provider.
    openai_config = load_openai_config(environ)
    memory = (
        compose_sqlite_memory(environ)
        if _is_configured(environ, _MEMORY_VARIABLES)
        else None
    )
    knowledge = (
        compose_knowledge(environ)
        if _is_configured(environ, _KNOWLEDGE_VARIABLES)
        else None
    )

    provider = OpenAIProvider(openai_config)

    try:
        application = compose_application(
            fallback_executor=_build_ai_engine(provider, knowledge), memory=memory
        )
        yield ChatService(application.orchestrator)
    finally:
        await provider.aclose()


def _is_configured(environ: Mapping[str, str], names: Iterable[str]) -> bool:
    return any(environ.get(name, "").strip() for name in names)


def _require_registered_tools(
    binding: CapabilityBinding, registry: ToolRegistry
) -> None:
    for tool_id in _referenced_tool_ids(binding.execution_target):
        if registry.get(tool_id) is None:
            raise ValueError(
                f"Capability {binding.capability_key!r} references "
                f"unregistered Tool {tool_id!r}."
            )


def _referenced_tool_ids(target: ExecutionTarget) -> tuple[str, ...]:
    if isinstance(target, ToolTarget):
        return (target.tool_id,)

    return tuple(step.tool_id for step in target.flow.steps)


def _require(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "").strip()

    if not value:
        raise ValueError(f"Environment variable {name} is required.")

    return value


def _require_integer(environ: Mapping[str, str], name: str, minimum: int) -> int:
    value = _require(environ, name)

    # `isdecimal` também recusa sinais.
    if not value.isdecimal() or int(value) < minimum:
        raise ValueError(
            f"Environment variable {name} must be an integer of at least {minimum}."
        )

    return int(value)


def _require_knowledge_mode(environ: Mapping[str, str]) -> KnowledgeMode:
    mode = KnowledgeMode.__members__.get(_require(environ, "KNOWLEDGE_MODE"))

    if mode is None:
        raise ValueError(
            "Environment variable KNOWLEDGE_MODE must be one of: "
            f"{', '.join(KnowledgeMode.__members__)}."
        )

    return mode
