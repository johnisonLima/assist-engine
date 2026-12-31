# ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline

**Status:** Aceita  
**Data:** 2026-12-24

## Contexto

O Orchestrator coordena o fluxo de execução do Assist Engine por contratos. A documentação anterior atribuía à Application Layer a chamada ao ContextBuilder e ao Orchestrator a coordenação do Pipeline, sem registrar de forma unificada a responsabilidade de coordenação do fluxo completo.

É necessário distinguir a coordenação do fluxo das dependências estruturais entre componentes. Também é necessário preservar o Pipeline como mecanismo sequencial e evitar dependências circulares. A Sprint 5 acrescenta duas responsabilidades ao fluxo: a identidade da conversa necessária para recuperação e a gravação do turno após a resposta ser construída.

## Decisão

O Orchestrator é responsável por coordenar o fluxo de execução, incluindo ContextBuilder, Pipeline, Executor/processamento e ResponseBuilder, respeitando os contratos e os limites de dependência da arquitetura hexagonal.

A coordenação do ContextBuilder pertence ao fluxo coordenado pelo Orchestrator. Na execução inicial, a identidade opcional `ConversationId` é recebida separadamente de `Request` e encaminhada ao ContextBuilder; não é adicionada ao contrato de Request.

Na execução inicial, o Orchestrator solicita ao Decision Engine um `ExecutorSelection`, conforme ADR-026. Ele encaminha ao Executor selecionado o `Request` original e o `Context` retornado pela seleção. O Orchestrator não interpreta nem modifica dados estruturados adicionados ao Context durante o reconhecimento de intenção.

O Pipeline executa seus PipelineSteps de forma assíncrona e sequencial, conforme evolução da ADR-024. O Pipeline não depende do Orchestrator, e os PipelineSteps não precisam conhecê-lo.

Depois da execução do Executor e da construção síncrona da Response pelo ResponseBuilder, o Orchestrator coordena a gravação conversacional por meio do contrato `IMemoryRecorder`, quando uma identidade de conversa foi fornecida. A chamada recebe `ConversationId`, o Request original e o Result original; o Orchestrator encaminha Result opacamente e não interpreta suas variantes. O Recorder aplica a política de persistência e depende do contrato `IMemoryProvider`, nunca de uma implementação concreta de persistência.

A coordenação do Recorder define responsabilidade de fluxo, não significa que o Orchestrator conheça o Provider ou a política de armazenamento. Ausência de ConversationId significa que não há gravação para aquela execução.

Não devem existir dependências circulares entre esses componentes.

## Consequências

### Positivas

- Registra a responsabilidade de coordenação do Orchestrator sem ampliar sua responsabilidade para recuperação, persistência ou interpretação de resultados.
- Mantém os PipelineSteps independentes e o Pipeline sequencial.
- A recuperação ocorre no Pipeline e a gravação depois da ResponseBuilder, cada uma por seu contrato.
- Permite que a composição respeite contratos e inversão de dependências.
- Mantém Request sem identidade de conversa.

### Limitações

- A implementação descrita deve ser integrada e validada na Sprint 5.
- A coordenação pelo Orchestrator não exige dependência direta obrigatória entre todos os componentes; a composição deve preservar contratos e direção de dependência.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-019 — Memory Retrieval as Pipeline Step](ADR-019-memory-retrieval-as-pipeline-step.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
