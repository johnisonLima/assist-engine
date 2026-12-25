# Sprint 2 — Pipeline

- **Fase:** 1 — Fundação
- **Estado:** Concluída
- **Pergunta orientadora:** O fluxo interno consegue ser organizado em etapas independentes?

## Objetivo

Introduzir um Pipeline sequencial composto por etapas independentes, com propagação do contexto e tratamento observável de falhas.

## Missões

- Pipeline.
- PipelineStep.
- Context Builder.
- Response Builder.
- Logging.
- Tratamento de exceções.

## Entrega esperada

Pipeline totalmente funcional.

## Resultado alcançado

A implementação executa instâncias de `PipelineStep` em sequência, encaminha o `Context` retornado por cada etapa, registra início, execução, conclusão e falhas, e converte erros de etapa em `PipelineStepError`. O `ContextBuilder` cria um contexto vazio. Os testes existentes cobrem a ordem de execução, a propagação do contexto, a interrupção diante de falhas e um fluxo de integração com um `PipelineStep` de teste.

A entrega é funcional no escopo básico do Pipeline implementado. Há limitações que permanecem para evolução: não existe implementação concreta de `PipelineStep` em `system/src/`; `ResponseBuilder` retorna o próprio `Context` em vez de construir uma `Response`, como prevê a documentação arquitetural; e o Pipeline ainda não está integrado ao Orchestrator. O planejamento original da Sprint chamava a missão de Middleware; após a revisão conceitual, este registro usa `PipelineStep` para a abstração implementada. Middleware permanece um conceito distinto, reservado a uma necessidade futura concreta de interceptação ou composição da execução. Portanto, a Sprint não representa a implementação completa de todos os componentes e fluxos previstos na arquitetura do Assist Engine.

## Evolução posterior — 2026-12-25

O resultado acima descreve a entrega original e foi preservado. A retomada da Sprint tratou as limitações nele registradas:

- O Orchestrator passou a coordenar ContextBuilder e Pipeline, recebidos por construtor, conforme a [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). `process` recebe somente `Message`, pois o `Context` inicial é construído no próprio fluxo.
- O `ResponseBuilder` passou a receber `Result` e produzir `Response` somente a partir de `content`, conforme a [ADR-023](../adr/ADR-023-execution-and-response-contracts.md). Para isso foram introduzidas a estrutura mínima de `Result` e suas quatro variantes, sem `data`, cuja definição está pendente.
- Uma falha no mecanismo de logging não mascara mais a exceção original de um PipelineStep.
- A verificação manual em `system/src/main.py` foi substituída por testes automatizados do Orchestrator.

Permanecem em aberto:

- O ResponseBuilder não está integrado ao Orchestrator: isso depende de um Executor que produza `Result`, fora do escopo desta Sprint. Até lá, o Orchestrator mantém a confirmação textual da Sprint 1 e o `Context` final do Pipeline não tem consumidor.
- Não há PipelineStep concreto em `system/src/`; nenhuma necessidade concreta foi identificada nesta Sprint.
