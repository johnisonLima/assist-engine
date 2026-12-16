# Planejamento das Sprints — Assist Engine

Este documento apresenta o planejamento geral do Assist Engine, organizado em sete fases e quinze Sprints. As Sprints 1 e 2 estão concluídas; as Sprints 3 a 15 estão planejadas. O planejamento não define datas ou estimativas.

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

- **Estado:** Planejada
- **Pergunta:** O AI Engine consegue atender uma requisição selecionada pelo Decision Engine usando um provedor de IA?
- **Missões:** AI Engine como implementação de `Executor`; contrato `IAIProvider` (`generate(request: AIProviderRequest) -> AIProviderResponse`), conforme [AI Provider Contracts](../architecture/11-ai-provider-contracts.md); Adapter do provedor OpenAI; seleção, instanciação e injeção do Adapter pelo Composition Root; integração do AI Engine ao fluxo coordenado pelo Orchestrator; testes básicos.
- **Entrega esperada:** AI Engine executa uma requisição selecionada pelo Decision Engine por meio do `IAIProvider` injetado pelo Composition Root e retorna `Result`.

### Sprint 4 — Tool Engine

- **Estado:** Planejada
- **Pergunta:** O Tool Engine consegue executar deterministicamente uma capacidade selecionada dentro da estratégia de Tools?
- **Missões:** Tool Engine como implementação de `Executor`; contrato de Tool e primeira Tool como capacidade técnica atômica; Tool Registry; seleção e execução determinísticas de uma Tool ou ToolFlow linear; `ToolResult`; `ToolInvocationPort` para invocação de Tools individuais por consumidores autorizados; mecanismo compartilhado do subsistema de Tools para validação, execução, retry conforme política aprovada e tratamento de falhas técnicas.
- **Entrega esperada:** Tool Engine, selecionado pelo Decision Engine como estratégia, seleciona deterministicamente uma Tool ou ToolFlow linear, executa as capacidades e retorna `Result`. A invocação por `ToolInvocationPort` reutiliza o mecanismo técnico compartilhado e retorna `ToolResult`; regras de domínio permanecem nos Business Modules.

## Fase 3 — Memória

### Sprint 5 — Memory Provider

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue lembrar da conversa?
- **Missões:** `IMemoryProvider`; Conversation Memory; Context Recovery; persistência inicial; PipelineStep de recuperação de memória usando a abstração de Memory Provider; coordenação do Pipeline pelo Orchestrator.
- **Entrega esperada:** Memória conversacional funcionando.

## Fase 4 — Conhecimento

### Sprint 6 — RAG

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue responder utilizando conhecimento externo?
- **Missões:** Definir a arquitetura, as responsabilidades e os contratos necessários para a capacidade de RAG; implementar a recuperação de conhecimento externo e disponibilizar o contexto recuperado para uso na resposta, conforme as decisões tomadas no planejamento da Sprint.
- **Entrega esperada:** Primeira resposta utilizando documentos externos.

## Fase 5 — Providers

### Sprint 7 — Data Provider

- **Estado:** Planejada
- **Pergunta:** O domínio consegue acessar dados sem depender da tecnologia?
- **Missões:** `IDataProvider`; primeiro Provider; repositórios; mapeamentos; testes.
- **Entrega esperada:** Camada de dados desacoplada do Core.

## Fase 6 — Comunicação

### Sprint 8 — API

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue ser acessado externamente?
- **Missões:** Adapter HTTP; endpoint Chat; serialização; tratamento de erros.
- **Entrega esperada:** Primeira API funcional.

### Sprint 9 — CLI

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue ser utilizado pelo terminal?
- **Missões:** CLI Adapter; entrada; saída; configuração.
- **Entrega esperada:** Assistente funcionando via terminal.

### Sprint 10 — Web

- **Estado:** Planejada
- **Pergunta:** O Assist Engine consegue ser utilizado por uma interface web?
- **Missões:** Adapter Web; interface mínima; integração.
- **Entrega esperada:** Primeira interface web.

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

Os arquivos individuais registram o escopo e o resultado observado das Sprints concluídas. Este planejamento deve ser atualizado quando o estado das Sprints mudar; novas Sprints só devem receber registros individuais quando forem concluídas.
