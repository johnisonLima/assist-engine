# Architecture Decision Records

Este índice lista as decisões arquiteturais registradas. Os ADRs descrevem decisões aprovadas; detalhes de contratos e arquitetura são complementados pelos documentos indicados em cada decisão.

| ADR | Título | Status | Data |
|---|---|---|---|
| [ADR-001](ADR-001-project-purpose.md) | Objetivo do Projeto | Aceita | Julho de 2026 (dia não registrado) |
| [ADR-002](ADR-002-hexagonal-architecture.md) | Arquitetura Hexagonal | Aceita | Não registrada |
| [ADR-003](ADR-003-fastapi.md) | FastAPI como framework da aplicação | Aceita | Não registrada |
| [ADR-004](ADR-004-ai-provider.md) | Abstração de Provedores de Inteligência Artificial | Aceita | Não registrada |
| [ADR-005](ADR-005-memory-abstraction.md) | Abstração de Provedores de Memória | Aceita | Não registrada |
| [ADR-006](ADR-006-tool-system.md) | Sistema de Tools | Aceita | Não registrada |
| [ADR-007](ADR-007-business-agnostic-core.md) | O Core não possui conhecimento sobre domínios de negócio | Aceita | Não registrada |
| [ADR-008](ADR-008-pipeline-steps.md) | Pipeline composto por PipelineSteps | Aceita | Não registrada |
| [ADR-009](ADR-009-ai-last-resort.md) | Utilizar Inteligência Artificial apenas como último recurso | Aceita | Não registrada |
| [ADR-010](ADR-010-tools-as-capabilities.md) | Tools as Capabilities | Aceita | 2026-12-02 |
| [ADR-011](ADR-011-contract-based-orchestration.md) | Orquestração baseada em contratos | Aceita | Não registrada |
| [ADR-012](ADR-012-context-as-execution-context.md) | Contexto como Contexto de Execução | Aceita | 2026-08-11 |
| [ADR-013](ADR-013-tool-invocation-port.md) | Porta de invocação técnica de Tools | Aceita | 2026-11-24 |
| [ADR-014](ADR-014-interaction-lifecycle.md) | Ciclo de Vida das Interações (Interaction Lifecycle) | Aceita | 2026-12-02 |
| [ADR-015](ADR-015-business-modules-as-executors.md) | Business Modules como estratégias de execução | Aceita | 2026-12-03 |
| [ADR-016](ADR-016-tool-retry-policy.md) | Política de Retry do Subsistema de Tools | Aceita | 2026-12-03 |
| [ADR-017](ADR-017-human-handoff.md) | Human Handoff | Aceita | 2026-12-05 |
| [ADR-018](ADR-018-intent-identification-in-decision-engine.md) | Identificação de Intenção no Decision Engine | Aceita | 2026-12-05 |
| [ADR-019](ADR-019-memory-retrieval-as-pipeline-step.md) | Memory Retrieval as Pipeline Step | Aceita | 2026-12-05 |
| [ADR-020](ADR-020-clarification-resumption-and-semantic-prevalidation.md) | Retomada de esclarecimentos e pré-validação semântica | Aceita | 2026-12-06 |
| [ADR-021](ADR-021-ai-provider-contract-ownership.md) | Propriedade dos contratos do AI Provider | Aceita | 2026-12-16 |
| [ADR-022](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md) | Coordenação entre Orchestrator, ContextBuilder e Pipeline | Aceita | 2026-12-24 |
| [ADR-023](ADR-023-execution-and-response-contracts.md) | Contratos de execução e construção de Response | Aceita; assinatura de Executor parcialmente substituída pela ADR-024 | 2026-12-24 |
| [ADR-024](ADR-024-async-core-execution.md) | Modelo de execução assíncrona do Core | Aceita | 2026-12-25 |
| [ADR-025](ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Interpretação de respostas e falhas do AI Provider | Aceita | 2026-12-25 |
| [ADR-026](ADR-026-executor-selection-contract.md) | Contrato de seleção de Executor | Aceita; evolução registrada em 2026-12-26 | 2026-12-25 |
| [ADR-027](ADR-027-conversational-memory.md) | Memória Conversacional | Aceita | 2026-12-27 |
| [ADR-028](ADR-028-knowledge-retrieval-contracts.md) | Contrato e Fronteira da Capacidade Knowledge | Aceita | 2026-12-30 |
| [ADR-029](ADR-029-knowledge-integration-in-ai-engine.md) | Integração de Knowledge no AIEngine | Aceita | 2026-12-30 |
| [ADR-030](ADR-030-knowledge-index-lifecycle.md) | Ingestão e Ciclo de Vida do Índice Knowledge | Aceita | 2026-12-30 |
| [ADR-031](ADR-031-rag-evidence-policy.md) | Política de Evidências e Ausência de Resultados | Aceita | 2026-12-30 |
| [ADR-032](ADR-032-rag-security-and-traceability.md) | Segurança e Rastreabilidade de Evidências RAG | Aceita | 2026-12-30 |
| [ADR-033](ADR-033-textual-retrieval-strategy.md) | Estratégia de Recuperação Textual | Aceita | 2026-12-31 |
| [ADR-034](ADR-034-data-access-boundary-and-provider-architecture.md) | Data Access Boundary and Provider Architecture | Aceita | 2026-12-31 |
| [ADR-035](ADR-035-http-api-boundary-and-contracts.md) | Fronteira HTTP e Contratos da API | Aceita | 2027-01-01 |
| [ADR-036](ADR-036-cli-boundary-and-contracts.md) | Fronteira da CLI e Contratos | Aceita | 2027-01-01 |
| [ADR-037](ADR-037-web-interface-delivery.md) | Entrega da Interface Web | Aceita | 2027-01-01 |

As datas indicadas como não registradas não foram recuperadas dos documentos existentes e não foram inferidas.
