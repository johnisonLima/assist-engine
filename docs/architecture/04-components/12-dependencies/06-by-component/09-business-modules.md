# Business Modules

---

# Objetivo

Este documento define as dependências permitidas e proibidas dos Business Modules. Seu objetivo é preservar a separação entre as regras de domínio das aplicações e o Core do Assist Engine.

As regras aqui descritas complementam a [documentação do componente](../../10-business-modules.md), especificando seus relacionamentos arquiteturais.

---

# Visão Geral

Os Business Modules concentram regras e decisões de domínio das aplicações construídas sobre o Assist Engine. Eles implementam diretamente o contrato geral `Executor` e podem ser selecionados pelo Decision Engine como estratégias de domínio, sem adaptador intermediário. Cada módulo recebe `Request` e `Context` e produz seu próprio `Result`.

---

# Dependências Permitidas

| Dependência | Tipo | Justificativa |
| --- | --- | --- |
| `Executor` | Contrato implementado | Permitir a seleção do módulo como estratégia de execução de domínio e o retorno de seu `Result` pelo fluxo geral. |
| `ToolInvocationPort` | Contrato | Invocar Tools individuais conhecidas pelo módulo e receber `ToolResult` para aplicar regras de domínio. |
| Componentes pertencentes ao próprio domínio | Direta | Implementar a lógica de negócio. |
| Contratos ou abstrações para recursos de infraestrutura da aplicação | Contrato | Permitir ao módulo utilizar recursos necessários ao domínio sem depender de implementações concretas. |

As implementações concretas de infraestrutura pertencem a adaptadores ou à camada externa apropriada da aplicação; os Business Modules dependem somente das abstrações necessárias. Para acesso a dados, a abstração é o Repository do próprio domínio, conforme a [ADR-034](../../../../adr/ADR-034-data-access-boundary-and-provider-architecture.md). O uso de `ToolInvocationPort` não estabelece dependência com `Tool Engine`, Registry ou implementações concretas de Tools. A porta permite invocar Tools individuais; não permite invocar ToolFlows. O módulo interpreta o `ToolResult` conforme suas regras de domínio. A participação no fluxo geral ocorre pelo contrato `Executor`; a porta continua sendo apenas uma capacidade interna do módulo.

---

# Dependências Proibidas

Os Business Modules não devem depender diretamente dos seguintes componentes do Engine:

| Componente | Motivo |
| --- | --- |
| Communication Layer | A comunicação pertence à infraestrutura do Engine. |
| Adapter Layer | A conversão de formatos pertence ao Engine. |
| Pipeline | O Pipeline prepara o Context; o Request é preparado separadamente pela Application Layer. |
| Orchestrator | A coordenação do fluxo pertence ao Core. |
| Decision Engine | A seleção pertence ao Core e ocorre por `Executor`; o módulo não possui dependência direta do componente. |
| Rule Engine, Tool Engine e AI Engine | Os módulos não devem depender diretamente de implementações desses subsistemas. |
| Response Builder | A construção de resposta pertence ao Engine. |
| Outros Business Modules | Os domínios devem permanecer independentes entre si. |

Em particular, o acesso a Tools ocorre pela `ToolInvocationPort`, sem dependência direta do subsistema ou de implementações concretas.

---

# Comunicação por Contratos

A única relação de invocação de capacidade técnica aprovada para Business Modules neste documento é a porta de invocação de Tools:

```mermaid
flowchart LR
    BusinessModule[Business Module] -.->|implementa| Executor
    BusinessModule --> ToolInvocationPort
    ToolInvocationPort --> ToolResult
```

`ToolInvocationPort.invoke(tool_id, parameters)` recebe o identificador de uma Tool individual e seus parâmetros, e retorna `ToolResult`. A porta não invoca ToolFlows nem retorna `Result`. O Business Module interpreta o resultado técnico segundo as regras do domínio.

Além da capacidade interna de invocar Tools, o Business Module implementa diretamente `Executor`. O contrato não é substituído por `IBusinessModule` nem por um adaptador intermediário.

---

# Restrições Arquiteturais

Os Business Modules devem:

* concentrar as regras de domínio da aplicação;
* manter a lógica de domínio independente das implementações concretas do Engine e de Tools;
* não coordenar o fluxo arquitetural nem construir respostas;
* não estabelecer dependências entre domínios de negócio;
* implementar `Executor` com `async execute(request: Request, context: Context) -> Result`;
* utilizar `ToolInvocationPort` somente para invocar Tools individuais, recebendo `ToolResult`, sem invocar ToolFlows diretamente.

O módulo aplica regras e processos de domínio e produz seu próprio `Result`. O Orchestrator coordena o fluxo por `Executor` e não conhece implementações concretas.

---

# Referências

* [Business Modules](../../10-business-modules.md)
* [Tipos de Dependência](../04-dependency-types.md)
* [Matriz de Dependências](../05-dependency-matrix.md)
* [Core Execution Contracts](../../../09-core-execution-contracts.md)
* [ADR-015 — Business Modules como estratégias de execução](../../../../adr/ADR-015-business-modules-as-executors.md)
* [ADR-013 — Tool Invocation Port](../../../../adr/ADR-013-tool-invocation-port.md)
* [ADR-034 — Data Access Boundary and Provider Architecture](../../../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)
