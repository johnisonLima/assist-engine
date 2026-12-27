# Project Structure

Este documento apresenta a estrutura existente do repositório e diferencia os componentes implementados da documentação arquitetural e do planejamento futuro.

A estrutura física é evolutiva. A árvore abaixo é uma representação resumida da estrutura principal do repositório, não uma listagem completa de todos os arquivos e diretórios. Ela reflete o código e os testes presentes após a conclusão da Sprint 3 em 2026-12-25; componentes planejados não aparecem como se já estivessem implementados.

## Current Structure

```text
.
├── docs/
│   ├── adr/
│   ├── architecture/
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
    │   │   └── ai/
    │   │       ├── __init__.py
    │   │       └── openai_provider.py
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
    │       │   ├── decision_engine.py
    │       │   ├── executor.py
    │       │   └── orchestrator.py
    │       ├── domain/
    │       │   ├── __init__.py
    │       │   ├── context.py
    │       │   ├── message.py
    │       │   ├── request.py
    │       │   ├── response.py
    │       │   └── result.py
    │       └── pipeline/
    │           ├── __init__.py
    │           ├── context_builder.py
    │           ├── exceptions.py
    │           ├── logging.py
    │           ├── pipeline.py
    │           ├── pipeline_step.py
    │           └── response_builder.py
    └── tests/
        ├── infrastructure/
        │   └── ai/
        │       └── test_openai_provider.py
        ├── integration/
        │   └── test_ai_flow.py
        └── core/
            ├── test_core_isolation.py
            ├── ai/
            │   ├── test_ai_engine.py
            │   └── test_ai_provider.py
            ├── application/
            │   └── test_orchestrator.py
            ├── domain/
            │   ├── test_context.py
            │   ├── test_request.py
            │   └── test_result.py
            └── pipeline/
                ├── test_context_builder.py
                ├── test_pipeline.py
                ├── test_pipeline_integration.py
                ├── test_pipeline_logging.py
                ├── test_pipeline_step.py
                └── test_response_builder.py
```

## Implemented Components

The source code and tests are contained in `system/`.

### `system/src/core/domain/`

Contains the implemented domain models `Message`, `Request`, `Context`, `Response` and `Result`. `Context` is currently an immutable, empty execution context. `Result` is abstract and has four variants; it does not declare `data`, whose definition is still pending.

### `system/src/core/application/`

Contains the `Executor` and `IDecisionEngine` contracts and `Orchestrator`, whose asynchronous `process` coordinates the initial execution according to [ADR-024](../adr/ADR-024-async-core-execution.md) and [ADR-026](../adr/ADR-026-executor-selection-contract.md). There is no concrete Decision Engine.

### `system/src/core/ai/`

Contains the `IAIProvider` port with its request, response, enums and exceptions, and `AIEngine`, the asynchronous Executor that depends only on that port.

### `system/src/infrastructure/ai/`

Contains `OpenAIProvider`, the Adapter that implements `IAIProvider` with the official asynchronous OpenAI SDK, and its configuration. The Core does not import this package.

### `system/src/composition_root.py`

Reads the provider configuration, injects the Adapter into `AIEngine` and composes the `Orchestrator`, which receives an `IDecisionEngine` from the caller.

### `system/src/core/pipeline/`

Contains the initial Pipeline implementation and its support components:

* `Pipeline` executes an ordered sequence of `PipelineStep`, propagates the returned `Context`, and wraps step failures in `PipelineStepError`.
* `PipelineStep` is an implemented abstract contract. There is no concrete PipelineStep implementation in `system/src/`; the test suite supplies test steps.
* `ContextBuilder` creates an empty `Context`.
* `ResponseBuilder` builds a `Response` from `Result.content`.
* `exceptions.py` and `logging.py` provide Pipeline errors and logging.

The Orchestrator coordinates these components, as recorded in [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). The Pipeline does not depend on the Orchestrator.

### `system/tests/`

Contains pytest tests for the Core components, the OpenAI Adapter over a simulated HTTP transport, and the integrated flow with a stand-in Executor selector. One optional test calls the real OpenAI API.

### `system/pyproject.toml` and `system/src/main.py`

`pyproject.toml` configures the Python package, the OpenAI SDK dependency and the optional development dependencies used by the tests. `main.py` currently exits with a message, because the Orchestrator requires a Decision Engine that is not implemented.

## Architecture Documentation

The `docs/` tree contains architectural specifications, ADRs, project status, and Sprint records. These documents describe approved architecture and planned capabilities as well as the current implementation. Their presence does not indicate that every described component has source code in `system/src/`.

In particular, the architecture documents cover components and contracts not yet implemented, including Decision Engine, Rule Engine, Tool Engine and Tools, channel adapters, memory, Business Modules, and the Interaction Lifecycle. RAG is mentioned as a future capability; its integration and contract have not been approved.

## Current Flows

The current Core path is:

```text
Request → Orchestrator → Response
              ├── ContextBuilder → initial Context
              ├── Pipeline → ordered PipelineSteps → final Context
              ├── IDecisionEngine.select_executor(Request, Context) → ExecutorSelection (Executor + Context)
              ├── await ExecutorSelection.executor.execute(Request, ExecutorSelection.context) → Result
              └── ResponseBuilder → Response
```

When the selected Executor is `AIEngine`, it awaits `IAIProvider`, implemented by `OpenAIProvider`. Because no concrete Decision Engine exists, this path currently runs only in tests, with a stand-in selector.

## Planned Work

Future work is tracked in [the Sprint plan](../sprints/README.md). Sprints 1 through 3 are recorded as completed; Sprints 4 through 15 are planned. Planned components and capabilities are not included in the current source tree until they are implemented.

### Sprint 4 — proposta de organização, ainda não implementada

A implementação da Sprint 4 deverá validar esta organização contra o código no momento do trabalho. É uma orientação de planejamento, não uma descrição da árvore atual:

```text
system/src/core/domain/capability.py       # CapabilityKey e CapabilityIntent
system/src/core/domain/context.py          # Context e intenção opcional
system/src/core/application/decision_engine.py
                                            # seleção e ExecutorSelection
system/src/core/tools/contracts.py         # Tool, ToolResult, specs, policy e portas
system/src/core/tools/registry.py          # Registry e implementação em memória
system/src/core/tools/runner.py            # ToolRunner e ToolContractError
system/src/core/tools/invocation.py        # ToolInvocationPort Adapter
system/src/core/tools/capabilities.py      # recognizer, adapter, binding e catálogo
system/src/core/tools/flows.py             # fontes, steps, Flow, destinos e FlowRunner
system/src/core/tools/tool_engine.py       # implementação do Executor Tool Engine
system/src/composition_root.py             # composição explícita
system/src/infrastructure/tools/           # Tools concretas com I/O, se houver
```

`CapabilityKey` e `CapabilityIntent` ficam em contrato estável de domínio para que Context não dependa de implementações do subsistema de Tools. `core/domain` não importa Registry, Runner, Binding ou Flow. A Composition Root constrói o Registry antes de validar todas as referências `tool_id` presentes em ToolFlows e então compõe bindings, Runner, FlowRunner e Tool Engine. A implementação pode agrupar arquivos se isso reduzir fragmentação sem misturar responsabilidades.

This document should be updated when the repository structure changes, while keeping the current implementation distinct from architectural specifications and future plans.
