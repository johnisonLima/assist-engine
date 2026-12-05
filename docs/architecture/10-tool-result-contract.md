# Tool Result Contract

**Status:** Contratos arquiteturais aprovados; implementação pendente  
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

Falhas controladas durante a execução podem ter `retryable=True` ou `False`, conforme sua natureza. `retryable=True` não comprova que repetir a operação é seguro. A infraestrutura compartilhada de Tools avalia todas as condições da política aprovada na ADR-016; retry permanece desabilitado por padrão.

## 3. Resultados em ToolFlows

Cada etapa produz seu próprio `ToolResult`, associado ao respectivo `step_id` no contexto de execução do ToolFlow. `ToolResult` não possui campos `tool_id` ou `step_id`; em uma invocação individual, o contexto de execução conhece a Tool responsável. Informações de rastreamento e orquestração permanecem fora do contrato do resultado.

O ToolFlow não introduz um terceiro tipo de resultado. Se uma etapa apresentar uma falha, o subsistema de Tools avalia a elegibilidade e as demais condições da política de retry. Caso uma nova tentativa não seja realizada ou as tentativas aplicáveis sejam esgotadas sem sucesso, a execução do ToolFlow é interrompida e retorna o `ToolFailureResult` correspondente à falha final. Etapas anteriores concluídas não são repetidas. Se todas as etapas forem concluídas, o ToolFlow retorna um `ToolSuccessResult` com os dados consolidados. A consolidação é estrutural e segue a configuração do ToolFlow, sem incorporar regras de negócio.

## 4. Relações entre componentes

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

## 5. Retry

A política de retry pertence ao subsistema compartilhado de Tools e se aplica tanto a chamadas do Tool Engine quanto àquelas feitas por `ToolInvocationPort`. Os critérios aprovados, incluindo a separação entre segurança da operação e elegibilidade da falha, estão na [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md).

Uma nova tentativa exige política habilitada, operação comprovadamente segura para repetição, falha específica elegível e ausência de outra condição de insegurança. Retry fica desabilitado por padrão. Falhas de validação e invocações inválidas não provocam retry, e exceções inesperadas não são automaticamente consideradas recuperáveis. Business Modules não implementam retry próprio.

`ToolFailureResult.retryable` expressa somente a elegibilidade daquela falha. A segurança da operação é avaliada independentemente, e a infraestrutura de Tools verifica em conjunto todos os critérios da ADR-016.

Em ToolFlows, a tentativa limita-se à etapa que falhou; etapas anteriores concluídas não são repetidas e não há retry automático do fluxo inteiro. A configuração específica da etapa prevalece sobre a configuração da Tool, seguida pelo padrão desabilitado. Configuração não substitui a comprovação de segurança nem a elegibilidade da falha.

## 6. Distinção em relação a Result

| | `ToolResult` | `Result[T]` |
|---|---|---|
| Representa | Resultado técnico de uma Tool individual. | Resultado controlado consolidado de uma estratégia do Core. |
| Produzido por | Tool. | Executor/estratégia do Core. |
| Interpretado por | Tool Engine ou Business Module consumidor. | Orchestrator encaminha por contrato; ResponseBuilder consome `content`; Lifecycle observa resultados relevantes via Decorator/Observer. |
| Retorno/consumidor de porta | Retornado por `ToolInvocationPort`. | Não é retornado pela porta técnica de Tools. |

Uma Tool não produz diretamente `Result`. O Tool Engine converte os resultados técnicos em `Result` para sua estratégia; Business Modules interpretam `ToolResult` e produzem o próprio resultado de negócio.

## 7. Arquitetura-alvo e implementação

As definições deste documento não afirmam implementação existente. O repositório não contém classes para `ToolResult`, `ToolSuccessResult[T]`, `ToolFailureResult`, Tool Engine, Tool Registry ou `ToolInvocationPort` em `system/src/`.

## 8. Pontos pendentes de definição

- Representação da declaração de segurança da Tool, semântica operacional de retry, limites e temporização das tentativas, origem e armazenamento das configurações e detalhes internos do mecanismo compartilhado permanecem pendentes conforme a [ADR-016](../adr/ADR-016-tool-retry-policy.md).
- Tipos concretos de `ToolSuccessResult[T].data` além de sua parametrização genérica.
- Estrutura concreta usada para representar um valor legítimo `None` quando for necessário distingui-lo da ausência de dados.
- Campos ou metadados adicionais, caso venham a ser necessários e aprovados.

Não se devem inferir campos extras a partir dos exemplos de falha, mecanismos de retry ou consumidores.

## Referências

- [ADR-006 — Sistema de Tools](../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-016 — Política de Retry do Subsistema de Tools](../adr/ADR-016-tool-retry-policy.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
