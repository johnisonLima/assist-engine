# Response Builder

**Versão:** 1.0

**Status da especificação arquitetural:** Estável

---

# Resumo

| Item          | Valor                                    |
| ------------- | ---------------------------------------- |
| Categoria     | Core                                     |
| Tipo          | Componente                               |
| Estado da especificação | Estável                         |
| Introduzido   | Architecture v1.0                        |
| Depende de    | `Result` e `Response`                   |
| Utilizado por | Orchestrator                             |

---

O status estável refere-se à especificação arquitetural, conforme a [ADR-023 — Contratos de execução e construção de Response](../../adr/ADR-023-execution-and-response-contracts.md). O contrato aprovado é `build(result: Result[T]) -> Response`; o Response Builder utiliza somente `Result.content`. A implementação atual segue esse contrato, sem o parâmetro genérico `T`, e ainda não está integrada ao Orchestrator, pois não há Executor.

# 1. Objetivo

O Response Builder é o componente responsável por transformar o resultado produzido pelos executores em uma resposta padronizada do Assist Engine.

Seu objetivo é estabelecer um único contrato de saída para o Core, garantindo que todas as respostas produzidas pelo sistema possuam uma representação uniforme, independentemente da estratégia de execução utilizada.

O Response Builder representa o ponto final do processamento interno de uma requisição.

---

# 2. Papel na Arquitetura

O Response Builder encerra o fluxo do Core.

```mermaid
flowchart LR

Executor --> Result
Result --> Orchestrator
Orchestrator --> ResponseBuilder
ResponseBuilder -->|Response| Caller[Chamador]
```

Independentemente do executor responsável pelo processamento, o Response Builder recebe o `Result` encaminhado pelo Orchestrator e retorna a `Response` ao seu chamador. A Application Layer associa os metadados de continuidade por contrato de saída separado e transporta a saída até o Adapter. O contrato concreto permanece indefinido.

---

# 3. Responsabilidades

Seu contrato é `build(result: Result[T]) -> Response`. Compete exclusivamente ao Response Builder:

* receber `Result` produzido pela estratégia de execução;
* utilizar exclusivamente `Result.content` para construir uma `Response` padronizada;
* garantir consistência entre todas as respostas produzidas pelo Core;
* retornar a resposta padronizada ao chamador.

O Response Builder não interpreta regras de negócio, não inspeciona o tipo concreto de `Result` e não interpreta `Result.data`.

---

# 4. Fora do Escopo

O Response Builder nunca deve:

* executar regras de negócio;
* interpretar linguagem natural;
* comunicar-se com modelos de IA;
* executar ferramentas;
* receber ou interpretar `ToolResult`;
* acessar ToolFlows ou dados de execução;
* selecionar estratégias;
* coordenar o fluxo arquitetural;
* converter respostas para formatos específicos de canais.

Essas responsabilidades pertencem a outros componentes da arquitetura.

---

# 5. Entradas

O Response Builder recebe exclusivamente `Result[T]`, não `ToolResult`. Quando um Business Module é selecionado como estratégia, implementa `Executor` e retorna seu `Result` pelo Orchestrator, conforme [Core Execution Contracts](../09-core-execution-contracts.md) e [ADR-015](../../adr/ADR-015-business-modules-as-executors.md).

Seu único compromisso é construir uma `Response` utilizando `Result.content`; ele não interpreta `SuccessResult`, `NegativeResult`, `NeedsInputResult` ou `ControlledFailureResult` nem decide como tratá-los.

---

# 6. Saídas

O Response Builder produz exclusivamente um objeto Response.

Esse objeto representa o contrato oficial de saída do Core e é retornado ao chamador do Response Builder. A Application Layer associa os metadados de continuidade por contrato de saída separado e encaminha a saída ao Adapter; a estrutura concreta desse contrato permanece indefinida.

---

# 7. O Contrato de Saída do Core

O Assist Engine estabelece que apenas o Response Builder é responsável por produzir uma Response.

```mermaid
flowchart LR

RuleEngine

ToolEngine

AIEngine

BusinessModules[Business Modules]

HumanHandoff[Human Handoff]

RuleEngine --> Result

ToolEngine --> Result

AIEngine --> Result

BusinessModules --> Result

HumanHandoff --> Result

Result --> Orchestrator

Orchestrator --> ResponseBuilder

ResponseBuilder --> Response
```

Essa separação garante que todos os executores permaneçam focados exclusivamente em resolver suas respectivas responsabilidades.

---

# 8. Independência dos Executores

O Response Builder não possui conhecimento sobre o funcionamento interno dos executores.

Ele conhece apenas `Result` e utiliza exclusivamente seu campo `content`.

Essa característica permite adicionar novos executores sem necessidade de alterar o Response Builder.

A única exigência arquitetural é que a estratégia encaminhada pelo Orchestrator produza `Result` conforme o contrato geral definido pelo Core.

---

# 9. Dependências Permitidas

O Response Builder pode conhecer:

* modelos internos de Result;
* modelo Response;
* contratos de saída do Core;
* componentes auxiliares relacionados à construção da resposta.

Essas dependências permanecem restritas ao processo de padronização da resposta.

---

# 10. Dependências Proibidas

O Response Builder nunca deve conhecer diretamente:

* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules;
* canais de comunicação;
* provedores de IA;
* infraestrutura de transporte.

Seu papel limita-se exclusivamente à construção da Response.

---

# 11. Ciclo de Vida

O Response Builder participa apenas do encerramento do processamento interno.

```mermaid
sequenceDiagram

participant Orchestrator

participant ResponseBuilder

Orchestrator->>ResponseBuilder: Result
ResponseBuilder-->>Orchestrator: Response
```

Após construir a Response, sua participação é encerrada.

---

# 12. Regras Arquiteturais

O Response Builder deve obedecer às seguintes regras:

* produzir sempre uma Response padronizada;
* nunca alterar a estratégia utilizada pelo executor;
* nunca executar lógica de negócio;
* nunca conhecer canais de comunicação;
* nunca depender de implementações concretas dos executores.

Essas regras preservam o desacoplamento entre o Core e a infraestrutura.

---

# 13. Relação com os Executores

Os executores resolvem problemas.

O Response Builder constrói respostas.

Essa distinção representa um dos princípios fundamentais da arquitetura do Assist Engine.

Nenhum executor deve produzir diretamente uma Response.

Toda resposta enviada ao usuário deve ser construída exclusivamente pelo Response Builder.

---

# 14. Possíveis Evoluções

A arquitetura permite diversas evoluções para o Response Builder.

Entre elas:

* composição de múltiplos elementos de resposta;
* suporte a respostas multimodais;
* enriquecimento de metadados;
* padronização internacionalizada;
* políticas de formatação;
* templates reutilizáveis;
* suporte a respostas parciais.

Essas evoluções não alteram a responsabilidade principal do componente.

---

# 15. Relação com o Adapter Layer

O Response Builder representa a fronteira final do Core.

Após produzir uma Response padronizada, toda responsabilidade retorna à infraestrutura.

O Adapter Layer passa então a converter essa Response para o formato esperado pelo canal de comunicação.

Essa separação garante que o Core permaneça completamente independente das tecnologias utilizadas pelos canais.

---

# 16. Considerações Finais

O Response Builder estabelece o contrato oficial de saída do Assist Engine.

Ao centralizar a construção das respostas em um único componente, a arquitetura elimina duplicações, reduz acoplamentos e garante consistência entre todas as estratégias de execução.

Essa abordagem reforça um dos princípios fundamentais do projeto: os executores existem para produzir resultados; somente o Response Builder é responsável por transformá-los na resposta que será enviada ao usuário.

O contrato principal de `Result` e a assinatura do Response Builder estão definidos em [Core Execution Contracts](../09-core-execution-contracts.md).
