# Tool Result Contract

**Status:** Contratos arquiteturais aprovados; implementação pendente  
**Escopo:** resultados técnicos produzidos por Tools

Este documento é a referência principal para `ToolResult` e suas variantes. `ToolResult` pertence ao subsistema de Tools e permanece independente de `Result`, o resultado controlado de uma estratégia do Core descrito em [Core Execution Contracts](09-core-execution-contracts.md).

## 1. ToolResult

`ToolResult` representa o resultado técnico da execução de uma Tool individual. Ele não representa o resultado consolidado de uma estratégia de execução do Core e não deve ser encaminhado diretamente ao Orchestrator ou ao ResponseBuilder.

As variantes aprovadas são `ToolSuccessResult[T]` e `ToolFailureResult`. A estrutura concreta de um tipo base ou união comum, se houver, não está especificada; não se presume um modelo com discriminador compartilhado.

## 2. Variantes

### ToolSuccessResult[T]

Representa a execução técnica bem-sucedida de uma Tool e disponibiliza:

- `data: T | None` — dados tipados opcionais produzidos pela Tool.

Nenhum campo adicional está aprovado nesta definição.

### ToolFailureResult

Representa uma falha técnica ou esperada de invocação da Tool e contém:

- `code` — código da falha;
- `message` — mensagem da falha;
- `retryable` — indica se esta falha específica é elegível para uma nova tentativa. Não declara se a operação é segura para repetição.

Os tipos concretos desses campos e quaisquer campos adicionais não estão especificados neste contrato. A ADR-013 identifica códigos estáveis para falhas esperadas de invocação e validação, incluindo Tool inexistente e parâmetros inválidos.

## 3. Relações entre componentes

### Tool Engine como estratégia do Core

```text
Tool → ToolResult → Tool Engine → Result
```

O Tool Engine interpreta os `ToolResult` de Tools individuais, coordena Tools ou ToolFlows quando selecionado como estratégia pelo Decision Engine e consolida os resultados em um `Result` da estratégia. `ToolResult` não segue diretamente ao Orchestrator ou ao ResponseBuilder.

### Business Module invocando uma Tool

```text
Business Module → ToolInvocationPort → Tool → ToolResult
```

O Business Module recebe e interpreta `ToolResult` conforme suas próprias regras de domínio e produz seu próprio `Result`. A porta retorna `ToolResult`, nunca `Result`; essa chamada técnica não é uma estratégia adicional selecionada pelo Decision Engine.

## 4. Retry

A política de retry pertence ao subsistema compartilhado de Tools e se aplica tanto a chamadas do Tool Engine quanto àquelas feitas por `ToolInvocationPort`. Os critérios aprovados, incluindo a separação entre segurança da operação e elegibilidade da falha, estão na [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md).

Uma nova tentativa exige política habilitada, operação comprovadamente segura para repetição, falha específica elegível e ausência de outra condição de insegurança. Retry fica desabilitado por padrão. Falhas de validação e invocações inválidas não provocam retry, e exceções inesperadas não são automaticamente consideradas recuperáveis. Business Modules não implementam retry próprio.

Em ToolFlows, a tentativa limita-se à etapa que falhou; etapas anteriores concluídas não são repetidas e não há retry automático do fluxo inteiro. A configuração específica da etapa prevalece sobre a configuração da Tool, seguida pelo padrão desabilitado. Configuração não substitui a comprovação de segurança nem a elegibilidade da falha.

## 5. Distinção em relação a Result

| | `ToolResult` | `Result[T]` |
|---|---|---|
| Representa | Resultado técnico de uma Tool individual. | Resultado controlado consolidado de uma estratégia do Core. |
| Produzido por | Tool. | Executor/estratégia do Core. |
| Interpretado por | Tool Engine ou Business Module consumidor. | Orchestrator encaminha por contrato; ResponseBuilder consome `content`; Lifecycle observa resultados relevantes via Decorator/Observer. |
| Retorno/consumidor de porta | Retornado por `ToolInvocationPort`. | Não é retornado pela porta técnica de Tools. |

Uma Tool não produz diretamente `Result`. O Tool Engine converte os resultados técnicos em `Result` para sua estratégia; Business Modules interpretam `ToolResult` e produzem o próprio resultado de negócio.

## 6. Arquitetura-alvo e implementação

As definições deste documento não afirmam implementação existente. O repositório não contém classes para `ToolResult`, `ToolSuccessResult[T]`, `ToolFailureResult`, Tool Engine, Tool Registry ou `ToolInvocationPort` em `system/src/`.

## 7. Pontos pendentes de definição

- Estrutura concreta do tipo base ou união de `ToolResult`.
- Tipos concretos de `ToolFailureResult.code`, `message` e `retryable`.
- Representação da declaração de segurança da Tool, semântica detalhada de `retryable`, limites e temporização das tentativas, origem e armazenamento de configurações, resultado após esgotamento e detalhes internos do mecanismo compartilhado, conforme pendências da [ADR-016](../adr/ADR-016-tool-retry-policy.md).
- Tipos concretos de `ToolSuccessResult[T].data` além da parametrização genérica e sua opcionalidade.
- Campos ou metadados adicionais, caso venham a ser necessários e aprovados.

Não se devem inferir campos extras a partir dos exemplos de falha, mecanismos de retry ou consumidores.

## Referências

- [ADR-006 — Sistema de Tools](../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
