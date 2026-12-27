# Estado do Projeto — Assist Engine

**Última atualização:** 2026-12-27
**Escopo:** resumo do estado verificável no repositório nesta data. Para decisões e contratos completos, consulte as ADRs e a documentação arquitetural.

## 1. Visão geral

O Assist Engine é um motor reutilizável para construção de assistentes inteligentes, com um Core desacoplado de canais, provedores e domínios. Sua filosofia é que **a IA não é o sistema**: deve ser utilizada quando mecanismos determinísticos não forem suficientes.

O projeto está em estágio inicial de implementação. As Sprints 1 a 3 estão concluídas; as Sprints 4 a 15 estão planejadas, sem datas ou estimativas. A implementação em `system/src/` contém modelos básicos de domínio, um Pipeline inicial, um Orchestrator assíncrono, o AI Engine e o Adapter OpenAI. As arquiteturas e decisões aprovadas descrevem capacidades que ainda não estão implementadas.

## 2. Estado das Sprints

| Situação | Sprints | Evidência |
|---|---|---|
| Concluídas | Sprint 1 — Core; Sprint 2 — Pipeline; Sprint 3 — AI Provider | Registros em [Sprint 1](sprints/sprint-01-core.md), [Sprint 2](sprints/sprint-02-pipeline.md) e [Sprint 3](sprints/sprint-03-ai-provider.md). |
| Em andamento | Nenhuma indicada | O planejamento geral não marca uma Sprint como em andamento. |
| Planejadas | Sprints 4 a 15 | [Planejamento geral](sprints/README.md); não há datas ou estimativas. |

O estado planejado não indica implementação concluída. A arquitetura e o plano de transferência da Sprint 4 foram consolidados em [Sprint 4 Tool Engine — contexto de implementação](implementation/sprint-4-tool-engine-implementation-context.md), mas nenhum contrato ou componente da Sprint 4 está implementado. Entre as capacidades previstas para Sprints futuras estão Tool Engine, memória, RAG, Data Provider, adapters/API, CLI, Web, integrações de canais, observabilidade e plugins.

## 3. Implementação observada

Os estados abaixo refletem os arquivos presentes em `system/src/` e `system/tests/`.

| Componente | Estado | Observação |
|---|---|---|
| `Message` e `Response` | Implementados | Modelos imutáveis com conteúdo, papel (em `Message`) e UUID; rejeitam conteúdo vazio ou composto apenas por espaços. |
| `Context` | Implementado, mínimo | Dataclass imutável sem campos, conforme a ADR-012. |
| `Request` | Implementado | Modelo imutável com `message` e `interaction_id` opcional, que não pode ser vazio. |
| `Executor` e `IDecisionEngine` | Contratos implementados | `Executor.execute` é assíncrono (ADR-024); `IDecisionEngine.select_executor` é síncrono (ADR-026). Não há Decision Engine concreto em `system/src/`. |
| `Orchestrator` | Implementado para a execução inicial | `async process(request)` coordena ContextBuilder, Pipeline, seleção do Executor, execução com `await` e ResponseBuilder. A retomada de esclarecimento não está implementada. |
| Contratos do AI Provider | Implementados | `IAIProvider`, request, response, enums e exceções em `core/ai/`, conforme [AI Provider Contracts](architecture/11-ai-provider-contracts.md). |
| `AIEngine` | Implementado | Executor assíncrono que projeta `Request.message` e converte a resposta ou falha conhecida em `Result` (ADR-025). |
| `OpenAIProvider` | Implementado | Adapter em `infrastructure/ai/`, com o SDK oficial assíncrono e a API Chat Completions. A chamada real é uma validação externa pendente (seção 6). |
| `composition_root.py` | Implementado | Lê a configuração, injeta o Adapter no AI Engine e compõe o Orchestrator com um `IDecisionEngine` recebido. |
| Pipeline e `PipelineStep` | Implementados, iniciais | Executa etapas em sequência, propaga `Context` e converte falhas em `PipelineStepError`. Não há etapa concreta em `system/src/`; exemplos são usados nos testes. |
| `ContextBuilder` | Implementado, mínimo | Cria um `Context` vazio. |
| `Result` e variantes | Implementados, mínimos | `SuccessResult`, `NegativeResult`, `NeedsInputResult` e `ControlledFailureResult`, imutáveis, com `content` não vazio e `code` obrigatório na última. `data` não foi declarado porque sua definição está pendente. |
| `ResponseBuilder` | Implementado | Recebe `Result` do Orchestrator e produz `Response` somente a partir de `content`, conforme a ADR-023. |
| Logging e exceções do Pipeline | Implementados | O Pipeline registra início, execução, falha e conclusão; expõe `PipelineError` e `PipelineStepError`. |
| `system/src/main.py` | Sem fluxo executável | Encerra informando que falta o Decision Engine; a ADR-026 restringe o seletor substituto aos testes. |

A definição arquitetural de `ToolResult` ainda não possui implementação concreta em `system/src/`.

Não há implementação em `system/src/` de Communication/Adapter Layer, Decision Engine (somente seu contrato), Rule Engine, Tools/Tool Engine, memória, RAG, Business Modules, FastAPI ou Interaction Lifecycle. A existência de decisões arquiteturais para essas capacidades não significa que tenham sido implementadas.

## 4. Testes e validação

Os testes automatizados estão em `system/tests/` e cobrem o `ContextBuilder`, a execução sequencial do Pipeline, propagação de contexto, interrupção, registro e encapsulamento de falhas, `Result`, `ResponseBuilder`, a imutabilidade do `Context`, `Request`, os contratos do AI Provider, o AI Engine, o Adapter OpenAI (SDK real sobre transporte HTTP simulado), a coordenação completa pelo Orchestrator, o Composition Root, o fluxo integrado com seletor de Executor simulado e a ausência de importações de infraestrutura no Core. Não há testes específicos para `Message` e `Response`.

Em 2026-12-25, a suíte completa foi executada no ambiente virtual do projeto, instalado com `pip install -e ".[dev]"`: 147 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Não há métrica de cobertura percentual.

## 5. ADRs

A relação abaixo confere títulos, estados e datas com os arquivos em `docs/adr/`. Quando o arquivo não declara status ou data, isso é indicado sem inferir esses metadados.

| ADR | Título | Estado e data registrados | Decisão ou escopo resumido |
|---|---|---|---|
| [ADR-001](adr/ADR-001-project-purpose.md) | Objetivo do Projeto | Aceita; julho de 2026 (dia não registrado) | Define o propósito do Assist Engine. |
| [ADR-002](adr/ADR-002-hexagonal-architecture.md) | Arquitetura Hexagonal | Aceita; data não registrada | Core depende de abstrações; interações externas passam por portas, com implementações concretas fornecidas por adaptadores. |
| [ADR-003](adr/ADR-003-fastapi.md) | FastAPI como framework da aplicação | Aceita; data não registrada | Registra FastAPI como framework de entrada. |
| [ADR-004](adr/ADR-004-ai-provider.md) | Abstração de Provedores de Inteligência Artificial | Aceita; data não registrada | Define abstração para provedores de IA. |
| [ADR-005](adr/ADR-005-memory-abstraction.md) | Abstração de Provedores de Memória | Aceita; data não registrada | Define abstração para provedores de memória. |
| [ADR-006](adr/ADR-006-tool-system.md) | Sistema de Tools | Aceita; data não registrada | Registra a introdução geral do subsistema de Tools; a ADR-010 detalha sua estrutura e responsabilidades. |
| [ADR-007](adr/ADR-007-business-agnostic-core.md) | O Core não possui conhecimento sobre domínios de negócio | Aceita; data não registrada | Mantém o Core agnóstico aos domínios de negócio. |
| [ADR-008](adr/ADR-008-pipeline-steps.md) | Pipeline composto por PipelineSteps | Aceita; data não registrada | Define Pipeline sequencial composto por etapas. |
| [ADR-009](adr/ADR-009-ai-last-resort.md) | Utilizar Inteligência Artificial apenas como último recurso | Aceita; data não registrada | Prioriza mecanismos determinísticos antes do uso de IA. |
| [ADR-010](adr/ADR-010-tools-as-capabilities.md) | Tools as Capabilities | Aceita; 2026-12-02 | Define Tools como capacidades técnicas, ToolFlows como composições lineares coordenadas pelo Tool Engine e separa `ToolResult` de `Result`. Business Modules podem invocar Tools individuais pela `ToolInvocationPort`; não usam ToolFlows. |
| [ADR-011](adr/ADR-011-contract-based-orchestration.md) | Orquestração baseada em contratos | Aceita; data não registrada | Define orquestração por contratos. |
| [ADR-012](adr/ADR-012-context-as-execution-context.md) | Contexto como Contexto de Execução | Aceita; 2026-08-11 | Define `Context` como contexto de uma execução, distinto de memória conversacional. |
| [ADR-013](adr/ADR-013-tool-invocation-port.md) | Porta de invocação técnica de Tools | Aceita; 2026-11-24 | Define `ToolInvocationPort` para invocação de Tools individuais por consumidores que conhecem a capacidade; retorna `ToolResult`, não invoca ToolFlows nem expõe implementações concretas. |
| [ADR-014](adr/ADR-014-interaction-lifecycle.md) | Ciclo de Vida das Interações (Interaction Lifecycle) | Aceita; 2026-12-02 | A Application Layer gerencia continuidade seletiva de interações via Lifecycle; inclui observação síncrona de resultados e estado operacional persistido, sem transferir essa responsabilidade ao Core, Memory Provider, Orchestrator ou Tool Engine. |
| [ADR-015](adr/ADR-015-business-modules-as-executors.md) | Business Modules como estratégias de execução | Aceita; 2026-12-03 | Business Modules implementam diretamente `Executor`, podem ser selecionados pelo Decision Engine e retornam seu `Result` pelo fluxo do Core; `ToolInvocationPort` continua sendo capacidade interna para Tools individuais. |
| [ADR-016](adr/ADR-016-tool-retry-policy.md) | Política de Retry do Subsistema de Tools | Aceita; 2026-12-03 | Define condições independentes de segurança da operação e elegibilidade da falha, mecanismo compartilhado e retry apenas na etapa que falhou em ToolFlow; configurações não podem superar a exigência de segurança comprovada. |
| [ADR-017](adr/ADR-017-human-handoff.md) | Human Handoff | Aceita; 2026-12-05 | Define a estratégia e os limites arquiteturais para encaminhamento a atendimento humano. |
| [ADR-018](adr/ADR-018-intent-identification-in-decision-engine.md) | Identificação de Intenção no Decision Engine | Aceita; 2026-12-05 | Registra reconhecimento no Decision Engine e política consolidada para nenhuma, uma ou múltiplas intenções; implementação pendente. |
| [ADR-019](adr/ADR-019-memory-retrieval-as-pipeline-step.md) | Memory Retrieval as Pipeline Step | Aceita; 2026-12-05 | Define recuperação de memória por PipelineStep. |
| [ADR-020](adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md) | Retomada de esclarecimentos e pré-validação semântica | Aceita; 2026-12-06 | Define decisões complementares para retomada e validação semântica. |
| [ADR-021](adr/ADR-021-ai-provider-contract-ownership.md) | Propriedade dos contratos do AI Provider | Aceita; 2026-12-16 | Define a propriedade dos contratos da fronteira `IAIProvider`. |
| [ADR-022](adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md) | Coordenação entre Orchestrator, ContextBuilder e Pipeline | Aceita; 2026-12-24 | Define a coordenação do fluxo pelo Orchestrator e a responsabilidade sequencial do Pipeline. |
| [ADR-023](adr/ADR-023-execution-and-response-contracts.md) | Contratos de execução e construção de Response | Aceita; assinatura de Executor parcialmente substituída pela ADR-024; 2026-12-24 | Define Result, ResponseBuilder e a fronteira de Response com Adapter; sua assinatura síncrona de Executor é histórica. |
| [ADR-024](adr/ADR-024-async-core-execution.md) | Modelo de execução assíncrona do Core | Aceita; 2026-12-25 | Evolui a operação geral de Executor e a coordenação do Orchestrator para async, sem introduzir concorrência; implementada em Executor, Orchestrator, AI Engine e `IAIProvider`. |
| [ADR-025](adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Interpretação de respostas e falhas do AI Provider | Aceita; 2026-12-25 | Define a conversão de AIProviderResponse para Result pelo AI Engine e a normalização de falhas conhecidas; implementada. |
| [ADR-026](adr/ADR-026-executor-selection-contract.md) | Contrato de seleção de Executor | Aceita; 2026-12-25 | Define a chamada síncrona do Orchestrator ao Decision Engine e o retorno de `ExecutorSelection`, com Executor e Context resultante; a evolução documental foi registrada em 2026-12-26. O código ainda precisa ser alinhado; Decision Engine concreto e política geral permanecem pendentes. |

Os ADRs sem data histórica registrada são identificados como “data não registrada”; nenhuma data foi inferida. O [índice completo de ADRs](adr/README.md) contém a relação atualizada. A relação Business Modules–`Executor` está formalizada na ADR-015; a decisão arquitetural não significa que os módulos ou sua integração já estejam implementados.

## 6. Principais pendências

| Prioridade | Pendência observada | Evidência |
|---|---|---|
| Alta | Implementar o Decision Engine. | O Orchestrator depende de `IDecisionEngine`, sem implementação em `system/src/`; por isso o fluxo só é executável nos testes. |
| Média | Definir obrigatoriedade e valor padrão de `Result.data`. | [Core Execution Contracts](architecture/09-core-execution-contracts.md#9-pontos-pendentes-de-definição); o campo não foi declarado no código. |
| Média | Implementar as capacidades previstas em Sprints futuras conforme planejamento e decisões aplicáveis. | Tools, memória, RAG, providers de dados e adapters de canais não estão em `system/src/`. |
| Média | Implementar a Sprint 4 — Tool Engine. | Contratos e contexto de transferência consolidados; não há implementação correspondente em `system/src/`. Consulte [contexto de implementação](implementation/sprint-4-tool-engine-implementation-context.md). |
| Média | Verificar os detalhes operacionais de retry durante a implementação. | [ADR-016](adr/ADR-016-tool-retry-policy.md) e o contexto da Sprint 4 especificam política, override, tentativas e backoff; não há implementação nem validação de execução ainda. |
| Média | Planejar a implementação do Interaction Lifecycle. | ADR-014 está aceita, mas Lifecycle, armazenamento e contratos conceituais não estão implementados. |
| Baixa | Decidir se `Message` e `Response` precisam de cobertura automatizada específica. | Não há testes dedicados em `system/tests/`. |

Essas pendências registram lacunas entre a arquitetura, o planejamento e a implementação; não antecipam prioridade de entrega nem alteram o escopo das Sprints.

**Validação externa pendente:** a chamada real à API da OpenAI ainda não foi executada, pois depende de credenciais e créditos disponíveis. Ela é separada das entregas concluídas da [Sprint 3](sprints/sprint-03-ai-provider.md#validação-externa-pendente) e pode ser feita com o teste opcional descrito no [README](../README.md#execução-e-testes).

## 7. Planejamento e próximos marcos

O planejamento oficial está em [docs/sprints/README.md](sprints/README.md): as Sprints 1 a 3 constam como concluídas; as Sprints 4 a 15 estão planejadas; nenhuma Sprint consta como em andamento. As descrições individuais das Sprints futuras são objetivos planejados, não funcionalidades entregues. Não há datas ou estimativas registradas.

A pergunta **“Sprint 2 — O Pipeline funciona?”** foi retomada, com [evolução registrada em 2026-12-25](sprints/sprint-02-pipeline.md#evolução-posterior--2026-12-25): o Pipeline foi integrado ao Orchestrator e o contrato do ResponseBuilder foi alinhado à ADR-023. O estado histórico da Sprint 2 permanece inalterado.

Este status deve ser revisto quando houver mudança verificável na implementação, no estado de uma Sprint ou nas decisões/documentação arquiteturais.
