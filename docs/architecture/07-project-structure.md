# Project Structure

Este documento apresenta a estrutura existente do repositório e diferencia os componentes implementados da documentação arquitetural e do planejamento futuro.

A estrutura física é evolutiva. A árvore abaixo é uma representação resumida da estrutura principal do repositório, não uma listagem completa de todos os arquivos e diretórios. Ela reflete o código e os testes presentes após a Sprint 2; componentes planejados não aparecem como se já estivessem implementados.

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
    │       │   └── response.py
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
            └── pipeline/
                ├── test_context_builder.py
                ├── test_pipeline.py
                ├── test_pipeline_integration.py
                └── test_response_builder.py
```

## Implemented Components

The source code and tests are contained in `system/`.

### `system/src/core/domain/`

Contains the implemented domain models `Message`, `Context` and `Response`. `Context` is currently an immutable, empty execution context.

### `system/src/core/application/`

Contains `Orchestrator`, currently a minimal implementation that receives a `Message` and `Context` and returns a confirmation `Response`. It does not yet coordinate the broader execution flow described by the architecture.

### `system/src/core/pipeline/`

Contains the initial Pipeline implementation and its support components:

* `Pipeline` executes an ordered sequence of `PipelineStep`, propagates the returned `Context`, and wraps step failures in `PipelineStepError`.
* `PipelineStep` is an implemented abstract contract. There is no concrete PipelineStep implementation in `system/src/`; the test suite supplies test steps.
* `ContextBuilder` creates an empty `Context`.
* `ResponseBuilder` is a placeholder that currently returns the received `Context`. It does not yet implement the architectural responsibility of building a `Response` from `Result`.
* `exceptions.py` and `logging.py` provide Pipeline errors and logging.

The Pipeline is not yet integrated with the Orchestrator. This is a limitation of the current implementation, despite both components being present in the source tree. The approved target, recorded in [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md), assigns coordination of ContextBuilder and Pipeline to the Orchestrator; it does not describe the current implementation.

### `system/tests/`

Contains pytest tests for `ContextBuilder`, Pipeline behavior, a Pipeline integration flow using a test step, and the current `ResponseBuilder` placeholder.

### `system/pyproject.toml` and `system/src/main.py`

`pyproject.toml` configures the Python package and the optional pytest development dependency. `main.py` is a demonstrative entry point that invokes the Orchestrator; it also contains a manual check rather than an automated test under `system/tests/`.

## Architecture Documentation

The `docs/` tree contains architectural specifications, ADRs, project status, and Sprint records. These documents describe approved architecture and planned capabilities as well as the current implementation. Their presence does not indicate that every described component has source code in `system/src/`.

In particular, the architecture documents cover components and contracts not yet implemented, including Decision Engine, Rule Engine, Tool Engine and Tools, AI Engine and providers, adapters, memory, Business Modules, and the Interaction Lifecycle. RAG is mentioned as a future capability; its integration and contract have not been approved.

## Current Flows

The minimal demonstrative Core path is:

```text
Message + Context → Orchestrator → Response
```

The Pipeline implemented in Sprint 2 currently has a separate flow:

```text
Context → Pipeline → ordered PipelineSteps → Context
```

These flows describe the current implementation only. The Pipeline-to-Orchestrator integration and the architectural `Result`-to-`Response` flow are not implemented yet.

## Planned Work

Future work is tracked in [the Sprint plan](../sprints/README.md). Sprints 1 and 2 are recorded as completed; Sprints 3 through 15 are planned. Planned components and capabilities are not included in the current source tree until they are implemented.

This document should be updated when the repository structure changes, while keeping the current implementation distinct from architectural specifications and future plans.
