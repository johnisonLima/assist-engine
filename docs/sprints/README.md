# Planejamento das Sprints — Assist Engine

Este documento apresenta o planejamento geral do Assist Engine, organizado em sete fases e quinze Sprints. As Sprints 1 a 10 estão concluídas. As Sprints 11 a 15 permanecem planejadas. O planejamento não define datas ou estimativas.

## Fase 1 — Fundação

### Sprint 1 — Core

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue processar uma mensagem?
- **Missões:** Estrutura do projeto; `Message`; `Response`; `Context`; `Orchestrator`; primeiro fluxo ponta a ponta.
- **Entrega esperada:** Uma mensagem entra no Core e retorna uma resposta.
- **Restrições:** Sem IA, sem memória e sem tools.

### Sprint 2 — Pipeline

- **Estado:** Concluída
- **Pergunta:** O fluxo interno consegue ser organizado em etapas independentes?
- **Missões:** Pipeline; PipelineStep; Context Builder; Response Builder; Logging; tratamento de exceções.
- **Entrega esperada:** Pipeline totalmente funcional.

## Fase 2 — Inteligência Artificial

### Sprint 3 — AI Provider

- **Estado:** Concluída
- **Pergunta:** O AI Engine consegue executar assincronamente uma requisição como Executor, usando um provider injetado e integrando seu `Result` ao fluxo coordenado pelo Orchestrator?
- **Missões:**
  1. Consolidação dos contratos e semântica do AI Engine: request e response textuais, validações, conversão para `Result`, tratamento de erros, modelo assíncrono e limites da primeira implementação.
  2. AI Engine como implementação assíncrona de `Executor`.
  3. Contrato assíncrono de `IAIProvider`, com `async def generate(request: AIProviderRequest) -> AIProviderResponse`, conforme [AI Provider Contracts](../architecture/11-ai-provider-contracts.md).
  4. Adapter do provider OpenAI usando o SDK assíncrono.
  5. Seleção, instanciação e injeção do Adapter pelo Composition Root.
  6. Evolução de `async process(request: Request) -> Response`: integrar ContextBuilder e Pipeline síncronos, chamar o contrato síncrono `select_executor(request, context) -> Executor`, aguardar o Executor, encaminhar `Result` ao ResponseBuilder síncrono e retornar `Response`. Nos testes, um substituto do contrato de seleção retorna o AI Engine enquanto o Decision Engine real não estiver implementado.
  7. ResponseBuilder síncrono recebendo `Result` e produzindo `Response`.
- **Entrega esperada:** O AI Engine executa uma requisição como Executor assíncrono, utilizando um `IAIProvider` injetado pelo Composition Root, converte a resposta normalizada do provider em `Result` e integra-se ao fluxo de execução assíncrono coordenado pelo Orchestrator.

#### Rastreabilidade das decisões da Sprint 3

| ID | Decisão consolidada | Fonte normativa | ADR relacionada | Situação |
|---|---|---|---|---|
| D1 | AI Engine converte `AIProviderResponse` em `Result`; `COMPLETED` gera sucesso somente quando `content` não é `None` e `content.strip()` não é vazio. | [AI Engine](../architecture/04-components/09-ai-engine.md) | [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D2 | Não criar `Interpretation` nem `InterpretationPolicy` obrigatória nesta Sprint. | [AI Engine](../architecture/04-components/09-ai-engine.md) | [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D3 | Não criar `AIGenerationData` nem preencher artificialmente `Result.data`. | [AI Engine](../architecture/04-components/09-ai-engine.md) | [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D4 | `AIProviderRequest` é textual, baseado em sequência não vazia de mensagens `user`/`assistant`; o AI Engine projeta somente `Request.message` (ampliado na Sprint 5 pela [ADR-027](../adr/ADR-027-conversational-memory.md)). | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | — | Consolidada |
| D5 | `AIProviderResponse` normaliza texto opcional e motivo de encerramento; é distinta de `Result`. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md), [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D6 | Primeira implementação suporta somente texto; conteúdo não textual é rejeitado explicitamente. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D7 | Não incluir parâmetros comuns de geração (`temperature`, `top_p`, `max_output_tokens`, `stop_sequences`) nesta Sprint. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | — | Consolidada |
| D8 | Uma geração completa por execução; sem streaming, múltiplas gerações ou fallback. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | — | Consolidada |
| D9 | Adapter traduz erros conhecidos para exceções do contrato; AI Engine converte categorias conhecidas em falha controlada e propaga exceções inesperadas. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | [ADR-023](../adr/ADR-023-execution-and-response-contracts.md), [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md) | Consolidada |
| D10 | Integração mínima via Orchestrator; seleção simulada nos testes pelo mesmo contrato enquanto o Decision Engine real não estiver implementado. | [Orchestrator](../architecture/04-components/05-orchestrator.md) | [ADR-026](../adr/ADR-026-executor-selection-contract.md) | Consolidada |
| D11 | `Executor.execute`, `Orchestrator.process` e `IAIProvider.generate` são assíncronos; seleção, ContextBuilder, Pipeline e ResponseBuilder permanecem síncronos e sequenciais. | [Core Execution Contracts](../architecture/09-core-execution-contracts.md), [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | [ADR-024](../adr/ADR-024-async-core-execution.md) | Consolidada |
| D12 | Validar mensagens e resposta; provider, modelo, credenciais e configuração específica ficam no Adapter, sem defaults comuns inventados. | [AI Provider Contracts](../architecture/11-ai-provider-contracts.md) | — | Consolidada |

### Sprint 4 — Tool Engine

- **Estado:** Concluída
- **Objetivo:** Reconhecer capacidades solicitadas, selecionar o Executor adequado e executar Tools individuais ou sequências de Tools por meio de uma arquitetura desacoplada.
- **Pergunta:** O Tool Engine consegue executar deterministicamente uma capacidade selecionada dentro da estratégia de Tools?
- **Missões:** Tool Engine como implementação de `Executor`; contratos de Tool, `ToolResult`, ParameterSpec e RetryPolicy; Tool Registry e ToolRunner compartilhado; `ToolInvocationPort` para Tools individuais; intenção e CapabilityBinding; ToolFlow linear; ToolResultConverter; integração com `ExecutorSelection` e Composition Root.
- **Entrega esperada:** Tool Engine, selecionado pelo Decision Engine como estratégia, seleciona deterministicamente uma Tool ou ToolFlow linear, executa as capacidades e retorna `Result`. A invocação por `ToolInvocationPort` reutiliza o mecanismo técnico compartilhado e retorna `ToolResult`; regras de domínio permanecem nos Business Modules.
- **Preparação documental:** [Contexto de implementação da Sprint 4](../implementation/sprint-4-tool-engine-implementation-context.md).
- **Registro:** [Sprint 4 — Tool Engine](sprint-04-tool-engine.md), com as entregas por fase, a validação e as pendências.

## Fase 3 — Memória

### Sprint 5 — Memory Provider

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue lembrar da conversa?
- **Missões:** `IMemoryProvider`; `IMemoryRecorder`; Conversation Memory; Context Recovery; persistência inicial InMemory e SQLite; PipelineStep assíncrono de recuperação via Memory Provider; integração do histórico ao AIEngine; gravação do turno após ResponseBuilder; testes de isolamento, ordenação, falhas e atomicidade.
- **Entrega esperada:** Memória conversacional textual funcionando, com persistência por conversa e recuperação limitada.
- **Decisões:** [ADR-019](../adr/ADR-019-memory-retrieval-as-pipeline-step.md), [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md), [ADR-024](../adr/ADR-024-async-core-execution.md) e [ADR-027](../adr/ADR-027-conversational-memory.md).
- **Registro:** [Sprint 5 — Memory Provider](sprint-05-memory-provider.md), com as entregas por etapa, a validação e as pendências.

## Fase 4 — Conhecimento

### Sprint 6 — RAG

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue responder utilizando conhecimento externo?
- **Missões:** Contratos Knowledge; evolução do contrato AI Provider com SYSTEM; ingestão TXT/MD; chunking e índice textual determinístico; Retriever assíncrono; integração sequencial no AIEngine; política de ausência de evidências; segurança, fontes, composição e testes.
- **Entrega esperada:** Primeira resposta utilizando evidências de documentos externos, com origem rastreável e comportamento explícito quando não houver correspondência.
- **Consolidação:** [Consolidação Arquitetural — Sprint 6](../reports/sprint-6/architectural-consolidation.md).
- **Registro:** [Sprint 6 — RAG](sprint-06-rag.md), com as quatro partes, a validação, o checklist e as pendências.
- **ADRs:** [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md) (evolução SYSTEM), [ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md), [ADR-029](../adr/ADR-029-knowledge-integration-in-ai-engine.md), [ADR-030](../adr/ADR-030-knowledge-index-lifecycle.md), [ADR-031](../adr/ADR-031-rag-evidence-policy.md), [ADR-032](../adr/ADR-032-rag-security-and-traceability.md) e [ADR-033](../adr/ADR-033-textual-retrieval-strategy.md).

## Fase 5 — Providers

### Sprint 7 — Data Provider

- **Estado:** Concluída
- **Pergunta:** O domínio consegue acessar dados sem depender da tecnologia?
- **Missões:** Repository específico do domínio; Providers SQLite e InMemory; mapeamento entre registro e modelo; Tool concreta consumidora; testes.
- **Entrega esperada:** Camada de dados desacoplada do Core.
- **Caso de referência:** Consultar pedido por ID, somente para validar a arquitetura; não introduz um domínio de pedidos no produto.
- **Restrições:** Somente leitura; sem transações, ferramenta de migração ou nova dependência.
- **Decisão:** [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md).
- **Registro:** [Sprint 7 — Data Provider](sprint-07-data-provider.md), com o estado das partes, a validação e as limitações.
- **Evolução do planejamento:** A missão original previa um `IDataProvider` e repositórios. A ADR-034 definiu Data Provider como papel arquitetural e o Repository como a porta de dados; o contrato genérico não será criado.

| Parte | Objetivo | Estado |
|---|---|---|
| 1 | Análise arquitetural e levantamento de necessidades | Concluída |
| 2 | Formalização das decisões | Concluída |
| 3 | Contrato: modelo, Repository e exceção da fronteira | Concluída |
| 4 | Extração da conexão SQLite, sem mudança de comportamento | Concluída |
| 5 | Providers SQLite e InMemory | Concluída |
| 6 | Tool concreta, composição e fluxo integrado | Concluída e aprovada |
| 7 | Validação final e documentação | Concluída e aprovada |

## Fase 6 — Comunicação

### Sprint 8 — API

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue ser acessado externamente?
- **Missões:** Adapter HTTP; endpoint Chat; serialização; tratamento de erros.
- **Entrega esperada:** Primeira API funcional.
- **Decisão:** [ADR-035](../adr/ADR-035-http-api-boundary-and-contracts.md).
- **Registro:** [Sprint 8 — API](../reports/sprint-8/audit-findings-tracking.md), com os grupos, a auditoria, a validação e as pendências.
- **Exposição pública:** não autorizada; a API não tem autenticação.

### Sprint 9 — CLI

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue ser utilizado pelo terminal?
- **Missões:** CLI Adapter; entrada; saída; configuração.
- **Entrega esperada:** Assistente funcionando via terminal.
- **Decisão:** [ADR-036](../adr/ADR-036-cli-boundary-and-contracts.md).
- **Registro:** [Sprint 9 — CLI](sprint-09-cli.md), com as implementações, os testes, as limitações e o encerramento.

| Missão | Entrega | Estado |
|---|---|---|
| CLI Adapter | Conversa contínua sobre `IChatService` e a composição existente | Concluída |
| Entrada | Leitura de linhas longas e validação antes de `Message` | Concluída |
| Saída | Apresentação de `Response` com controles neutralizados; registros fora do terminal | Concluída |
| Configuração | Variáveis existentes, `CLI_LOG_PATH` e falhas de inicialização seguras | Concluída |
| Testes | [Suíte completa](sprint-09-cli.md#testes) em Python 3.10.12 e 3.12.3 | Concluída |
| Critérios de aceitação | [Critérios e evidências](sprint-09-cli.md#critérios-de-aceitação) | Atendidos |

### Sprint 10 — Web

- **Estado:** Concluída
- **Pergunta:** O Assist Engine consegue ser utilizado por uma interface web?
- **Missões:** Infraestrutura web; interface mínima; integração e validação.
- **Entrega esperada:** Primeira interface web.
- **Decisão:** [ADR-037](../adr/ADR-037-web-interface-delivery.md).
- **Registro:** [Sprint 10 — Web](sprint-10-web.md), com as entregas, a validação, as limitações e o encerramento com ressalvas.
- **Evolução do planejamento:** A missão original previa um Adapter Web. A ADR-037 definiu a interface como cliente do Adapter HTTP existente; não há outro adapter de chat.
- **Exposição pública:** não autorizada. A aplicação não valida o `Host` ([S10-01](sprint-10-web.md#limitações-conhecidas)) nem tem autenticação.

| Missão | Entrega | Estado |
|---|---|---|
| Infraestrutura web | Arquivos da interface entregues pela aplicação da API, com cabeçalhos de segurança, e incluídos no pacote | Concluída |
| Interface mínima | Conversa em HTML, CSS e JavaScript nativos sobre `POST /v1/chat` | Concluída, com ressalvas |
| Integração e validação | [Suíte completa](sprint-10-web.md#testes) em Python 3.10.12 e 3.12.3, e validação da interface, da API e da CLI | Concluída, com ressalvas |
| Critérios de aceitação | [Critérios e evidências](sprint-10-web.md#critérios-de-aceitação) | Atendidos |

### Sprint 11 — WhatsApp

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue conversar pelo WhatsApp?
- **Missões:** Adapter; Webhook; conversação.
- **Entrega esperada:** Primeira integração oficial.

### Sprint 12 — Telegram

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue conversar pelo Telegram?
- **Missões:** Adapter; Bot; conversação.
- **Entrega esperada:** Integração com Telegram.

## Fase 7 — Evolução

### Sprint 13 — Observabilidade

- **Estado:** Planejada
- **Pergunta:** O sistema consegue ser monitorado?
- **Missões:** Logging estruturado; métricas; tracing.
- **Entrega esperada:** Monitoramento básico.

### Sprint 14 — Novos Providers

- **Estado:** Planejada
- **Missões:** Claude; Gemini; Ollama.
- **Entrega esperada:** Múltiplos modelos suportados.

### Sprint 15 — Plugins

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue ser estendido sem alterar o Core?
- **Missões:** Plugin System; descoberta; registro; carregamento.
- **Entrega esperada:** Primeiro plugin externo.

## Registros das Sprints concluídas

- [Sprint 1 — Core](sprint-01-core.md)
- [Sprint 2 — Pipeline](sprint-02-pipeline.md)
- [Sprint 3 — AI Provider](sprint-03-ai-provider.md)
- [Sprint 4 — Tool Engine](sprint-04-tool-engine.md)
- [Sprint 5 — Memory Provider](sprint-05-memory-provider.md)
- [Sprint 6 — RAG](sprint-06-rag.md)
- [Sprint 7 — Data Provider](sprint-07-data-provider.md)
- [Sprint 8 — API](../reports/sprint-8/audit-findings-tracking.md)
- [Sprint 9 — CLI](sprint-09-cli.md)
- [Sprint 10 — Web](sprint-10-web.md)

Os arquivos individuais registram o escopo e o resultado observado das Sprints concluídas. Este planejamento deve ser atualizado quando o estado das Sprints mudar; novas Sprints só devem receber registros individuais quando forem concluídas.
