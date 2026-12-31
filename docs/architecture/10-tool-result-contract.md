# Tool Result Contract

**Status:** Contratos arquiteturais aprovados; implementados em `system/src/core/tools/`

**Escopo:** resultados técnicos produzidos por Tools

Este documento é a referência principal para `ToolResult` e suas variantes. `ToolResult` pertence ao subsistema de Tools e permanece independente de `Result`, o resultado controlado de uma estratégia do Core descrito em [Core Execution Contracts](09-core-execution-contracts.md).

## 1. ToolResult

`ToolResult` representa o resultado técnico da execução de uma Tool individual. Ele não representa o resultado consolidado de uma estratégia de execução do Core e não deve ser encaminhado diretamente ao Orchestrator ou ao ResponseBuilder.

`ToolResult` é a união tipada `ToolSuccessResult[T] | ToolFailureResult`. Não há classe-base obrigatória nem campo discriminador; consumidores identificam o resultado pelo tipo concreto. `ToolResult` permanece independente de `Result`.

## 2. Variantes

### ToolSuccessResult[T]

Representa a execução técnica bem-sucedida de uma Tool e disponibiliza:

- `data: T | None` — dados estruturados opcionais produzidos pela Tool. `None` representa exclusivamente a ausência de dados estruturados. Se `None` for um valor legítimo do tipo de dados, a estrutura usada deve distingui-lo da ausência.

Não possui campo textual `content`. Nenhum campo adicional está aprovado nesta definição.

### ToolFailureResult

Representa uma falha controlada de invocação ou uma falha controlada durante a execução da Tool. Seus campos obrigatórios são:

- `code: str` — código estável para identificação programática e classificação da falha;
- `message: str` — descrição compreensível da falha, destinada aos consumidores técnicos;
- `retryable: bool` — indica se esta falha específica é elegível para uma tentativa adicional. Não declara se a operação é segura para repetição.

`code` e `message` devem ser não vazios. Consumidores identificam e classificam falhas por `code`, nunca interpretando `message` para esse fim. As falhas precisam ser conhecidas, explicitamente identificadas e tratadas pelo contrato da Tool. Exceções inesperadas não são convertidas automaticamente em `ToolFailureResult`; seguem as [regras gerais de resultados e exceções em Core Execution Contracts](09-core-execution-contracts.md#resultados-e-exceções).

`message` não deve ser encaminhada diretamente ao usuário nem conter indiscriminadamente credenciais, senhas, tokens de autenticação, dados pessoais ou sensíveis, ou informação interna cuja exposição represente risco. O Tool Engine interpreta a falha e produz seu próprio `Result`; Business Modules a interpretam segundo suas regras de domínio e produzem seu próprio `Result`. Nenhum consumidor deve presumir que a mensagem seja apropriada para comunicação externa. Aplicam-se as [regras gerais de logging, observabilidade e tratamento na fronteira externa](09-core-execution-contracts.md#resultados-e-exceções).

As falhas controladas incluem:

1. **Falhas de invocação**, anteriores à execução, como Tool inexistente ou parâmetros inválidos.
2. **Falhas durante a execução**, posteriores à validação da invocação, quando uma operação conhecida não pode ser concluída.

Falhas inesperadas permanecem exceções, conforme definido em [Resultados e exceções](09-core-execution-contracts.md#resultados-e-exceções).

Para os códigos de invocação definidos pela ADR-013, retry não é elegível:

| `code` | `retryable` |
|---|---|
| `invocation.tool_not_found` | `False` |
| `invocation.invalid_parameters` | `False` |

Falhas controladas durante a execução podem ter `retryable=True` ou `False`, conforme sua natureza. `retryable=True` indica somente elegibilidade da falha e não comprova que repetir a operação é seguro. A política completa, incluindo o padrão desabilitado, está na [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md).

## 3. Resultados em ToolFlows

Cada etapa produz seu próprio `ToolResult`, associado ao respectivo `step_id` no contexto de execução do ToolFlow. `ToolResult` não possui campos `tool_id` ou `step_id`; em uma invocação individual, o contexto de execução conhece a Tool responsável. Informações de rastreamento e orquestração permanecem fora do contrato do resultado.

O ToolFlow não introduz um terceiro tipo de resultado. A política da ADR-016 determina se uma etapa com falha pode ser tentada novamente. Sem nova tentativa, ou após esgotar as tentativas aplicáveis, a execução é interrompida e retorna o `ToolFailureResult` correspondente à falha final; etapas anteriores concluídas não são repetidas. Se todas as etapas forem concluídas, o ToolFlow retorna o `ToolResult` da etapa declarada em `output_step_id`, ou da última etapa quando não houver saída configurada. Não há agregação automática dos dados das etapas.

## 4. Relações entre componentes

### Tool Engine como estratégia do Core

```text
Tool → ToolResult → Tool Engine → Result
```

O Tool Engine coordena Tools ou ToolFlows quando selecionado como estratégia pelo Decision Engine e passa o `ToolResult` técnico final ao conversor do CapabilityBinding, que produz o `Result` da estratégia. `ToolResult` não segue diretamente ao Orchestrator ou ao ResponseBuilder.

### Business Module invocando uma Tool

```text
Business Module → ToolInvocationPort → Tool → ToolResult
```

O Business Module recebe e interpreta `ToolResult` conforme suas próprias regras de domínio e produz seu próprio `Result`. A porta retorna `ToolResult`, nunca `Result`; essa chamada técnica não é uma estratégia adicional selecionada pelo Decision Engine.

## 5. Retry

Este contrato define `ToolFailureResult.retryable` como elegibilidade da falha, não como autorização ou garantia de segurança para repetir a operação. A política completa do subsistema compartilhado de Tools, aplicável ao Tool Engine e ao `ToolInvocationPort`, está na [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md).

## 6. Distinção em relação a Result

| | `ToolResult` | `Result[T]` |
|---|---|---|
| Representa | Resultado técnico de uma Tool individual. | Resultado controlado consolidado de uma estratégia do Core. |
| Produzido por | Tool. | Executor/estratégia do Core. |
| Interpretado por | Tool Engine ou Business Module consumidor. | Orchestrator encaminha por contrato; ResponseBuilder consome `content`; Lifecycle observa resultados relevantes via Decorator/Observer. |
| Retorno/consumidor de porta | Retornado por `ToolInvocationPort`. | Não é retornado pela porta técnica de Tools. |

Uma Tool não produz diretamente `Result`. O Tool Engine converte os resultados técnicos em `Result` para sua estratégia; Business Modules interpretam `ToolResult` e produzem o próprio resultado de negócio.

## 7. Arquitetura-alvo e implementação

`ToolResult`, `ToolSuccessResult[T]`, `ToolFailureResult`, Tool Registry, ToolRunner, `ToolInvocationPort`, ToolFlowRunner e Tool Engine estão implementados em `system/src/core/tools/`. A única Tool concreta é `OrderLookupTool`, em `system/src/infrastructure/tools/`, caso de referência da [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md). Ela representa o pedido inexistente em `OrderLookupData`, sem usar `data=None`.

## 8. Pontos pendentes de definição

- Tipos concretos de `ToolSuccessResult[T].data` além de sua parametrização genérica.
- Estrutura concreta usada para representar um valor legítimo `None` quando for necessário distingui-lo da ausência de dados.
- Campos ou metadados adicionais, caso venham a ser necessários e aprovados.

A política e os critérios arquiteturais de retry estão definidos na ADR-016 e em sua consolidação técnica da Sprint 4. Estão implementados no ToolRunner.

## 9. Contratos da Sprint 4

`ToolResult` é declarado como alias genérico da união `ToolSuccessResult[T] | ToolFailureResult`, compatível com Python 3.10 por meio de `TypeAlias`, `Union` e `TypeVar`. A anotação `ToolResult[object]` é utilizada pelos contratos de ToolRunner, ToolInvocationPort e ToolResultConverter. A definição de runtime foi verificada no Python 3.10, versão mínima do projeto.

O ToolFlow retorna um `ToolResult` correspondente à etapa de saída configurada ou, quando `output_step_id` não for informado, à última etapa. Não há agregação automática de resultados. Uma falha de resolução de parâmetro interrompe o fluxo e retorna `ToolFailureResult(code="tool_flow.parameter_resolution_failed", retryable=False)`. Falhas técnicas de cada etapa e falhas de resolução permanecem `ToolResult` e passam pelo conversor do CapabilityBinding antes de produzir `Result`.

Falhas anteriores à existência de um `ToolResult` não são artificialmente convertidas em resultado técnico. Ausência/invalidade de intenção e Binding ausente são falhas de estratégia produzidas diretamente pelo Tool Engine como `ControlledFailureResult`, com os códigos `capability.intent_missing`, `capability.invalid_intent` e `capability.binding_not_found`. Ambiguidade de reconhecimento é produzida pelo `AmbiguousIntentExecutor` com `decision.ambiguous_intent`.

| Código | Produtor | Tipo | Retry |
|---|---|---|---|
| `invocation.tool_not_found` | ToolRunner | `ToolFailureResult` | Não |
| `invocation.invalid_parameters` | ToolRunner, ParameterAdapter ou a própria Tool, antes de qualquer I/O | `ToolFailureResult` | Não |
| `tool_flow.parameter_resolution_failed` | ToolFlowRunner | `ToolFailureResult` | Não |
| `orders.lookup_failed` | `OrderLookupTool` | `ToolFailureResult` | Não |
| `capability.intent_missing` | Tool Engine | `ControlledFailureResult` | Não aplicável |
| `capability.invalid_intent` | Tool Engine | `ControlledFailureResult` | Não aplicável |
| `capability.binding_not_found` | Tool Engine | `ControlledFailureResult` | Não aplicável |
| `decision.ambiguous_intent` | AmbiguousIntentExecutor | `ControlledFailureResult` | Não aplicável |

Todos os `ToolResult`, inclusive falhas, são entregues ao `ToolResultConverter` específico do Binding. Falhas anteriores à existência de `ToolResult` retornam diretamente um `Result` controlado. Exceções inesperadas propagam-se e não são convertidas automaticamente.

Não se devem inferir campos extras a partir dos exemplos de falha, mecanismos de retry ou consumidores.

## Referências

- [ADR-006 — Sistema de Tools](../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
