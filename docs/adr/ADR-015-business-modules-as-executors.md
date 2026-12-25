# ADR-015 — Business Modules como estratégias de execução

**Status:** Aceita
**Data:** 2026-12-03

**Evolução:** A forma síncrona de `Executor` registrada nesta ADR foi substituída pela operação assíncrona aprovada na [ADR-024](ADR-024-async-core-execution.md). A decisão de Business Modules implementarem diretamente o contrato geral e as responsabilidades aqui descritas permanecem vigentes.

## Contexto

Business Modules concentram regras e processos de domínio e podem invocar Tools individuais por meio de `ToolInvocationPort`. A documentação mantinha pendente a relação desses módulos com o contrato geral `Executor`, o que gerava representações divergentes sobre sua seleção pelo Decision Engine e sua participação no fluxo do Core.

É necessário definir essa relação sem confundir a execução estratégica do módulo com a invocação técnica de uma Tool, nem transferir ao módulo responsabilidades de orquestração global.

## Alternativas consideradas

**1. Business Modules não participarem do fluxo global do Core**

Essa opção manteria os módulos apenas como extensões de domínio externas ao fluxo de estratégias do Assist Engine.

**2. Business Modules utilizarem um adaptador intermediário para o contrato `Executor`**

Essa opção introduziria uma camada adicional entre as regras de domínio e o contrato geral de execução.

**3. Business Modules implementarem diretamente `Executor`**

Essa opção permite selecionar módulos de domínio como estratégias sem criar outro contrato de execução ou adaptador.

## Decisão

Business Modules são estratégias de execução selecionáveis pelo Decision Engine e implementam diretamente o contrato geral `Executor`, sem adaptador intermediário. A assinatura é:

```text
async execute(request: Request, context: Context) -> Result
```

O Decision Engine seleciona uma estratégia por meio do contrato `Executor`. O Orchestrator coordena sua execução e recebe o `Result` pelo mesmo contrato, sem conhecer implementações concretas ou detalhes dos domínios.

O Business Module aplica as regras e os processos do domínio sob sua responsabilidade e produz seu próprio `Result`. Quando necessário, pode utilizar `ToolInvocationPort` internamente para invocar Tools individuais. Essa invocação é uma capacidade interna do módulo, não uma estratégia adicional selecionada pelo Decision Engine. A porta não permite invocar ToolFlows diretamente.

Esta decisão mantém as responsabilidades do Decision Engine e do Orchestrator, e as decisões sobre Tools e `ToolInvocationPort`. A assinatura geral assíncrona atual é definida pela ADR-024.

## Fora do escopo

Esta decisão não determina se a implementação Python de `Executor` utilizará ABC, `Protocol` ou outra abordagem. Também não altera os contratos `ToolInvocationPort`, `ToolResult` ou `Result`, nem permite a invocação direta de ToolFlows por Business Modules.

## Consequências

### Positivas

* Business Modules participam do fluxo de execução global por um contrato já existente.
* A seleção de estratégias permanece uniforme e o Orchestrator continua independente das implementações concretas.
* As regras de domínio permanecem nos Business Modules, e a invocação de Tools continua separada da seleção estratégica.

### Custos e limitações

* A aplicação deve fornecer Business Modules compatíveis com `Executor` para que possam ser selecionados.
* Esta decisão aprova a relação arquitetural, mas não afirma que os módulos ou sua integração já estejam implementados.

## Decisões relacionadas

* [ADR-007 — O Core não possui conhecimento sobre domínios de negócio](ADR-007-business-agnostic-core.md)
* [ADR-010 — Tools as Capabilities](ADR-010-tools-as-capabilities.md)
* [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
* [ADR-013 — ToolInvocationPort](ADR-013-tool-invocation-port.md)
* [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)

## Implementação

Esta ADR registra uma decisão arquitetural. Não declara que Business Modules, o contrato geral de execução ou sua integração estejam implementados no código Python.
