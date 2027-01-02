# Estado do Projeto — Assist Engine

**Última atualização:** 2027-01-02
**Escopo:** resumo do estado verificável no repositório nesta data. Para decisões e contratos completos, consulte as ADRs e a documentação arquitetural.

## 1. Visão geral

O Assist Engine é um motor reutilizável para construção de assistentes inteligentes, com um Core desacoplado de canais, provedores e domínios. Sua filosofia é que **a IA não é o sistema**: deve ser utilizada quando mecanismos determinísticos não forem suficientes.

O projeto está em estágio inicial de implementação. As Sprints 1 a 10 estão concluídas; as Sprints 11 a 15 permanecem planejadas, sem datas ou estimativas. A implementação em `system/src/` contém modelos básicos de domínio, um Pipeline inicial e um Orchestrator, ambos assíncronos, o Decision Engine, o AI Engine, o Adapter OpenAI, o subsistema de Tools, a memória conversacional, a recuperação documental (RAG), o acesso a dados por Tool, com um caso de referência, a API HTTP, a CLI e a interface web. As arquiteturas e decisões aprovadas descrevem capacidades que ainda não estão implementadas.

## 2. Estado das Sprints

| Situação | Sprints | Evidência |
|---|---|---|
| Concluídas | Sprint 1 — Core; Sprint 2 — Pipeline; Sprint 3 — AI Provider; Sprint 4 — Tool Engine; Sprint 5 — Memory Provider; Sprint 6 — RAG; Sprint 7 — Data Provider; Sprint 8 — API; Sprint 9 — CLI; Sprint 10 — Web | Registros em [Sprint 1](sprints/sprint-01-core.md), [Sprint 2](sprints/sprint-02-pipeline.md), [Sprint 3](sprints/sprint-03-ai-provider.md), [Sprint 4](sprints/sprint-04-tool-engine.md), [Sprint 5](sprints/sprint-05-memory-provider.md), [Sprint 6](sprints/sprint-06-rag.md), [Sprint 7](sprints/sprint-07-data-provider.md), [Sprint 8](reports/sprint-8/audit-findings-tracking.md), [Sprint 9](sprints/sprint-09-cli.md) e [Sprint 10](sprints/sprint-10-web.md). |
| Planejadas | Sprints 11 a 15 | [Planejamento geral](sprints/README.md); não há datas ou estimativas. |

O estado planejado não indica implementação concluída. A Sprint 4 foi concluída e aprovada após a implementação das seis fases e a validação final; a Sprint 5, em 2026-12-29, após as seis etapas e a validação final; a Sprint 6, em 2026-12-31, após as quatro partes e o [checklist de encerramento](sprints/sprint-06-rag.md#checklist-de-encerramento); a Sprint 7, em 2027-01-01, após as sete partes e a [validação final](reports/sprint-7/part-7-final-validation-report.md), com a limitação S7-11 aceita; a Sprint 8, em 2027-01-01, após os quatro grupos de correções e a auditoria final; a Sprint 9, em 2027-01-01, após a implementação, a regularização documental e a [auditoria final](sprints/sprint-09-cli.md#resultado), com as [limitações conhecidas](sprints/sprint-09-cli.md#limitações-conhecidas) registradas; a Sprint 10, em 2027-01-02, após as três missões, a auditoria e a [validação da integração](sprints/sprint-10-web.md#resultado), com [ressalvas](sprints/sprint-10-web.md#limitações-conhecidas). A conclusão das Sprints 8 e 10 não autoriza a exposição em rede da API nem da interface web, que não têm autenticação nem validação do `Host`. Entre as capacidades previstas e ainda não entregues estão integrações de canais, observabilidade e plugins.

## 3. Implementação observada

Os estados abaixo refletem os arquivos presentes em `system/src/` e `system/tests/`.

| Componente | Estado | Observação |
|---|---|---|
| `Message` e `Response` | Implementados | Modelos imutáveis com conteúdo, papel (em `Message`) e UUID; rejeitam conteúdo vazio ou composto apenas por espaços. |
| `Context` | Implementado, mínimo | Dataclass imutável com `capability_intent`, `conversation_id` e `memory_entries` opcionais (ADR-027), preenchidos pelo ContextBuilder e pelo `MemoryRetrievalStep`. O AI Engine consome o histórico. |
| `ConversationId` e `MemoryEntry` | Implementados | Modelos imutáveis em `core/domain/` (ADR-027). `MemoryEntry.sequence` é `None` até a gravação. |
| `IMemoryProvider` e `MemoryProviderError` | Contratos implementados | Porta assíncrona em `core/memory/` com `get_entries`, consumida pelo `MemoryRetrievalStep`, e `append_entries`, consumida pelo `ConversationMemoryRecorder`. |
| `MemoryRetrievalStep` | Implementado | PipelineStep em `core/memory/` que recupera as N entradas mais recentes da conversa; em `MemoryProviderError`, registra a falha e segue sem histórico. |
| `IMemoryRecorder` e `ConversationMemoryRecorder` | Implementados | Porta e implementação em `core/memory/`; gravam o par user/assistant em uma única operação, conforme a política por variante de `Result` da ADR-027. |
| `InMemoryMemoryProvider` | Implementado | Adapter volátil em `infrastructure/memory/`, restrito à instância. Usado somente em testes. |
| `SQLiteMemoryProvider` | Implementado | Adapter em `infrastructure/memory/` sobre a `SQLiteConnection` compartilhada; uma conexão por operação e uma transação por gravação. Sob muitas gravações simultâneas, uma operação pode esgotar a espera de 5 s pelo bloqueio e falhar com `MemoryProviderError`. |
| `SQLiteConnection` | Implementada | Conexão interna em `infrastructure/sqlite_connection.py`, sobre `aiosqlite`, com ciclo de vida, espera por bloqueio e modo somente leitura protegido (ADR-034). Usada pela memória no modo gravável e pela consulta de pedidos no modo somente leitura. |
| `Order`, `IOrderRepository` e `OrderRepositoryError` | Contratos implementados | Modelo, porta assíncrona e exceção em `modules/orders/`, caso de referência da ADR-034. Não constituem um Business Module. |
| `SQLiteOrderRepository` e `InMemoryOrderRepository` | Implementados; caso de referência | Providers da porta `IOrderRepository` em `infrastructure/data/` (ADR-034). O SQLite lê um banco preexistente, sem criar arquivo nem tabela; o InMemory destina-se a testes. Ambos aplicam, durante a consulta, a mesma validação e as mesmas falhas do contrato; um registro inválido não afeta os demais. São consumidos pela `OrderLookupTool`, por meio da porta. Nenhum código de `system/src/` os constrói; quem chama `compose_order_lookup` fornece o Provider (S7-11). |
| `Request` | Implementado | Modelo imutável com `message` e `interaction_id` opcional, que não pode ser vazio. |
| `Executor` e `IDecisionEngine` | Contratos implementados | `Executor.execute` é assíncrono (ADR-024); `IDecisionEngine.select_executor` é síncrono e retorna `ExecutorSelection` (ADR-026). |
| `DecisionEngine` | Implementado para intenções de capacidade | Coordena os `CapabilityRecognizer` recebidos: nenhuma intenção seleciona o fallback, uma seleciona o Tool Engine e múltiplas selecionam o `AmbiguousIntentExecutor` (ADR-018). A política geral entre as demais estratégias está pendente. |
| `ToolRegistry` e `ToolRunner` | Implementados | Registro em memória de Tools individuais; validação de parâmetros, inclusive das restrições de valor declaradas pela Tool, execução e retry (ADRs 013 e 016). |
| `ToolInvocationPort` | Implementado, sem consumidores | Porta e Adapter para a invocação de Tools individuais pelos Business Modules (ADR-013), que ainda não existem. |
| `CapabilityRecognizer` | Contrato implementado | Reconhece a intenção de capacidade para o Decision Engine (ADR-018). Não há reconhecedor concreto em `system/src/`. |
| `CapabilityBinding` e `CapabilityBindingCatalog` | Implementados | Associam a capacidade ao destino, ao `ParameterAdapter` e ao `ToolResultConverter` (ADR-010). |
| `ToolFlow` e `ToolFlowRunner` | Implementados | Sequências lineares de Tools, integradas ao CapabilityBinding por `ToolFlowTarget`. |
| `OrderLookupTool` | Implementada; caso de referência | Tool em `infrastructure/tools/` que consulta um pedido por `IOrderRepository`, com `ParameterAdapter` e `ToolResultConverter` próprios (ADR-034). Sem reconhecedor de produção. |
| `ToolEngine` | Implementado | Executor assíncrono que executa a Tool ou o ToolFlow da capacidade e devolve `Result` (ADR-010). |
| `Orchestrator` | Implementado para a execução inicial | `async process(request, conversation_id=None)` coordena ContextBuilder, Pipeline (com `await`), seleção do Executor, execução com `await`, ResponseBuilder e, quando há identidade e memória configurada, a gravação por `IMemoryRecorder`. Em `MemoryProviderError`, registra a falha e entrega a Response. A gravação é aguardada antes da entrega: com o banco SQLite bloqueado, pode atrasá-la em até cerca de 5 s por comando que espere o bloqueio. A retomada de esclarecimento não está implementada. |
| Contratos do AI Provider | Implementados | `IAIProvider`, request, response, enums e exceções em `core/ai/`, conforme [AI Provider Contracts](architecture/11-ai-provider-contracts.md). O papel SYSTEM é validado pelo contrato e mapeado no `OpenAIProvider`, e o `AIEngine` o utiliza quando Knowledge está habilitado. |
| `IKnowledgeRetriever` e contratos Knowledge | Contratos implementados | Porta assíncrona, `KnowledgeEvidence`, `KnowledgeRetrievalRequest`, `KnowledgeRetrievalResult` e `KnowledgeRetrievalError` em `core/knowledge/` (ADR-028). O AI Engine consome a porta quando Knowledge está habilitado (ADR-029). |
| Ingestão documental | Implementada | `ingest_documents`, em `infrastructure/knowledge/`, lê TXT e Markdown de uma pasta local, divide os textos e retorna `KnowledgeEvidence` (ADR-030). Suportada somente em Linux; executada por `compose_knowledge` no bootstrap. |
| `KnowledgeIndex` e `InMemoryKnowledgeRetriever` | Implementados | Índice invertido imutável e Retriever textual determinístico em `infrastructure/knowledge/` (ADRs 030, 032 e 033). Construídos por `compose_knowledge`. |
| `AIEngine` | Implementado | Executor assíncrono que projeta `Context.memory_entries`, seguido de `Request.message`, nas mensagens do provider e converte a resposta ou falha conhecida em `Result` (ADR-025). Com Retriever e `KnowledgePolicy`, consulta a base documental antes da geração, aplica o modo configurado e acrescenta aviso ou fontes (ADRs 029, 031 e 032). |
| `OpenAIProvider` | Implementado | Adapter em `infrastructure/ai/`, com o SDK oficial assíncrono e a API Chat Completions. A chamada real é uma validação externa pendente (seção 6). |
| `composition_root.py` | Implementado | Lê a configuração e injeta o Adapter no AI Engine; compõe o subsistema de Tools sobre um único ToolRunner, recusando configurações inválidas; conecta Decision Engine e Orchestrator em `compose_application`; e, quando a memória é fornecida, inclui o `MemoryRetrievalStep` no Pipeline e o `ConversationMemoryRecorder` no Orchestrator, sobre o mesmo provider. `compose_sqlite_memory` lê o caminho do banco e o limite de histórico, ambos obrigatórios. `compose_knowledge` lê sete variáveis obrigatórias, ingere os documentos e constrói o índice e o Retriever, fornecidos ao AI Engine por `compose_ai_engine`. `compose_order_lookup` recebe um `IOrderRepository` e fornece a Tool de consulta de pedido e seu Binding. |
| Pipeline e `PipelineStep` | Implementados, iniciais | `execute` é assíncrono em ambos; o Pipeline aguarda cada etapa antes de iniciar a próxima, sem paralelismo (ADR-024). A única etapa concreta é o `MemoryRetrievalStep`. |
| `ContextBuilder` | Implementado, mínimo | Cria o `Context` inicial com o `ConversationId` opcional recebido. |
| `Result` e variantes | Implementados, mínimos | `SuccessResult`, `NegativeResult`, `NeedsInputResult` e `ControlledFailureResult`, imutáveis, com `content` não vazio e `code` obrigatório na última. `data` não foi declarado porque sua definição está pendente. |
| `ResponseBuilder` | Implementado | Recebe `Result` do Orchestrator e produz `Response` somente a partir de `content`, conforme a ADR-023. |
| Logging e exceções do Pipeline | Implementados | O Pipeline registra início, execução, falha e conclusão; expõe `PipelineError` e `PipelineStepError`. |
| `IChatService` e `ChatService` | Implementados | Fronteira da Application Layer em `application/`: preparam o `Request` e acionam o Orchestrator, sem conhecer HTTP. |
| API HTTP | Implementada | `POST /v1/chat` em `infrastructure/http/`, com validação, limites, envelope de erros e tempo máximo (ADR-035). Sem autenticação: não está pronta para exposição pública. |
| CLI | Implementada | `python -m infrastructure.cli`, em `infrastructure/cli/`, com conversa contínua pelo terminal, validação da entrada, neutralização da saída e registros em arquivo (ADR-036). Não continua conversas de sessões anteriores. |
| Interface web | Implementada | Página em HTML, CSS e JavaScript nativos, entregue por `infrastructure/http/web.py` na mesma origem da API (ADR-037). Cliente de `POST /v1/chat`; cada carregamento inicia uma conversa, sem recuperar histórico. Somente para uso local. |
| `system/src/main.py` | Implementado | Inicia a API e a interface web com o Uvicorn, somente em `127.0.0.1`, sobre a composição de produção. |

Não há implementação em `system/src/` de canais além da API HTTP, usada também pela interface web, e da CLI, nem de Rule Engine, Business Modules ou Interaction Lifecycle. Ambas acionam a memória e o RAG, quando configurados; as Tools só são executadas em testes, pois nenhuma está na composição de produção. O fluxo não foi exercitado com uma chamada real à OpenAI. A existência de decisões arquiteturais para essas capacidades não significa que tenham sido implementadas.

## 4. Testes e validação

Os testes automatizados estão em `system/tests/` e cobrem o `ContextBuilder`, a execução assíncrona e sequencial do Pipeline, propagação de contexto, interrupção, registro e encapsulamento de falhas, `Result`, `ResponseBuilder`, a imutabilidade do `Context`, `ConversationId`, `MemoryEntry`, o contrato `IMemoryProvider`, os providers InMemory e SQLite, o `MemoryRetrievalStep`, o `ConversationMemoryRecorder` e o fluxo integrado de recuperação e gravação, a conversa completa com o AI Engine e um AI Provider simulado, `Request`, os contratos do AI Provider, os contratos Knowledge, a ingestão documental e o chunking, o índice e o Retriever textual, o AI Engine, o Adapter OpenAI (SDK real sobre transporte HTTP simulado), a coordenação completa pelo Orchestrator, o Decision Engine, os contratos e componentes do subsistema de Tools, o Composition Root, o AI Engine com Knowledge, a composição e a conversa completa sobre documentos reais, o fluxo integrado do AI Engine com seletor de Executor simulado, o fluxo integrado de Tools com o Decision Engine real e a ausência de importações indevidas no Core, o contrato de pedidos e seu isolamento, a conexão SQLite compartilhada, os Providers de pedidos sob uma suíte comum, a Tool de consulta de pedido e o fluxo integrado dessa consulta com os dois Providers, a Application Layer, a API HTTP, o servidor Uvicorn real diante de uma OpenAI local simulada, o destino das chamadas à OpenAI, a linha de comando da API, a CLI, inclusive em um pseudoterminal, a entrega e o conteúdo da interface web, sem executar seu JavaScript, e o conteúdo do pacote instalado. Não há testes específicos para `Message` e `Response`.

Em 2027-01-01, na validação da Sprint 10, a suíte completa foi executada com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 2350 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os detalhes estão no [registro da Sprint 10](sprints/sprint-10-web.md#testes).

Em 2027-01-01, na auditoria da implementação da Sprint 9, a suíte completa foi executada com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 2300 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os detalhes estão no [registro da Sprint 9](sprints/sprint-09-cli.md#testes).

Em 2027-01-01, na auditoria final da Sprint 8, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 2216 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. As versões e os comandos estão no [registro da Sprint 8](reports/sprint-8/audit-findings-tracking.md#validação-em-python-31012).

Em 2027-01-01, na validação final da Sprint 7, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1705 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os resultados por grupo estão no [relatório da Parte 7](reports/sprint-7/part-7-final-validation-report.md#10-resultados-dos-testes).

Em 2026-12-31, após a correção arquitetural do S7-07, na Parte 6 da Sprint 7, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1705 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os resultados por grupo estão no [relatório da Parte 6](reports/sprint-7/part-6-implementation-report.md#8-validação).

Em 2026-12-31, após a correção de equivalência da Parte 5 da Sprint 7, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1553 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os resultados por grupo estão no [relatório da Parte 5](reports/sprint-7/part-5-implementation-report.md#6-validação).

Em 2026-12-31, na auditoria final da Parte 4 da Sprint 7, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1392 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os resultados por grupo estão no [relatório da Parte 4](reports/sprint-7/part-4-implementation-report.md#7-validação).

Em 2026-12-31, após a implementação da Parte 4 da Sprint 6, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1249 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI.

Em 2026-12-31, após a correção da Parte 3 da Sprint 6, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 1076 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI.

Em 2026-12-31, após a implementação da Parte 2 da Sprint 6, a suíte completa foi executada em Linux com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 974 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI.

Em 2026-12-31, após os ajustes finais da Parte 1 da Sprint 6, a suíte completa foi executada com Python 3.10.12 e com Python 3.12.3, com o mesmo resultado: 874 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI.

Em 2026-12-29, após a Etapa 6 da Sprint 5, a suíte completa foi executada com Python 3.14 e com Python 3.10.12, com o mesmo resultado: 775 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI.

Na validação final da Sprint 4, em 2026-12-27, a suíte completa foi executada com Python 3.14 no ambiente virtual do projeto, instalado com `pip install -e ".[dev]"`: 533 testes aprovados, nenhum reprovado e 1 ignorado — o teste opcional com chamada real à OpenAI. Os testes de `core` também foram aprovados com Python 3.10.12, versão mínima do projeto; o fluxo integrado de Tools também foi, com um substituto do SDK da OpenAI. Os demais testes de infraestrutura e integração não foram executados nessa versão, por limitação do ambiente. Não há métrica de cobertura percentual. Os resultados e as verificações complementares da validação final estão no [registro da Sprint 4](sprints/sprint-04-tool-engine.md#testes-e-revisão).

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
| [ADR-018](adr/ADR-018-intent-identification-in-decision-engine.md) | Identificação de Intenção no Decision Engine | Aceita; 2026-12-05 | Registra reconhecimento no Decision Engine e política consolidada para nenhuma, uma ou múltiplas intenções; implementada. |
| [ADR-019](adr/ADR-019-memory-retrieval-as-pipeline-step.md) | Memory Retrieval as Pipeline Step | Aceita; 2026-12-05 | Define recuperação de memória por PipelineStep. |
| [ADR-020](adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md) | Retomada de esclarecimentos e pré-validação semântica | Aceita; 2026-12-06 | Define decisões complementares para retomada e validação semântica. |
| [ADR-021](adr/ADR-021-ai-provider-contract-ownership.md) | Propriedade dos contratos do AI Provider | Aceita; 2026-12-16 | Define a propriedade dos contratos da fronteira `IAIProvider`. |
| [ADR-022](adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md) | Coordenação entre Orchestrator, ContextBuilder e Pipeline | Aceita; 2026-12-24 | Define a coordenação do fluxo pelo Orchestrator e a responsabilidade sequencial do Pipeline. |
| [ADR-023](adr/ADR-023-execution-and-response-contracts.md) | Contratos de execução e construção de Response | Aceita; assinatura de Executor parcialmente substituída pela ADR-024; 2026-12-24 | Define Result, ResponseBuilder e a fronteira de Response com Adapter; sua assinatura síncrona de Executor é histórica. |
| [ADR-024](adr/ADR-024-async-core-execution.md) | Modelo de execução assíncrona do Core | Aceita; 2026-12-25 | Evolui a operação geral de Executor e a coordenação do Orchestrator para async, sem introduzir concorrência; implementada em Executor, Orchestrator, Pipeline, `PipelineStep`, AI Engine e `IAIProvider`. |
| [ADR-025](adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Interpretação de respostas e falhas do AI Provider | Aceita; 2026-12-25 | Define a conversão de AIProviderResponse para Result pelo AI Engine e a normalização de falhas conhecidas; implementada. |
| [ADR-026](adr/ADR-026-executor-selection-contract.md) | Contrato de seleção de Executor | Aceita; 2026-12-25 | Define a chamada síncrona do Orchestrator ao Decision Engine e o retorno de `ExecutorSelection`, com Executor e Context resultante; a evolução documental foi registrada em 2026-12-26. Implementada; a política geral de seleção entre estratégias permanece pendente. |
| [ADR-027](adr/ADR-027-conversational-memory.md) | Memória Conversacional | Aceita; 2026-12-27 | Define modelos, portas, recuperação, gravação e persistência da memória conversacional; implementados os modelos, os campos do Context, `IMemoryProvider`, os providers InMemory e SQLite, a recuperação, a gravação e o uso do histórico pelo AI Engine. |
| [ADR-028](adr/ADR-028-knowledge-retrieval-contracts.md) | Contrato e Fronteira da Capacidade Knowledge | Aceita; 2026-12-30 | Define a porta e os modelos mínimos para recuperação de evidências externas, separados da memória. Contratos implementados no Core; porta implementada por `InMemoryKnowledgeRetriever`. |
| [ADR-029](adr/ADR-029-knowledge-integration-in-ai-engine.md) | Integração de Knowledge no AIEngine | Aceita; 2026-12-30 | Define retrieval sequencial antes da geração, sem alterar Orchestrator, Pipeline ou Decision Engine, com `KnowledgePolicy` e composição explícita. Implementada. |
| [ADR-030](adr/ADR-030-knowledge-index-lifecycle.md) | Ingestão e Ciclo de Vida do Índice Knowledge | Aceita; 2026-12-30 | Define ingestão TXT/MD, fail-fast, chunking, índice imutável e identidade de snapshot. Ingestão, chunking, índice seleção por orçamento e validação de limites na composição implementados. |
| [ADR-031](adr/ADR-031-rag-evidence-policy.md) | Política de Evidências e Ausência de Resultados | Aceita; 2026-12-30 | Define os modos STRICT_GROUNDED e CONVERSATIONAL_WITH_NOTICE, a distinção entre ausência e falha, os textos fixos e o formato das fontes. Implementada. |
| [ADR-032](adr/ADR-032-rag-security-and-traceability.md) | Segurança e Rastreabilidade de Evidências RAG | Aceita; 2026-12-30 | Define tratamento de evidências não confiáveis, fontes e logging seguro. Logs da ingestão, do índice e do Retriever implementados, assim como o escaping e as fontes. |
| [ADR-033](adr/ADR-033-textual-retrieval-strategy.md) | Estratégia de Recuperação Textual | Aceita; 2026-12-31 | Define normalização, palavras comuns, correspondência mínima e ordenação da busca. Implementada. |
| [ADR-034](adr/ADR-034-data-access-boundary-and-provider-architecture.md) | Data Access Boundary and Provider Architecture | Aceita; 2026-12-31 | Define portas de dados específicas por domínio, Data Provider como papel arquitetural, consumo por Tool e Providers SQLite e InMemory somente de leitura. Implementados o contrato de referência, a conexão SQLite compartilhada, os Providers, a Tool e a composição. |
| [ADR-035](adr/ADR-035-http-api-boundary-and-contracts.md) | Fronteira HTTP e Contratos da API | Aceita; 2027-01-01 | Define endpoint, contratos, status, composição de produção, destino das chamadas à OpenAI, tempo máximo e registros da API. Implementada. |
| [ADR-036](adr/ADR-036-cli-boundary-and-contracts.md) | Fronteira da CLI e Contratos | Aceita; 2027-01-01 | Define a fronteira, a sessão, a validação da entrada, a apresentação, os registros e o tratamento de falhas da CLI. |
| [ADR-037](adr/ADR-037-web-interface-delivery.md) | Entrega da Interface Web | Aceita; 2027-01-01 | Define a interface como cliente do Adapter HTTP, a entrega na mesma origem, a conversa por carregamento, a apresentação segura e os limites de exposição. Implementada. |

Os ADRs sem data histórica registrada são identificados como “data não registrada”; nenhuma data foi inferida. O [índice completo de ADRs](adr/README.md) contém a relação atualizada. A relação Business Modules–`Executor` está formalizada na ADR-015; a decisão arquitetural não significa que os módulos ou sua integração já estejam implementados.

## 6. Débitos técnicos e pendências conhecidas

Esta seção lista somente o que está aberto. A prioridade alta indica o que precisa ser resolvido antes de produção; as demais não impedem a continuidade do desenvolvimento.

### Identificadas na Sprint 10

Nenhuma impede o uso local. Todas as limitações, S10-01 a S10-06, estão no [registro da Sprint 10](sprints/sprint-10-web.md#limitações-conhecidas). Exigem trabalho futuro:

- **S10-01, prioridade alta:** validar o cabeçalho `Host`, para impedir DNS rebinding. Vem da API e **exige decisão arquitetural**; o atendimento em loopback não elimina o risco.
- **S10-02:** executar o JavaScript da interface na suíte automatizada.
- **S10-03:** validar Safari, leitores de tela, um IME real e os cenários de erro no Firefox.

Qualquer exposição em rede exige antes, no mínimo, a correção da S10-01 e autenticação, ausente por decisão do escopo atual.

### Identificadas na Sprint 8

As pendências transferidas, inclusive os riscos da API e o efeito sobre pendências anteriores, estão no [registro da Sprint 8](reports/sprint-8/audit-findings-tracking.md#pendências-transferidas). Antes de qualquer exposição pública, a API precisa de autenticação.

### Identificadas na Sprint 7

Nenhuma exige correção imediata. As limitações da conexão SQLite, S7-01 a S7-05, e as da consulta de pedido, S7-08 a S7-11, estão classificadas no [registro da Sprint 7](sprints/sprint-07-data-provider.md#limitações-e-riscos). S5-06 e S5-13 continuam abertas e passam a valer para todo adapter que use a conexão compartilhada.

### Identificadas na Sprint 6

Nenhuma pendência nova foi aberta. As limitações aceitas e o efeito da Sprint sobre as pendências anteriores estão no [registro da Sprint 6](sprints/sprint-06-rag.md#limitações-e-pendências).

### Identificadas na Sprint 5

Cada ID leva ao detalhamento técnico no [registro da Sprint 5](sprints/sprint-05-memory-provider.md#pendências-técnicas-e-limitações-identificadas), que também contém as [decisões arquiteturais futuras](sprints/sprint-05-memory-provider.md#decisões-arquiteturais-futuras), as limitações aceitas e as pendências resolvidas.

| ID | Prioridade | O que precisa ser feito | Categoria | Sprint de origem |
|---|---|---|---|---|
| [S5-01](sprints/sprint-05-memory-provider.md#s5-01) | Alta | Definir como manter o histórico dentro da capacidade do modelo; hoje, uma conversa pode ficar presa em falha. **Exige decisão arquitetural.** | Arquitetura | 5 |
| [S5-02](sprints/sprint-05-memory-provider.md#s5-02) | Alta | Proteger as conversas armazenadas em texto aberto. **Exige decisão arquitetural.** | Segurança | 5 |
| [S5-03](sprints/sprint-05-memory-provider.md#s5-03) | Alta | Executar a chamada real à API da OpenAI, inclusive com histórico, SYSTEM e evidências. | Testes | 3 |
| [S5-04](sprints/sprint-05-memory-provider.md#s5-04) | Média | Definir retenção e exclusão de conversas. **Exige decisão arquitetural.** | Arquitetura | 5 |
| [S5-05](sprints/sprint-05-memory-provider.md#s5-05) | Média | Evitar a perda de turnos sob muitas gravações simultâneas no SQLite. | Implementação | 5 |
| [S5-06](sprints/sprint-05-memory-provider.md#s5-06) | Média | Reduzir o atraso da resposta e do cancelamento com o SQLite bloqueado. | Operação | 5 |
| [S5-07](sprints/sprint-05-memory-provider.md#s5-07) | Média | Decidir se um cancelamento durante a gravação pode descartar a Response pronta. **Exige decisão arquitetural.** | Arquitetura | 5 |
| [S5-08](sprints/sprint-05-memory-provider.md#s5-08) | Média | Indicar que a Response já existia quando a gravação falha com exceção inesperada, como pedem as ADRs 019 e 027. **Exige decisão arquitetural.** | Arquitetura | 5 |
| [S5-09](sprints/sprint-05-memory-provider.md#s5-09) | Média | Tratar texto sem representação em UTF-8 no Adapter OpenAI. | Implementação | 3 |
| [S5-11](sprints/sprint-05-memory-provider.md#s5-11) | Média | Escolher o valor de `MEMORY_HISTORY_LIMIT` de cada ambiente. | Operação | 5 |
| [S5-12](sprints/sprint-05-memory-provider.md#s5-12) | Média | Automatizar a verificação com Python 3.10. | Compatibilidade | 5 |
| [S5-13](sprints/sprint-05-memory-provider.md#s5-13) | Baixa | Revalidar o contorno do `aiosqlite` antes de aceitar a versão 0.23. | Infraestrutura | 5 |
| [S5-14](sprints/sprint-05-memory-provider.md#s5-14) | Baixa | Automatizar a verificação de logs do SDK da OpenAI. | Segurança | 5 |
| [S5-15](sprints/sprint-05-memory-provider.md#s5-15) | Baixa | Impedir que uma regressão de bloqueio trave a suíte. | Testes | 5 |
| [S5-16](sprints/sprint-05-memory-provider.md#s5-16) | Baixa | Cobrir dois comportamentos do Recorder sem teste. | Testes | 5 |
| [S5-17](sprints/sprint-05-memory-provider.md#s5-17) | Baixa | Avaliar a validação de tipos em `Context` e `Message`. | Implementação | 5 |
| [S5-18](sprints/sprint-05-memory-provider.md#s5-18) | Baixa | Configurar verificador de tipos e linter. | Testes | 4 |
| [S5-19](sprints/sprint-05-memory-provider.md#s5-19) | Baixa | Definir o versionamento do esquema do banco. | Infraestrutura | 5 |
| [S5-20](sprints/sprint-05-memory-provider.md#s5-20) | Informativa | Conferir a renderização dos diagramas novos. | Documentação | 5 |

A chamada real à OpenAI (S5-03) depende de credenciais e créditos e é separada das entregas concluídas da [Sprint 3](sprints/sprint-03-ai-provider.md#validação-externa-pendente).

### Demais pendências do projeto

| Prioridade | Pendência observada | Evidência |
|---|---|---|
| Média | Definir a política geral de seleção entre estratégias. | O Decision Engine usa um único Executor de fallback; a ordem de prioridades da ADR-009 não possui critérios de seleção definidos. |
| Baixa | Definir se etapas de ToolFlow aceitam valores de configuração. | A ADR-010 cita configurações como origem de parâmetros; os contratos aprovados da Sprint 4 preveem somente `FromInput` e `FromStep`. |
| Média | Definir obrigatoriedade e valor padrão de `Result.data`. | [Core Execution Contracts](architecture/09-core-execution-contracts.md#9-pontos-pendentes-de-definição); o campo não foi declarado no código. |
| Média | Implementar as capacidades previstas em Sprints futuras conforme planejamento e decisões aplicáveis. | A API HTTP, com a interface web, e a CLI são os únicos canais em `system/src/`; a única Tool concreta é a consulta de pedido, caso de referência. |
| Média | Planejar a implementação do Interaction Lifecycle. | ADR-014 está aceita, mas Lifecycle, armazenamento e contratos conceituais não estão implementados. |
| Média | Avaliar as limitações conhecidas da ingestão documental. | Sem limite de tamanho, conteúdo em memória, suporte somente em Linux e hard links e montagens não detectados; ver o [relatório da Parte 2](reports/sprint-6/part-2-implementation-report.md#7-limitações). |
| Baixa | Decidir se `Message` e `Response` precisam de cobertura automatizada específica. | Não há testes dedicados em `system/tests/`. |

Essas pendências registram lacunas entre a arquitetura, o planejamento e a implementação; não alteram o escopo das Sprints. As limitações específicas do Tool Engine estão no [registro da Sprint 4](sprints/sprint-04-tool-engine.md#pendências-e-limitações).

## 7. Planejamento e próximos marcos

O planejamento oficial está em [docs/sprints/README.md](sprints/README.md): as Sprints 1 a 10 constam como concluídas; as Sprints 11 a 15 permanecem planejadas. As descrições individuais das Sprints futuras são objetivos planejados, não funcionalidades entregues. Não há datas ou estimativas registradas.

A pergunta **“Sprint 2 — O Pipeline funciona?”** foi retomada, com [evolução registrada em 2026-12-25](sprints/sprint-02-pipeline.md#evolução-posterior--2026-12-25): o Pipeline foi integrado ao Orchestrator e o contrato do ResponseBuilder foi alinhado à ADR-023. O estado histórico da Sprint 2 permanece inalterado.

Este status deve ser revisto quando houver mudança verificável na implementação, no estado de uma Sprint ou nas decisões/documentação arquiteturais.
