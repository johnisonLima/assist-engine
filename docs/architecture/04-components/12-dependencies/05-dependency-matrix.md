# 5. Matriz Geral de Dependências

Esta matriz resume as dependências arquiteturais permitidas entre os componentes do Assist Engine. Ela representa conhecimento estrutural entre componentes e contratos, não o caminho de uma requisição, chamadas de retorno ou seleção de estratégia em tempo de execução.

Os documentos individuais dos componentes e as ADRs continuam sendo as fontes para responsabilidades e contratos completos. Uma seta no fluxo de execução, por si só, não estabelece uma dependência.

---

# 5.1 Legenda

| Símbolo | Significado |
|---|---|
| ✅ | Dependência direta permitida entre componentes. |
| 🔒 | Dependência permitida por contrato ou modelo, sem conhecimento da implementação concreta. |
| ❌ | Dependência arquitetural não permitida. |
| P | Relação pendente de formalização; não estabelece dependência aprovada. |
| — | Componente da linha em relação a si próprio. |

As colunas identificadas como **contrato** ou **modelo** não representam componentes concretos. `ToolInvocationPort (contrato)` e `ToolResult (contrato)` representam relações distintas; `ToolResult` também é distinto do resultado estratégico `Result`. Da mesma forma, `Response (modelo)` é distinto de `Response Builder (componente)`. Sempre que possível, a comunicação deve ocorrer por contratos.

---

# 5.2 Matriz Geral

As linhas representam o componente consumidor; as colunas representam os componentes, contratos ou modelos dos quais ele depende. A relação é lida da linha para a coluna. Os símbolos indicam dependência arquitetural, não fluxo de dados.

| Componente | Communication | Adapter | Pipeline | Orchestrator | Decision Engine | Rule Engine | Tool Engine | AI Engine | Human Handoff | Business Modules | Executor (contrato) | ToolInvocationPort (contrato) | ToolResult (contrato) | Response (modelo) | Response Builder (componente) | HumanHandoffPort (contrato) | HandoffReferencePort (contrato) | HandoffOperationalControlPort (contrato) |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Communication Layer** | — | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Adapter Layer** | ❌ | — | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ |
| **Pipeline** | ❌ | ❌ | — | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Orchestrator** | ❌ | ❌ | 🔒 | — | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ | 🔒 | ❌ | ❌ | 🔒 | 🔒 | ❌ | ❌ | ❌ |
| **Decision Engine** | ❌ | ❌ | ❌ | ❌ | — | ❌ | ❌ | ❌ | ❌ | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Rule Engine** | ❌ | ❌ | ❌ | ❌ | ❌ | — | ❌ | ❌ | ❌ | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Tool Engine** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | — | ❌ | ❌ | ❌ | 🔒 | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ |
| **AI Engine** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | — | ❌ | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Human Handoff** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | — | ❌ | 🔒 | ❌ | ❌ | ❌ | ❌ | 🔒 | 🔒 | 🔒 |
| **Business Modules** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | — | 🔒 | 🔒 | 🔒 | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Response Builder** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | 🔒 | — | ❌ | ❌ | ❌ |

`Adapter Layer → Response (modelo) = 🔒`: o Adapter consome o contrato/modelo `Response`; não depende do componente ou da implementação de `Response Builder`.

`AI Engine → IKnowledgeRetriever (contrato) = 🔒` é uma dependência opcional aprovada pela ADR-029, sem coluna própria na matriz. No Core, somente o AI Engine pode consumir essa porta. A implementação do Retriever e o índice pertencem a `infrastructure/knowledge/` e são construídos e injetados pela Composition Root; o AI Engine não conhece filesystem, algoritmo de indexação ou mecanismo de busca. Knowledge não depende de Memory, não constitui Executor nem estratégia selecionável e não altera a seleção do Decision Engine. Os contratos estão implementados em `core/knowledge/`; o Retriever concreto, em `infrastructure/knowledge/`.

`Tool concreta → Repository (contrato) = 🔒` e `Provider concreto → Repository (contrato) = 🔒` são as relações de acesso a dados aprovadas pela ADR-034, sem linha nem coluna próprias na matriz, porque Tools concretas e Providers são implementações externas ao Core. O Repository e seus modelos pertencem a `modules/<domínio>/`. Nenhum componente do Core pode depender deles, e o Tool Engine continua conhecendo somente contratos de Tools. As relações estão detalhadas na seção 5.7 e implementadas no caso de referência.

Na Sprint 5, o Orchestrator passa a depender também do contrato `IMemoryRecorder` para coordenar a gravação do turno após o Response Builder. Essa relação é de contrato e não deve ser confundida com dependência direta de IMemoryProvider: somente `ConversationMemoryRecorder` consome a porta IMemoryProvider. O PipelineStep de recuperação de memória também consome IMemoryProvider por contrato, conforme ADR-019 e ADR-027. Essas portas e implementações concretas são resolvidas na Composition Root; o Orchestrator não conhece Provider, infraestrutura ou política por variante de Result.

O `Executor (contrato)` é utilizado pelo Orchestrator e pelo Decision Engine, e implementado pelas estratégias Rule, Tool, AI, Human Handoff e Business Modules. `HumanHandoff` implementa diretamente esse contrato e produz `Result`. O Decision Engine seleciona Human Handoff por meio do contrato geral `Executor`; o Orchestrator coordena sua execução pelo mesmo contrato. A seleção e a coordenação em tempo de execução não criam dependências diretas do Decision Engine ou do Orchestrator com Human Handoff. Business Modules também implementam diretamente esse contrato e produzem seu próprio `Result`; não há adaptador intermediário nem contrato alternativo presumido.

`Business Modules → ToolInvocationPort (contrato) = 🔒` e `Business Modules → ToolResult (contrato) = 🔒` representam a invocação opcional de Tools individuais e o tipo de resultado técnico recebido. `Tool Engine → ToolResult (contrato) = 🔒` representa o consumo do resultado técnico produzido pelas Tools. Nenhum outro componente da matriz consome `ToolInvocationPort` ou `ToolResult` conforme as decisões aprovadas.

`HumanHandoff` consome diretamente `HumanHandoffPort`, `HandoffReferencePort` e `HandoffOperationalControlPort` e coordena o uso dos três contratos como parte da estratégia de transferência. Esse consumo pertence à estratégia e não é delegado à integração do canal nem à Application Layer.

`Human Handoff → HumanHandoffPort (contrato) = 🔒` representa a solicitação da operação externa de transferência ao destino resolvido. A implementação concreta realiza a operação na plataforma correspondente e permanece fora do Core; a matriz não estabelece dependência do Core em relação a essa implementação.

`Human Handoff → HandoffReferencePort (contrato) = 🔒` representa o consumo direto, pela estratégia de Human Handoff, da porta que gerencia as referências externas de transferência; `HumanHandoff` coordena o uso dessas referências durante a transferência. A porta gerencia emissão, validação, consumo e associação segura ao registro de Handoff, e sua implementação permanece fora do Core. A referência de Handoff é distinta da `continuation_reference` e não a substitui; `HandoffReferencePort` não executa a transferência externa nem o controle operacional do canal.

`Human Handoff → HandoffOperationalControlPort (contrato) = 🔒` representa a solicitação de preparação operacional e a comunicação do resultado da transferência. O componente de controle operacional da integração do canal implementa o contrato e é responsável por idempotência e exclusão de concorrência; a matriz não estabelece dependência do Core em relação a essa implementação nem transfere a ela ou ao Adapter o estado operacional.

Os três contratos são independentes entre si: `HumanHandoffPort` solicita a operação externa de transferência, `HandoffReferencePort` gerencia as referências externas e `HandoffOperationalControlPort` estabelece a comunicação com o controle operacional da integração do canal. Nenhum deles executa a operação dos outros nem transfere ao Core, ao Adapter Layer ou ao Interaction Lifecycle o estado operacional do Handoff. `HumanHandoff` é o consumidor direto dos três contratos e coordena seu uso na transferência; esse consumo não é delegado à integração do canal nem à Application Layer. Nenhum outro componente da matriz consome `HumanHandoffPort`, `HandoffReferencePort` ou `HandoffOperationalControlPort` conforme as decisões aprovadas.

---

# 5.3 Interpretação da Matriz

Por exemplo:

```text
Orchestrator → Pipeline (contrato) = 🔒
```

O Orchestrator conhece o contrato do Pipeline para coordenar sua execução. O fluxo de execução Orchestrator → Pipeline não cria uma dependência do Pipeline em relação ao Orchestrator.

```text
Adapter Layer → Response (modelo) = 🔒
Adapter Layer → Response Builder (componente) = ❌
```

O Adapter conhece o modelo `Response` que converte para o formato do canal; não conhece o componente que o construiu.

`P` não deve ser interpretado como permissão nem proibição. Ele registra uma relação arquitetural ainda não formalizada. A dependência opcional aprovada entre Business Modules e `ToolInvocationPort` é descrita na seção 5.4: permite invocar Tools individuais e retorna `ToolResult`, sem dependência direta do Tool Engine ou de implementações concretas.

`ToolResult` representa o resultado técnico de uma Tool individual. O Tool Engine o interpreta e consolida em seu próprio `Result`; o Business Module o interpreta conforme as regras do domínio e produz seu próprio `Result`. `ToolResult` não é encaminhado ao Orchestrator ou ao Response Builder.

---

# 5.4 Dependências por Contrato e Limites de Fluxo

As relações abaixo explicitam contratos e modelos conhecidos. Fluxos de dados ou retornos de execução não são dependências por si só.

| Consumidor | Dependência arquitetural ou limite |
|---|---|
| Communication Layer | Adapter Layer; integração com o canal permanece na infraestrutura de comunicação. |
| Adapter Layer | Communication Layer e modelos internos que adapta, incluindo `Message` e `Response`; entrega mensagem normalizada à Application Layer e não depende diretamente do Pipeline, Orchestrator ou Response Builder. |
| Pipeline | Contratos de seus PipelineSteps e `Context`; não depende do Orchestrator nem do Adapter. No nível interno, o PipelineStep especializado de recuperação de memória utiliza a abstração de Memory Provider aprovada na ADR-005, conforme a ADR-019; a dependência é do PipelineStep, e a implementação concreta do provedor é selecionada pela configuração da aplicação ou Composition Layer. Isso não representa dependência estrutural direta do componente Pipeline com uma implementação concreta de Memory Provider. |
| Orchestrator | Coordena ContextBuilder, Pipeline, Executor/processamento e Response Builder. Seus contratos necessários incluem Pipeline, Decision Engine, `Executor` e Response Builder; modelos `Request`, `Result` e `Response` conforme a coordenação do Core. A coordenação do ContextBuilder não presume dependência direta obrigatória. Na retomada de esclarecimento, recebe da Application Layer o Executor já resolvido e o `Context` preparado; não executa Pipeline nem Decision Engine e não conhece o Composition Catalog, o estado de continuidade ou a pré-validação. |
| Decision Engine | Contrato geral de `Executor`; não conhece as implementações concretas das estratégias nem participa da retomada de esclarecimento, que reutiliza a estratégia original. |
| Rule Engine, Tool Engine, AI Engine e Human Handoff | Implementam diretamente o contrato geral de `Executor` e podem depender dos contratos próprios de cada estratégia; executores não dependem uns dos outros. |
| Tool Engine | Contratos de Tools e modelo `ToolResult`; interpreta os resultados técnicos e os consolida em `Result`. |
| Human Handoff | Implementa diretamente `Executor`; sua seleção pelo Decision Engine e coordenação pelo Orchestrator ocorrem por meio do contrato geral. Consome diretamente `HumanHandoffPort`, `HandoffReferencePort` e `HandoffOperationalControlPort`, coordenando o uso dos três contratos na transferência: `HumanHandoffPort` solicita a operação externa, `HandoffReferencePort` gerencia as referências externas e `HandoffOperationalControlPort` solicita a preparação operacional e comunica o resultado da transferência. As implementações concretas permanecem fora do Core; a de `HandoffOperationalControlPort` pertence ao controle operacional da integração do canal. |
| Business Modules | Implementam diretamente o contrato geral `Executor`, aplicam regras de domínio e produzem `Result`. Podem depender de `ToolInvocationPort` para invocar Tools individuais e interpretar o `ToolResult`; não invocam ToolFlows nem dependem diretamente de implementações do subsistema de Tools. |
| Response Builder | Modelos `Result` e `Response`; utiliza `Result.content` para construir `Response`. |

Business Modules e Human Handoff selecionados pelo Decision Engine retornam seu `Result` ao Orchestrator por `Executor`. Essa integração por contrato não cria dependência direta das estratégias com Orchestrator, Decision Engine ou Response Builder.

**Fluxo, não dependência:** o retorno de `Result` do Executor ao Orchestrator, o encaminhamento de `Result` ao Response Builder, o retorno de `Response` ao chamador e seu transporte pela Application Layer ao Adapter descrevem passagens de dados. Não criam dependências reversas entre os produtores/consumidores desses dados.

**Retomada de esclarecimento:** a Application Layer coordena o estado durável de continuidade, a pré-validação semântica, o claim, a reconstrução de `Context`, a resolução no Composition Catalog e o `ApplicationOutput`. Essas responsabilidades não são adicionadas como dependências internas do Core. O Orchestrator recebe o Executor já resolvido e o contexto preparado; o Lifecycle permanece restrito ao estado operacional e não conhece estratégias, Decision Engine, Composition Catalog, conteúdo da pergunta, payload normalizado ou regras semânticas. A matriz não representa a Application Layer como componente interno do Core.

---

# 5.5 Leitura Arquitetural

A matriz evidencia que:

* a Communication Layer depende do Adapter; a resposta de retorno não cria uma dependência Adapter → Communication;
* o Adapter adapta modelos internos e entrega a mensagem normalizada à Application Layer; não depende do Pipeline nem do Response Builder;
* o Orchestrator coordena ContextBuilder, Pipeline, Executor/processamento e Response Builder; essa coordenação não exige dependência direta entre todos os componentes;
* o Pipeline não depende do Orchestrator, e os PipelineSteps não precisam conhecê-lo;
* Orchestrator e Decision Engine conhecem o contrato geral de `Executor`, sem depender das implementações concretas das estratégias;
* a retomada de esclarecimento não cria dependência do Orchestrator com o Composition Catalog, o estado de continuidade ou a pré-validação: a Application Layer resolve e prepara o Executor, e o Orchestrator coordena somente por contrato;
* o Decision Engine participa apenas da execução inicial; a retomada reutiliza a estratégia original sem nova seleção;
* Decision Engine seleciona Human Handoff por `Executor`, e Orchestrator coordena sua execução pelo mesmo contrato, sem dependência direta da implementação;
* executores permanecem independentes entre si;
* Human Handoff consome diretamente os contratos `HumanHandoffPort`, `HandoffReferencePort` e `HandoffOperationalControlPort` e coordena seu uso na transferência; conhece somente esses contratos, e as implementações, a autoridade sobre bloqueio e o estado operacional permanecem fora do Core, do Adapter Layer e do Interaction Lifecycle;
* Business Modules não possuem dependência direta de Orchestrator, Decision Engine ou Response Builder;
* dependências entre componentes seguem direção única, sem ciclos arquiteturais.

---

# 5.6 Dependências do subsistema de Tools na Sprint 4

A matriz principal registra relações entre componentes arquiteturais. Para os contratos internos do subsistema de Tools, a direção permitida é:

```text
Context → contratos de domínio CapabilityKey / CapabilityIntent
Decision Engine → CapabilityRecognizer, Executor e modelos Request/Context
Tool Engine → CapabilityBindingCatalog, ParameterAdapter, ExecutionTarget,
              ToolRunner, ToolFlowRunner, ToolResultConverter e contratos de Tool
ToolFlowRunner → ToolRunner
ToolRunner → ToolRegistry (contrato) e Tool/ToolResult (contratos)
ToolInvocationPort Adapter → ToolRunner
Business Modules → ToolInvocationPort (contrato) e ToolResult (contrato)
Composition Root → implementações concretas e contratos que compõe
```

Tool Engine e ToolInvocationPort Adapter devem receber a mesma instância de ToolRunner pela composição. Business Modules não dependem de Tool Engine, ToolRegistry, ToolRunner ou ToolFlowRunner. ToolInvocationPort só permite Tools individuais. ToolRegistry não conhece bindings ou flows. ToolFlowRunner não possui Registry; a Composition Root valida antecipadamente que as Tools de cada Flow estão registradas.

Os contratos de `CapabilityKey` e `CapabilityIntent` devem residir em módulo estável de domínio para que Context não dependa de componentes de Tools. `core/domain` não importa Runner, Registry, Binding ou ToolFlow. `ToolResult` permanece distinto de `Result`; ambos só se encontram no ToolResultConverter do Binding, exceto falhas do Tool Engine detectadas antes de existir ToolResult.

## 5.7 Dependências do acesso a dados

A ADR-034 estabelece a direção permitida para o acesso a dados de aplicação:

```text
Tool concreta (infrastructure/tools)     → Repository, modelos e exceção do domínio; contratos de Tools
Adapter e conversor da capacidade        → contratos de Tools; CapabilityKey e Result; dados da Tool
Provider concreto (infrastructure/data)  → Repository, modelos e exceção do domínio; tecnologia de persistência
modules/<domínio>                        → biblioteca padrão e contratos do Core necessários
Adapters SQLite (dados e memória)        → conexão SQLite interna (infrastructure/sqlite_connection.py)
Conexão SQLite interna                   → biblioteca padrão e aiosqlite
Composition Root                         → implementações concretas e contratos que compõe
```

Não são permitidas as relações:

* Core → `modules/<domínio>`;
* `modules/<domínio>` → infraestrutura, tecnologia de persistência ou outro domínio;
* Tool concreta → Provider concreto, conexão ou tecnologia de persistência;
* Provider concreto → Tools, Memory ou Knowledge;
* conexão SQLite interna → adapters, `modules/` ou Core.

Data Provider é o papel exercido pelo Provider concreto, não um contrato genérico. Um Business Module que precise de dados depende do Repository de seu próprio domínio, como abstração de infraestrutura já prevista em [suas dependências](06-by-component/09-business-modules.md).

---

## 5.8 Checklist de Validação

Antes de adicionar uma dependência, recomenda-se verificar:

* A relação representa conhecimento arquitetural ou apenas fluxo de dados?
* Está prevista nesta matriz ou em um contrato aprovado?
* Pode ocorrer por contrato sem acoplar a implementação concreta?
* Respeita a direção das dependências e evita ciclos?
* Preserva as responsabilidades e os limites entre componentes?

Uma relação não prevista nesta matriz não deve ser considerada permitida até que uma decisão arquitetural a estabeleça.

---

# 5.9 Referências

* [Princípios Gerais de Dependência](02-dependency-principles.md)
* [Visão Geral das Dependências](03-dependency-overview.md)
* [Tipos de Dependência](04-dependency-types.md)
* [Fluxo versus Dependência](08-flow-vs-dependency.md)
* [Adapter Layer](../03-adapter-layer.md)
* [Dependências do Adapter Layer](06-by-component/02-adapter-layer.md)
* [Business Modules](../10-business-modules.md)
* [Human Handoff](../../11-human-handoff.md)
* [Dependências do Human Handoff](06-by-component/11-human-handoff.md)
* [Core Execution Contracts](../../09-core-execution-contracts.md)
* [Regras Arquiteturais](../13-architecture-rules.md)
* [ADR-010 — Tools as Capabilities](../../../adr/ADR-010-tools-as-capabilities.md)
* [ADR-013 — Porta de invocação técnica de Tools](../../../adr/ADR-013-tool-invocation-port.md)
* [ADR-014 — Ciclo de Vida das Interações](../../../adr/ADR-014-interaction-lifecycle.md)
* [ADR-015 — Business Modules como estratégias de execução](../../../adr/ADR-015-business-modules-as-executors.md)
* [ADR-017 — Human Handoff](../../../adr/ADR-017-human-handoff.md)
* [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../../../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md)
* [ADR-028 — Contrato e Fronteira da Capacidade Knowledge](../../../adr/ADR-028-knowledge-retrieval-contracts.md)
* [ADR-029 — Integração de Knowledge no AIEngine](../../../adr/ADR-029-knowledge-integration-in-ai-engine.md)
* [ADR-034 — Data Access Boundary and Provider Architecture](../../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)
