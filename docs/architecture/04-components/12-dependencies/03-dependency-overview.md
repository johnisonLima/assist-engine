# 3. Visão Geral das Dependências

Esta seção apresenta uma visão consolidada das dependências arquiteturais do Assist Engine.

Seu objetivo é demonstrar como os componentes se relacionam entre si, evidenciando a direção permitida das dependências e a separação existente entre infraestrutura, Core, serviços e extensões.

As relações apresentadas representam **dependências arquiteturais**, e não chamadas de métodos, troca de mensagens ou detalhes de implementação.

---

# 3.1 Mapa Geral de Dependências

O diagrama abaixo apresenta a direção permitida das dependências entre os principais componentes da arquitetura.

```mermaid
flowchart LR

subgraph Infrastructure["Infraestrutura"]

Communication[Communication Layer]

Adapter[Adapter Layer]

Pipeline[Pipeline]

end

subgraph Core

Orchestrator[Orchestrator]

Decision[Decision Engine]

Response[Response Builder]

end

subgraph Executors

Rule[Rule Engine]

Tool[Tool Engine]

AI[AI Engine]

end

subgraph ApplicationExtensions["Extensões da aplicação"]

Business["Business Modules"]

end

Communication --> Adapter

Adapter --> Application

Orchestrator -->|contrato| Pipeline

Orchestrator --> IDecisionEngine["Contrato de Decision Engine"]
Orchestrator --> ExecutorContract["Contrato geral de Executor"]
Orchestrator --> ResponseBuilder["Contrato de Response Builder"]
Decision --> ExecutorContract
Business -.->|implementa| ExecutorContract
Tool --> ToolContracts["Contratos do subsistema de Tools"]
Business -.-> ToolInvocationPort
AI --> AIProviderContract["Contrato de AI Provider"]
```

As setas de contrato não representam chamadas obrigatórias entre implementações concretas. Business Modules são extensões de domínio que implementam `Executor` e podem ser selecionados pelo Decision Engine, conforme [ADR-015](../../../adr/ADR-015-business-modules-as-executors.md); a relação tracejada identifica essa implementação do contrato. A seta tracejada para `ToolInvocationPort` representa uma capacidade interna opcional para invocar Tools individuais.

O Orchestrator coordena também a participação do ContextBuilder no fluxo inicial. Essa relação de coordenação não é representada como dependência estrutural obrigatória; a coordenação não exige dependências diretas entre todos os componentes.

---

# 3.2 Direção das Dependências

Uma característica fundamental do Assist Engine é que as dependências possuem direção única.

Nenhum componente pode estabelecer dependências que retornem para componentes anteriores do fluxo arquitetural.

Por exemplo:

```text
Communication
        │
        ▼
Adapter
        │
        ▼
Pipeline

Orchestrator ── contrato ──▶ Pipeline
```

é permitido.

Entretanto:

```text
Pipeline
        │
        ▼
Communication
```

representa uma inversão da arquitetura e não é permitido.

Essa regra elimina dependências circulares e preserva a organização da solução.

---

# 3.3 Agrupamento Arquitetural

As dependências respeitam também os limites entre as categorias arquiteturais.

```mermaid
flowchart LR

Infrastructure["Infraestrutura"]

Core["Core"]

Executors["Estratégias de execução"]

Extensions["Extensões da aplicação"]
```

Essas categorias possuem responsabilidades e limites próprios. O agrupamento não afirma uma dependência direta entre categorias nem uma integração de Business Modules ao fluxo de execução.

As dependências nunca devem violar esses limites.

---

# 3.4 Independência entre Executores

Rule Engine, Tool Engine e AI Engine representam estratégias independentes de processamento.

Por esse motivo, eles não estabelecem dependências entre si.

```mermaid
flowchart LR

Rule

Tool

AI

```

Não existem relações como:

* Rule Engine → Tool Engine
* Tool Engine → AI Engine

O Decision Engine seleciona uma estratégia por meio do contrato geral `Executor` e retorna `ExecutorSelection`, contendo o Executor e o Context resultante da seleção. O Executor selecionado recebe `Request` e o Context retornado, executa sua responsabilidade assincronamente e devolve `Result` ao Orchestrator, que aguarda a execução. A sequência permanece serial.

Business Modules concentram regras de domínio, implementam diretamente `Executor` e podem invocar Tools individuais por `ToolInvocationPort`. Essa invocação é interna à estratégia e não constitui uma seleção adicional.

Essa independência permite que novas estratégias sejam adicionadas sem impactar as já existentes.

---

# 3.5 Fluxo de execução e dependências

O fluxo de execução abaixo é distinto do mapa de dependências:

```mermaid
flowchart LR
    Orchestrator["Orchestrator async"] -->|select_executor(Request, Context), síncrono| DecisionEngine["Decision Engine"]
    DecisionEngine -->|retorna ExecutorSelection| Executor["Executor + Context"]
    Executor --> Result
    Result --> Orchestrator
    Orchestrator -->|chamada síncrona após await| ResponseBuilder["Response Builder"]
```

As comunicações entre componentes ocorrem pelos contratos necessários. O fluxo não implica dependências entre estratégias. Business Modules selecionados recebem `Request` e `Context` por `Executor` e devolvem seu `Result` ao Orchestrator pelo mesmo contrato.

---

# 3.6 Comunicação por Contratos

Embora o diagrama apresente dependências entre componentes, a comunicação ocorre preferencialmente por contratos.

Por exemplo:

```text
Orchestrator
        │
        ▼
IDecisionEngine
```

e não:

```text
Orchestrator
        │
        ▼
DecisionEngineImpl
```

O mesmo princípio aplica-se a:

* AI Providers;
* Tools;
* PipelineSteps;
* demais extensões da arquitetura.

Business Modules podem depender de `ToolInvocationPort` para invocar Tools individuais, sem depender diretamente da implementação do Tool Engine.

Essa abordagem reduz o acoplamento e facilita substituições futuras.

---

# 3.7 Fronteiras Arquiteturais

A arquitetura do Assist Engine estabelece fronteiras bem definidas entre seus grupos de componentes.

```mermaid
flowchart LR

External["Mundo Externo"]

Communication

Adapter

Core

Executors

External --> Communication

Communication --> Adapter

Adapter --> Core

Core --> Executors
```

As setas representam fronteiras de agrupamento, não dependência direta de uma implementação ou seleção de estratégia.

Nenhum componente pode ultrapassar essas fronteiras ignorando os contratos definidos pelo sistema.

---

# 3.8 Evolução das Dependências

O mapa de dependências apresentado nesta seção representa a estrutura arquitetural da versão 1.0 do Assist Engine.

Novos componentes poderão ser incorporados futuramente.

Entretanto, qualquer evolução deverá preservar os princípios definidos neste documento, especialmente:

* direção única das dependências;
* ausência de dependências circulares;
* comunicação por contratos;
* independência do Core;
* responsabilidade única dos componentes.

Esses princípios garantem que a arquitetura possa evoluir continuamente sem comprometer sua organização ou aumentar o acoplamento entre seus componentes.

Os contratos gerais de execução e de resultados de Tools estão detalhados em [Core Execution Contracts](../../09-core-execution-contracts.md) e [Tool Result Contract](../../10-tool-result-contract.md).
