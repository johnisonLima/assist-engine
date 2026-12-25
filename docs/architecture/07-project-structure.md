# Project Structure

Este documento apresenta a estrutura existente do repositório e diferencia os componentes implementados da documentação arquitetural e do planejamento futuro.

A estrutura física é evolutiva. A árvore abaixo é uma representação resumida da estrutura principal do repositório, não uma listagem completa de todos os arquivos e diretórios. Ela reflete o código e os testes presentes após a evolução da Sprint 2 em 2026-12-25; componentes planejados não aparecem como se já estivessem implementados.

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
    │   ├── main.py
    │   └── core/
    │       ├── __init__.py
    │       ├── application/
    │       │   ├── __init__.py
    │       │   └── orchestrator.py
    │       ├── domain/
    │       │   ├── __init__.py
    │       │   ├── context.py
    │       │   ├── message.py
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
        └── core/
            ├── application/
            │   └── test_orchestrator.py
            ├── domain/
            │   ├── test_context.py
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

Contains the implemented domain models `Message`, `Context`, `Response` and `Result`. `Context` is currently an immutable, empty execution context. `Result` is abstract and has four variants; it does not declare `data`, whose definition is still pending.

### `system/src/core/application/`

Contains `Orchestrator`, which currently receives a `Message`, coordinates the injected `ContextBuilder` and `Pipeline`, and returns a provisional confirmation `Response` synchronously. The approved architecture now requires asynchronous coordination to await Executor, according to [ADR-024](../adr/ADR-024-async-core-execution.md); that contract evolution is not yet implemented. The Orchestrator does not yet coordinate the Decision Engine, Executor or `ResponseBuilder`.

### `system/src/core/pipeline/`

Contains the initial Pipeline implementation and its support components:

* `Pipeline` executes an ordered sequence of `PipelineStep`, propagates the returned `Context`, and wraps step failures in `PipelineStepError`.
* `PipelineStep` is an implemented abstract contract. There is no concrete PipelineStep implementation in `system/src/`; the test suite supplies test steps.
* `ContextBuilder` creates an empty `Context`.
* `ResponseBuilder` builds a `Response` from `Result.content`. It is not yet used by the Orchestrator, because no Executor produces a `Result`.
* `exceptions.py` and `logging.py` provide Pipeline errors and logging.

The Orchestrator coordinates ContextBuilder and Pipeline, as recorded in [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). The Pipeline does not depend on the Orchestrator.

### `system/tests/`

Contains pytest tests for the Orchestrator, `Context`, `Result`, `ContextBuilder`, `ResponseBuilder`, and Pipeline behavior, logging and integration, using test steps.

### `system/pyproject.toml` and `system/src/main.py`

`pyproject.toml` configures the Python package and the optional pytest development dependency. `main.py` is a demonstrative entry point that composes and invokes the Orchestrator.

## Architecture Documentation

The `docs/` tree contains architectural specifications, ADRs, project status, and Sprint records. These documents describe approved architecture and planned capabilities as well as the current implementation. Their presence does not indicate that every described component has source code in `system/src/`.

In particular, the architecture documents cover components and contracts not yet implemented, including Decision Engine, Rule Engine, Tool Engine and Tools, AI Engine and providers, adapters, memory, Business Modules, and the Interaction Lifecycle. RAG is mentioned as a future capability; its integration and contract have not been approved.

## Current Flows

The current Core path is:

```text
Message → Orchestrator → Response (provisional confirmation)
              ├── ContextBuilder → initial Context
              └── Pipeline → ordered PipelineSteps → final Context
```

The final `Context` has no consumer yet. `ResponseBuilder` implements `Result → Response` separately; connecting it to this path requires an Executor, which is not implemented.

## Planned Work

Future work is tracked in [the Sprint plan](../sprints/README.md). Sprints 1 and 2 are recorded as completed; Sprints 3 through 15 are planned. Planned components and capabilities are not included in the current source tree until they are implemented.

This document should be updated when the repository structure changes, while keeping the current implementation distinct from architectural specifications and future plans.
