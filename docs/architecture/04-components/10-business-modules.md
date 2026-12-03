# Business Modules

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor                       |
| ------------- | --------------------------- |
| Categoria     | Extensão                    |
| Tipo          | Módulo de domínio           |
| Estado        | Estável                     |
| Introduzido   | Architecture v1.0           |
| Depende de    | Contratos do Core           |
| Utilizado por | Integração ao fluxo pendente |

---

# 1. Objetivo

Os Business Modules representam os domínios de negócio das aplicações construídas sobre o Assist Engine.

Seu objetivo é encapsular toda a lógica específica de um domínio, permitindo que o Core permaneça completamente independente das regras da aplicação.

Cada módulo representa um domínio funcional e pode evoluir de forma independente, sem modificar a arquitetura do Assist Engine.

---

# 2. Papel na Arquitetura

Os Business Modules encapsulam regras e processos dos domínios de negócio e implementam diretamente o contrato geral `Executor`, sem adaptador intermediário. Assim, podem ser selecionados pelo Decision Engine e participar do fluxo do Core. Cada módulo utiliza `execute(request: Request, context: Context) -> Result` e produz seu próprio `Result`.

```mermaid
flowchart LR

BusinessModule --> DomainRules["Regras de domínio"]
BusinessModule --> Result["Result próprio"]
```

O módulo produz seu próprio `Result` conforme suas regras de domínio. Este documento não estabelece como esse resultado se integra ao fluxo do Core.

---

# 3. Responsabilidades

Compete exclusivamente aos Business Modules:

* implementar regras específicas do domínio;
* executar casos de uso da aplicação;
* coordenar serviços pertencentes ao domínio;
* aplicar políticas de negócio;
* produzir seu próprio `Result` conforme suas regras de domínio.

Toda regra de negócio deve permanecer encapsulada dentro do módulo correspondente.

---

# 4. Fora do Escopo

Os Business Modules nunca devem:

* coordenar o fluxo arquitetural;
* selecionar estratégias de execução;
* comunicar-se diretamente com canais de comunicação;
* conhecer provedores de IA;
* modificar o funcionamento do Core;
* implementar infraestrutura compartilhada.

Seu foco exclusivo é o domínio de negócio.

---

# 5. Entradas

As entradas para um caso de uso são definidas pela aplicação conforme o domínio. Este documento não estabelece um contrato geral de entrada ou afirma que o módulo recebe diretamente `Request` e `Context` do Orchestrator.

Quando uma Tool individual for necessária, o módulo pode invocá-la pelo `ToolInvocationPort`, sem depender do Tool Engine ou de uma implementação concreta. A porta retorna `ToolResult`, não `Result` nem ToolFlow. O Business Module interpreta esse resultado técnico conforme suas regras de domínio e produz seu próprio `Result`.

---

# 6. Saídas

Após aplicar suas regras de domínio, o módulo produz seu próprio `Result`. A integração desse resultado ao fluxo geral do Core permanece pendente de formalização.

---

# 7. O Conceito de Domínio

Um Business Module representa um domínio funcional completo.

Exemplos:

* Agenda;
* CRM;
* Financeiro;
* Pedidos;
* Estoque;
* Atendimento;
* Catálogo de Produtos.

Cada módulo possui autonomia para organizar sua estrutura interna. A existência de um contrato geral comum ou de um contrato específico para esses módulos permanece pendente; este documento não estabelece nenhum deles.

---

# 8. Estrutura Interna

A organização interna de um Business Module não faz parte da arquitetura do Assist Engine.

Cada módulo pode conter elementos como:

* entidades;
* casos de uso;
* serviços de domínio;
* repositórios;
* validações;
* políticas;
* objetos de valor.

Essa estrutura pertence exclusivamente ao domínio da aplicação.

O Core permanece completamente independente dessa organização.

---

# 9. Independência do Core

O Assist Engine nunca possui conhecimento sobre os domínios de negócio.

```mermaid
flowchart LR

BusinessModule --> DomainRules["Regras e serviços do domínio"]
```

As implementações dos domínios pertencem à aplicação. A relação contratual entre esses módulos e o Core permanece pendente de formalização.

Essa separação garante que o Assist Engine permaneça reutilizável em qualquer domínio.

---

# 10. Dependências Permitidas

Os Business Modules podem conhecer:

* o contrato geral `Executor`, que implementam para participar como estratégia de execução;
* contratos do Core necessários às capacidades que utilizam, incluindo `ToolInvocationPort` quando aplicável;
* serviços pertencentes ao domínio;
* infraestrutura específica da aplicação.

Essas dependências permanecem restritas ao domínio representado pelo módulo.

---

# 11. Dependências Proibidas

Os Business Modules não devem conhecer implementações concretas destes componentes:

* canais de comunicação;
* Pipeline;
* Decision Engine;
* Orchestrator;
* Response Builder;
* implementações concretas de outros módulos.

A comunicação entre módulos deve ocorrer por contratos bem definidos, evitando acoplamento entre domínios.

---

# 12. Ciclo de Vida

Os Business Modules participam no fluxo global como estratégias de domínio que implementam `Executor`. O contrato não transfere a coordenação global ao módulo; o Orchestrator continua coordenando por abstrações.

```mermaid
sequenceDiagram

participant BusinessModule

BusinessModule->>BusinessModule: Aplica regras de domínio

BusinessModule->>BusinessModule: Produz seu próprio Result
```

O destino e o encaminhamento desse `Result` no fluxo do Core não são definidos aqui.

---

# 13. Regras Arquiteturais

Os Business Modules devem obedecer às seguintes regras:

* representar exatamente um domínio de negócio;
* encapsular toda a lógica pertencente ao domínio;
* comunicar-se com o Core apenas por contratos;
* nunca alterar o fluxo arquitetural;
* nunca conhecer canais de comunicação;
* permanecer independentes entre si.

Essas regras preservam a modularidade e evitam o acoplamento entre domínios.

---

# 14. Possíveis Evoluções

A arquitetura permite diversas evoluções para os Business Modules.

Entre elas:

* novos domínios de negócio;
* módulos carregados dinamicamente;
* versionamento de módulos;
* módulos distribuídos;
* módulos desenvolvidos por terceiros;
* catálogo de módulos reutilizáveis.

Essas evoluções não alteram a responsabilidade principal do componente.

---

# 15. Relação com os Demais Executores

Os Business Modules representam regras de domínio da aplicação; não são capacidades técnicas do subsistema de Tools.

Enquanto:

* o Rule Engine executa regras determinísticas;
* o Tool Engine seleciona e coordena capacidades do sistema;
* o AI Engine executa capacidades de linguagem natural;

os Business Modules executam regras específicas do domínio da aplicação.

Essa distinção de responsabilidades não altera o contrato geral `Executor`: Business Modules o implementam diretamente e produzem seu próprio `Result`. A invocação de Tools individuais via `ToolInvocationPort` permanece uma capacidade interna do módulo, não uma estratégia adicional; ToolFlows não podem ser invocados diretamente pela porta.

---

# 16. Considerações Finais

Os Business Modules representam o ponto de extensão do Assist Engine para diferentes domínios de negócio.

Ao isolar toda a lógica específica da aplicação em módulos independentes, a arquitetura preserva um Core pequeno, desacoplado e reutilizável.

Esse princípio estabelece uma clara separação entre o motor de conversação e as regras de negócio das aplicações construídas sobre ele, permitindo que ambos evoluam de forma independente e mantendo o Assist Engine fiel ao seu objetivo de ser uma plataforma genérica para desenvolvimento de assistentes inteligentes.

## Referências

- [ADR-010 — Tools como capacidades](../../adr/ADR-010-tools-as-capabilities.md)
- [ADR-013 — Porta de invocação técnica de Tools](../../adr/ADR-013-tool-invocation-port.md)
- [ADR-015 — Business Modules como estratégias de execução](../../adr/ADR-015-business-modules-as-executors.md)
- [Core Execution Contracts](../09-core-execution-contracts.md)
