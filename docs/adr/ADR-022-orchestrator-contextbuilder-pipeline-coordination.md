# ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline

**Status:** Aceita
**Data:** 2026-12-24

## Contexto

O Orchestrator coordena o fluxo de execução do Assist Engine por contratos. A documentação anterior atribuía à Application Layer a chamada ao ContextBuilder e ao Orchestrator a coordenação do Pipeline, sem registrar de forma unificada a responsabilidade de coordenação do fluxo completo.

É necessário distinguir a coordenação do fluxo das dependências estruturais entre componentes. Também é necessário preservar o Pipeline como mecanismo sequencial e evitar dependências circulares.

## Decisão

O Orchestrator é responsável por coordenar o fluxo de execução, incluindo ContextBuilder, Pipeline, Executor/processamento e ResponseBuilder, respeitando os contratos e os limites de dependência da arquitetura hexagonal.

A coordenação do ContextBuilder pertence ao fluxo coordenado pelo Orchestrator. Essa atribuição define responsabilidade de coordenação; não exige uma dependência direta obrigatória entre o Orchestrator e todos os componentes envolvidos. A composição e a direção das dependências devem permanecer compatíveis com os contratos arquiteturais.

Na execução inicial, o Orchestrator solicita ao Decision Engine um `ExecutorSelection`, conforme ADR-026. Ele encaminha ao Executor selecionado o `Request` original e o `Context` retornado pela seleção. O Orchestrator não interpreta nem modifica os dados estruturados adicionados ao Context durante o reconhecimento de intenção. Essa coordenação não transfere ao Orchestrator a responsabilidade de reconhecer intenções ou escolher capacidades.

O Pipeline é responsável exclusivamente por executar sequencialmente os PipelineSteps e propagar o `Context` retornado entre as etapas. O Pipeline não depende do Orchestrator, e os PipelineSteps não precisam conhecer o Orchestrator.

Não devem existir dependências circulares entre esses componentes.

## Consequências

### Positivas

- Registra a responsabilidade de coordenação do Orchestrator sem ampliar a responsabilidade interna do Pipeline.
- Mantém os PipelineSteps independentes do fluxo global.
- Permite que a composição respeite contratos e inversão de dependências.
- Torna explícita a separação entre coordenação e dependência estrutural.

### Limitações

- A implementação atual está em estágio inicial e ainda não realiza essa coordenação completa.
- O contrato de seleção e sua propagação são definidos pela ADR-026; esta ADR não cria outro contrato nem exige dependências diretas entre todos os componentes coordenados.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-019 — Memory Retrieval as Pipeline Step](ADR-019-memory-retrieval-as-pipeline-step.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
