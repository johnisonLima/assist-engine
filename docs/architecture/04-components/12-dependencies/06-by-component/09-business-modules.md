# Business Modules

---

# Objetivo

Este documento define as dependências permitidas e proibidas dos Business Modules. Seu objetivo é preservar a separação entre as regras de domínio das aplicações e o Core do Assist Engine.

As regras aqui descritas complementam a [documentação do componente](../../10-business-modules.md), especificando seus relacionamentos arquiteturais.

---

# Visão Geral

Os Business Modules concentram regras e decisões de domínio das aplicações construídas sobre o Assist Engine. A relação desses módulos com o contrato geral `Executor` e sua integração ao fluxo do Core permanecem pendentes de formalização. Não se presume que implementem `Executor` ou qualquer contrato alternativo, nem que sejam estratégias diretamente selecionáveis pelo Decision Engine.

---

# Dependências Permitidas

| Dependência | Tipo | Justificativa |
| --- | --- | --- |
| `ToolInvocationPort` | Contrato | Invocar Tools individuais conhecidas pelo módulo e receber `ToolResult` para aplicar regras de domínio. |
| Componentes pertencentes ao próprio domínio | Direta | Implementar a lógica de negócio. |
| Contratos ou abstrações para recursos de infraestrutura da aplicação | Contrato | Permitir ao módulo utilizar recursos necessários ao domínio sem depender de implementações concretas. |

As implementações concretas de infraestrutura pertencem a adaptadores ou à camada externa apropriada da aplicação; os Business Modules dependem somente das abstrações necessárias. O uso de `ToolInvocationPort` não estabelece dependência com `Tool Engine`, Registry ou implementações concretas de Tools. A porta permite invocar Tools individuais; não permite invocar ToolFlows. O módulo interpreta o `ToolResult` conforme suas regras de domínio. Essa decisão não define como Business Modules se relacionam com `Executor` ou com o fluxo geral do Core.

---

# Dependências Proibidas

Os Business Modules não devem depender diretamente dos seguintes componentes do Engine:

| Componente | Motivo |
| --- | --- |
| Communication Layer | A comunicação pertence à infraestrutura do Engine. |
| Adapter Layer | A conversão de formatos pertence ao Engine. |
| Pipeline | A preparação da requisição pertence ao Engine. |
| Orchestrator | A coordenação do fluxo pertence ao Core. |
| Decision Engine | A seleção e a coordenação de estratégias pertencem ao Core; a relação dos Business Modules com essa seleção segue pendente. |
| Rule Engine, Tool Engine e AI Engine | Os módulos não devem depender diretamente de implementações desses subsistemas. |
| Response Builder | A construção de resposta pertence ao Engine. |
| Outros Business Modules | Os domínios devem permanecer independentes entre si. |

Em particular, o acesso a Tools ocorre pela `ToolInvocationPort`, sem dependência direta do subsistema ou de implementações concretas.

---

# Comunicação por Contratos

A única relação de invocação de capacidade técnica aprovada para Business Modules neste documento é a porta de invocação de Tools:

```mermaid
flowchart LR
    BusinessModule[Business Module] --> ToolInvocationPort
    ToolInvocationPort --> ToolResult
```

`ToolInvocationPort.invoke(tool_id, parameters)` recebe o identificador de uma Tool individual e seus parâmetros, e retorna `ToolResult`. A porta não invoca ToolFlows nem retorna `Result`. O Business Module interpreta o resultado técnico segundo as regras do domínio.

Essa relação não define o contrato de execução do próprio Business Module. A relação entre Business Modules e `Executor` continua pendente; não há contrato `IBusinessModule` aprovado para representá-la.

---

# Restrições Arquiteturais

Os Business Modules devem:

* concentrar as regras de domínio da aplicação;
* manter a lógica de domínio independente das implementações concretas do Engine e de Tools;
* não coordenar o fluxo arquitetural nem construir respostas;
* não estabelecer dependências entre domínios de negócio;
* utilizar `ToolInvocationPort` somente para invocar Tools individuais, recebendo `ToolResult`.

Estas restrições não decidem se Business Modules implementam `Executor` nem como participam do fluxo do Core.

---

# Referências

* [Business Modules](../../10-business-modules.md)
* [Tipos de Dependência](../04-dependency-types.md)
* [Matriz de Dependências](../05-dependency-matrix.md)
* [Core Execution Contracts](../../../09-core-execution-contracts.md)
* [ADR-013 — Tool Invocation Port](../../../../adr/ADR-013-tool-invocation-port.md)
