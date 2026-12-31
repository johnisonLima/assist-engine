# Project Structure

Este documento apresenta a estrutura existente do repositório e diferencia os componentes implementados da documentação arquitetural e do planejamento futuro.

A estrutura física é evolutiva. A árvore abaixo é uma representação resumida da estrutura principal do repositório, não uma listagem completa de todos os arquivos e diretórios. Ela reflete o código e os testes presentes em 2026-12-31, com a Sprint 5 concluída e as Partes 1 e 2 da Sprint 6 implementadas; componentes planejados não aparecem como se já estivessem implementados.

## Current Structure

```text
.
├── docs/
│   ├── adr/
│   ├── architecture/
│   ├── implementation/
│   ├── project-status.md
│   └── sprints/
└── system/
    ├── pyproject.toml
    ├── src/
    │   ├── __init__.py
    │   ├── composition_root.py
    │   ├── main.py
    │   ├── infrastructure/
    │   │   ├── __init__.py
    │   │   ├── ai/
    │   │   │   ├── __init__.py
    │   │   │   └── openai_provider.py
    │   │   ├── knowledge/
    │   │   │   ├── __init__.py
    │   │   │   ├── chunking.py
    │   │   │   ├── document_loader.py
    │   │   │   ├── exceptions.py
    │   │   │   └── ingestion.py
    │   │   └── memory/
    │   │       ├── __init__.py
    │   │       ├── in_memory_provider.py
    │   │       ├── sqlite_provider.py
    │   │       └── validation.py
    │   └── core/
    │       ├── __init__.py
    │       ├── ai/
    │       │   ├── __init__.py
    │       │   ├── ai_engine.py
    │       │   ├── ai_provider.py
    │       │   ├── exceptions.py
    │       │   └── logging.py
    │       ├── application/
    │       │   ├── __init__.py
    │       │   ├── ambiguous_intent_executor.py
    │       │   ├── capability_recognizer.py
    │       │   ├── decision_engine.py
    │       │   ├── executor.py
    │       │   └── orchestrator.py
    │       ├── domain/
    │       │   ├── __init__.py
    │       │   ├── capability.py
    │       │   ├── context.py
    │       │   ├── conversation.py
    │       │   ├── memory_entry.py
    │       │   ├── message.py
    │       │   ├── request.py
    │       │   ├── response.py
    │       │   └── result.py
    │       ├── knowledge/
    │       │   ├── __init__.py
    │       │   ├── exceptions.py
    │       │   └── knowledge_retriever.py
    │       ├── memory/
    │       │   ├── __init__.py
    │       │   ├── conversation_memory_recorder.py
    │       │   ├── exceptions.py
    │       │   ├── logging.py
    │       │   ├── memory_provider.py
    │       │   ├── memory_recorder.py
    │       │   └── memory_retrieval_step.py
    │       ├── pipeline/
    │       │   ├── __init__.py
    │       │   ├── context_builder.py
    │       │   ├── exceptions.py
    │       │   ├── logging.py
    │       │   ├── pipeline.py
    │       │   ├── pipeline_step.py
    │       │   └── response_builder.py
    │       └── tools/
    │           ├── __init__.py
    │           ├── capabilities.py
    │           ├── contracts.py
    │           ├── flows.py
    │           ├── invocation.py
    │           ├── metadata.py
    │           ├── registry.py
    │           ├── runner.py
    │           └── tool_engine.py
    └── tests/
        ├── infrastructure/
        │   ├── ai/
        │   │   └── test_openai_provider.py
        │   ├── knowledge/
        │   │   ├── test_chunking.py
        │   │   ├── test_document_loader.py
        │   │   └── test_ingestion.py
        │   └── memory/
        │       ├── test_in_memory_provider.py
        │       ├── test_memory_providers.py
        │       └── test_sqlite_provider.py
        ├── integration/
        │   ├── test_ai_flow.py
        │   ├── test_conversation_flow.py
        │   ├── test_memory_flow.py
        │   └── test_tool_flow.py
        └── core/
            ├── test_core_isolation.py
            ├── ai/
            │   ├── test_ai_engine.py
            │   └── test_ai_provider.py
            ├── application/
            │   ├── test_decision_engine.py
            │   └── test_orchestrator.py
            ├── domain/
            │   ├── test_capability.py
            │   ├── test_context.py
            │   ├── test_conversation.py
            │   ├── test_memory_entry.py
            │   ├── test_request.py
            │   └── test_result.py
            ├── knowledge/
            │   └── test_knowledge_retriever.py
            ├── memory/
            │   ├── test_conversation_memory_recorder.py
            │   ├── test_memory_provider.py
            │   └── test_memory_retrieval_step.py
            ├── pipeline/
            │   ├── test_context_builder.py
            │   ├── test_pipeline.py
            │   ├── test_pipeline_async.py
            │   ├── test_pipeline_integration.py
            │   ├── test_pipeline_logging.py
            │   ├── test_pipeline_step.py
            │   └── test_response_builder.py
            └── tools/
                ├── test_capabilities.py
                ├── test_contracts.py
                ├── test_flows.py
                ├── test_invocation.py
                ├── test_registry.py
                ├── test_runner.py
                └── test_tool_engine.py
```

## Implemented Components

The source code and tests are contained in `system/`.

### `system/src/core/domain/`

Contains the implemented domain models `Message`, `Request`, `Context`, `Response`, `Result`, `ConversationId` and `MemoryEntry`. `Context` is an immutable execution context with an optional `CapabilityIntent`, defined with `CapabilityKey` in `capability.py`, and optional conversation identity and memory entries, filled by `ContextBuilder` and `MemoryRetrievalStep`. `Result` is abstract and has four variants; it does not declare `data`, whose definition is still pending.

### `system/src/core/application/`

Contains the `Executor`, `CapabilityRecognizer` and `IDecisionEngine` contracts, `ExecutorSelection`, `DecisionEngine`, `AmbiguousIntentExecutor` and `Orchestrator`, whose asynchronous `process` coordinates the initial execution according to [ADR-024](../adr/ADR-024-async-core-execution.md) and [ADR-026](../adr/ADR-026-executor-selection-contract.md). `CapabilityRecognizer` lives here so that the Decision Engine does not load the Tools subsystem.

### `system/src/core/tools/`

Contains the Tools subsystem:

* `contracts.py` defines `Tool`, `ToolResult`, `ParameterSpec`, `RetryPolicy` and `ToolInvocationPort`.
* `metadata.py` validates the metadata declared by a Tool and defines `ToolContractError`. It is shared by the Registry and the Runner without an import cycle.
* `registry.py` and `runner.py` locate Tools and provide the single mechanism for validation, execution and retry.
* `invocation.py` implements `ToolInvocationPort` by delegating to the Runner.
* `flows.py` defines the linear ToolFlow and `ToolFlowRunner`.
* `capabilities.py` defines execution targets, `ParameterAdapter`, `ToolResultConverter`, `CapabilityBinding` and its catalog.
* `tool_engine.py` implements `ToolEngine`, the asynchronous Executor that runs the capability identified by the intent.

There are no concrete Tools in `system/src/`; the test suite supplies its own.

### `system/src/core/ai/`

Contains the `IAIProvider` port with its request, response, enums and exceptions, and `AIEngine`, the asynchronous Executor that depends only on that port and sends the history carried by `Context`, followed by the current message.

### `system/src/core/knowledge/`

Contains the read-only asynchronous `IKnowledgeRetriever` port, its immutable models `KnowledgeEvidence`, `KnowledgeRetrievalRequest` and `KnowledgeRetrievalResult`, and `KnowledgeRetrievalError`, according to [ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md). The package does not import any other Core layer. There is no concrete Retriever, and no component consumes the port yet.

### `system/src/core/memory/`

Contains the asynchronous `IMemoryProvider` and `IMemoryRecorder` ports, `MemoryProviderError`, `MemoryRetrievalStep`, the PipelineStep that adds the recent history to `Context`, and `ConversationMemoryRecorder`, which stores each turn through the provider, according to [ADR-027](../adr/ADR-027-conversational-memory.md).

### `system/src/infrastructure/ai/`

Contains `OpenAIProvider`, the Adapter that implements `IAIProvider` with the official asynchronous OpenAI SDK, and its configuration. The Core does not import this package.

### `system/src/infrastructure/knowledge/`

Contains the ingestion of local TXT and Markdown documents, according to [ADR-030](../adr/ADR-030-knowledge-index-lifecycle.md). It depends only on the standard library and on `core/knowledge/`, and nothing consumes it yet:

* `document_loader.py` reads and normalizes every document below the configured root without following symbolic links. It is supported only on Linux and refuses other systems.
* `chunking.py` splits text deterministically, with limited size and overlap.
* `ingestion.py` defines `KnowledgeIngestionConfig` and `ingest_documents`, which returns `KnowledgeEvidence` items.
* `exceptions.py` defines `KnowledgeIngestionError`.

### `system/src/infrastructure/memory/`

Contains `InMemoryMemoryProvider` and `SQLiteMemoryProvider`, the Adapters that implement `IMemoryProvider`, and their shared argument validation. The SQLite Adapter uses `aiosqlite` and opens one connection per operation. Its known limitations, including write contention and unencrypted storage, are listed in the [Sprint 5 record](../sprints/sprint-05-memory-provider.md#pendências-técnicas-e-limitações-identificadas).

### `system/src/composition_root.py`

Reads the provider configuration and injects the Adapter into `AIEngine`. `compose_tools` composes the Tools subsystem over a single `ToolRunner` and rejects duplicated Tools or capabilities and targets that reference unregistered Tools. `compose_application` connects that subsystem, the recognizers and a fallback Executor to the Decision Engine and the `Orchestrator`. `compose_sqlite_memory` reads the database path and the history limit; when memory is supplied, the Pipeline includes `MemoryRetrievalStep` and the `Orchestrator` receives `ConversationMemoryRecorder`, both over the same provider; otherwise the Pipeline has no steps and nothing is recorded.

### `system/src/core/pipeline/`

Contains the initial Pipeline implementation and its support components:

* `Pipeline` executes an ordered sequence of `PipelineStep`, propagates the returned `Context`, and wraps step failures in `PipelineStepError`.
* `PipelineStep` is an implemented abstract contract. The only concrete implementation in `system/src/` is `MemoryRetrievalStep`; the test suite supplies test steps.
* `ContextBuilder` creates the initial `Context` with the optional `ConversationId` it receives.
* `ResponseBuilder` builds a `Response` from `Result.content`.
* `exceptions.py` and `logging.py` provide Pipeline errors and logging.

The Orchestrator coordinates these components, as recorded in [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). The Pipeline does not depend on the Orchestrator.

### `system/tests/`

Contains pytest tests for the Core components, the OpenAI Adapter over a simulated HTTP transport, the document ingestion and chunking, the Memory Providers under a shared behavior suite, the integrated AI flow with a stand-in Executor selector, the integrated memory retrieval and recording flow, the complete conversation flow with `AIEngine` over a simulated AI Provider, and the integrated Tools flow with the real Decision Engine. One optional test calls the real OpenAI API.

### `system/pyproject.toml` and `system/src/main.py`

`pyproject.toml` configures the Python package, the OpenAI SDK and `aiosqlite` dependencies and the optional development dependencies used by the tests. `main.py` currently exits with a message, because no input channel is implemented.

## Architecture Documentation

The `docs/` tree contains architectural specifications, ADRs, project status, and Sprint records. These documents describe approved architecture and planned capabilities as well as the current implementation. Their presence does not indicate that every described component has source code in `system/src/`.

In particular, the architecture documents cover components and contracts not yet implemented, including Rule Engine, concrete Tools, channel adapters, Business Modules, and the Interaction Lifecycle. For RAG, only the Knowledge contracts, the provider SYSTEM role and the document ingestion are implemented; index, search and the `AIEngine` integration are approved in ADRs 029 to 033 but not implemented.

## Current Flows

The current Core path is:

```text
Request → Orchestrator → Response
              ├── ContextBuilder → initial Context
              ├── Pipeline → ordered PipelineSteps → final Context
              ├── IDecisionEngine.select_executor(Request, Context) → ExecutorSelection (Executor + Context)
              ├── await ExecutorSelection.executor.execute(Request, ExecutorSelection.context) → Result
              ├── ResponseBuilder → Response
              └── await IMemoryRecorder.record(ConversationId, Request, Result), when memory and identity are present
```

When the selected Executor is `AIEngine`, it awaits `IAIProvider`, implemented by `OpenAIProvider`. When it is `ToolEngine`, it runs a Tool or a ToolFlow through the shared `ToolRunner`. Because no input channel exists, these paths currently run only in tests.

## Planned Work

Future work is tracked in [the Sprint plan](../sprints/README.md). Sprints 1 through 5 are recorded as completed; Sprint 6 is in progress, with Parts 1 and 2 completed, the architectural decisions of Part 3 recorded and its implementation not started; Sprints 7 through 15 are planned. Planned components and capabilities are not included in the current source tree until they are implemented.

This document should be updated when the repository structure changes, while keeping the current implementation distinct from architectural specifications and future plans.
