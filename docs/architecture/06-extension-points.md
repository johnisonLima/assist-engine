# Extension Points

## Objetivo

O Assist Engine foi projetado para evoluir por extensão, permitindo que novas capacidades sejam incorporadas sem modificar seu Core.

Este documento identifica os principais pontos de extensão da arquitetura e define como novos comportamentos podem ser adicionados preservando os princípios de baixo acoplamento, comunicação por contratos e independência tecnológica.

Cada ponto de extensão representa uma capacidade arquitetural que pode receber novas implementações ao longo da evolução da plataforma.

---

# Visão Geral

A arquitetura disponibiliza diversos pontos de extensão distribuídos ao longo do fluxo de processamento.

```mermaid
flowchart LR

Communication --> Adapter --> ApplicationLayer[Application Layer] --> Orchestrator
Orchestrator -. coordena .-> ContextBuilder
ContextBuilder -->|Context inicial| Orchestrator
Orchestrator -->|Context| Pipeline --> PipelineSteps[PipelineSteps sequenciais]
Pipeline -->|Context final| Orchestrator
Orchestrator[Orchestrator async] --> Decision[Decision Engine síncrono] --> Executor[Executor async] --> Result
Result --> Orchestrator --> ResponseBuilder --> Response

Pipeline -.-> PipelineStep

Executor -.-> Tool

Executor -.-> AIProvider

```

As setas tracejadas representam coordenação do fluxo. As setas sólidas `ContextBuilder → Orchestrator` e `Pipeline → Orchestrator` representam exclusivamente o retorno ou fluxo de dados (`Context` inicial e final); não representam dependência arquitetural desses componentes em relação ao Orchestrator. O Pipeline não conhece nem depende do Orchestrator; executa os Steps sequencialmente e propaga o Context retornado. Os PipelineSteps não precisam conhecer o Orchestrator. A forma concreta de composição do ContextBuilder permanece pendente.

Cada extensão é incorporada por meio de contratos definidos pelo Core.

A retomada de esclarecimentos acrescenta pontos de extensão próprios — pré-validação semântica, Composition Catalog, reconstrução de contexto, estado durável de continuidade e saídas da Application Layer — sem alterar o contrato geral `Executor` nem o caminho de execução inicial.

---

# PipelineSteps

O Pipeline pode ser expandido pela adição de novos PipelineSteps.

Cada `PipelineStep` representa uma única responsabilidade técnica e participa da preparação e transformação do `Context` de execução.

Exemplos:

* autenticação;
* validação;
* enriquecimento do contexto;
* auditoria;
* métricas.

A inclusão de novos `PipelineStep`s não altera o funcionamento dos demais componentes.

---

# Decision Policies

O Decision Engine pode evoluir pela inclusão de novas políticas de decisão.

Essas políticas definem os critérios utilizados para selecionar a estratégia de execução mais adequada na execução inicial.

Novas políticas podem ser adicionadas sem modificar o mecanismo de coordenação do Core.

---

# Executors

A arquitetura permite incorporar novas estratégias de execução.

O contrato geral de execução está definido em [Core Execution Contracts](09-core-execution-contracts.md), sua fonte principal, e formalizado pela [ADR-023 — Contratos de execução e construção de Response](../adr/ADR-023-execution-and-response-contracts.md), com a assinatura evoluída pela [ADR-024 — Modelo de execução assíncrona do Core](../adr/ADR-024-async-core-execution.md). O contrato é `async execute(request: Request, context: Context) -> Result`.

O Orchestrator aguarda o Executor e chama o ResponseBuilder síncrono depois de sua conclusão; essa sequência não representa concorrência ou paralelismo.

Na execução inicial, ele obtém `ExecutorSelection` pelo contrato síncrono `select_executor(request, context) -> ExecutorSelection`, conforme a [ADR-026](../adr/ADR-026-executor-selection-contract.md). O objeto contém exatamente um Executor e o Context resultante da seleção. O Orchestrator encaminha ambos sem interpretar a intenção transportada. O Decision Engine completo permanece uma implementação separada.

Exemplos:

* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules que implementam `Executor`;
* Human Handoff;
* futuros executores especializados.

O Orchestrator permanece independente da quantidade ou do tipo de executores existentes.

Business Modules e Human Handoff implementam diretamente o contrato geral `Executor`, conforme [ADR-015](../adr/ADR-015-business-modules-as-executors.md) e [ADR-017](../adr/ADR-017-human-handoff.md), respectivamente. O contrato não expõe implementações concretas ao Orchestrator.

---

# Pré-validação Semântica

Estratégias que possam retornar `NeedsInputResult` devem oferecer uma capacidade de pré-validação semântica, independente do contrato geral `Executor`.

Essa capacidade determina se uma resposta de esclarecimento é válida para a etapa atual, pode produzir payload normalizado e orientações para nova tentativa e não executa a estratégia, não consome a interação e não altera o estado do Lifecycle. A Application Layer verifica sua disponibilidade e compatibilidade antes de permitir a continuidade.

As regras semânticas pertencem à estratégia; a capacidade é registrada e resolvida pelo Composition Catalog. A decisão está na [ADR-020](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md) e a operação em [Interaction Lifecycle](08-interaction-lifecycle.md).

---

# Composition Catalog

O Composition Catalog é o ponto de extensão que associa uma chave lógica estável de estratégia a uma composição coerente de recursos:

* Executor já decorado;
* capacidade de pré-validação semântica;
* recursos de reconstrução de contexto, quando necessários;
* versão do contrato da estratégia.

O Composition Root aplica os Decorators durante a composição da aplicação. O catálogo não usa nomes de classes Python como identificadores persistentes e verifica a compatibilidade de versões antes da retomada. A Application Layer resolve o Executor decorado; o Orchestrator não conhece o catálogo. Estratégias concretas permanecem substituíveis por novas entradas de composição.

---

# Reconstrução de Contexto

A retomada reconstrói o `Context` necessário à execução a partir do estado de continuidade e dos recursos registrados no Composition Catalog. A reconstrução pertence à Application Layer e não reexecuta o Pipeline.

O `Context` reconstruído continua sendo transitório e imutável, restrito a uma execução. Ele não incorpora o estado durável de continuidade nem o payload normalizado, que permanece em contexto específico da estratégia.

---

# Estado Durável de Continuidade

O estado durável de continuidade é mantido pela Application Layer e contém somente os dados necessários para recuperar a estratégia original, identificar a etapa pendente e reconstruir o contexto. Ele não duplica `Request`, `Context`, histórico conversacional ou resultados temporários de Tools.

O estado identifica sua versão de schema e a versão do contrato da estratégia. O Lifecycle mantém apenas o `execution_reference` como referência opaca. A tecnologia de armazenamento, o schema físico e a política de retenção permanecem abertos.

---

# Saídas da Application Layer

A Application Layer utiliza o contrato `ApplicationOutput` para entregar ao Adapter duas categorias distintas:

* `Response`, produzida exclusivamente pelo ResponseBuilder a partir de um `Result`; pode ser acompanhada de metadados de continuidade quando necessário, incluindo a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento;
* `ApplicationMessage`, produzida diretamente pela Application Layer, sem ser resultado de execução, sem passar pelo ResponseBuilder e sem criar um `Result` artificial; exemplo: a orientação para corrigir um esclarecimento semanticamente inválido.

O Adapter adapta as duas categorias ao canal sem conhecer as variantes internas de `Result`, incluindo a resposta e seus metadados quando existirem. A extensão não cria um `Result` artificial nem transfere ao ResponseBuilder a produção de mensagens que não resultam de execução. O formato concreto de `ApplicationMessage` permanece aberto.

---

# Tools

Novas capacidades do sistema podem ser disponibilizadas por meio de Tools.

Cada Tool representa uma capacidade específica, encapsulada e reutilizável.

Exemplos:

* consultas em banco de dados;
* envio de e-mails;
* integração com APIs externas;
* geração de documentos;
* processamento de arquivos.

A inclusão de uma nova Tool não exige alterações no Tool Engine.

---

# AI Providers

O Assist Engine suporta múltiplos provedores de Inteligência Artificial.

Cada provedor implementa o contrato definido pelo Core.

Exemplos:

* OpenAI;
* Claude;
* Gemini;
* Ollama;
* futuros provedores.

Essa abordagem permite substituir ou incorporar novos modelos sem modificar o AI Engine.

---

# Business Modules

Os Business Modules representam o principal mecanismo de extensão da aplicação.

Cada módulo encapsula um domínio específico e implementa o contrato geral `Executor` para participar do fluxo do Core, sem acoplamento às implementações concretas do Engine.

Exemplos:

* Agenda;
* CRM;
* Financeiro;
* Atendimento;
* Catálogo;
* Estoque.

Novos módulos podem ser adicionados sem alterar a arquitetura do Assist Engine.

---

# Communication Adapters

A arquitetura permite incorporar novos canais de comunicação por meio de novos Adapters.

Exemplos:

* Web;
* WhatsApp;
* Telegram;
* Instagram;
* Discord;
* API;
* CLI.

Cada Adapter converte as mensagens do canal para o modelo canônico definido pelo Core.

---

# Princípios de Extensão

Todo ponto de extensão deve respeitar os seguintes princípios:

* implementar contratos definidos pelo Core;
* possuir responsabilidade única;
* comunicar-se por abstrações;
* preservar a independência do Core;
* evitar dependências circulares;
* não modificar componentes existentes quando uma extensão for suficiente.

Esses princípios garantem que a arquitetura evolua de maneira consistente.

---

# Evolução da Arquitetura

A evolução do Assist Engine deve ocorrer prioritariamente pela criação de novas implementações para pontos de extensão já existentes.

A introdução de um novo ponto de extensão somente deve ocorrer quando uma nova categoria de responsabilidade arquitetural for identificada.

Essa estratégia mantém a arquitetura estável e reduz o crescimento desnecessário da complexidade.

---

# Considerações Finais

Os pontos de extensão representam um dos principais mecanismos de evolução do Assist Engine.

Ao definir claramente onde a arquitetura pode crescer, o projeto reduz a necessidade de modificar o Core sempre que novas capacidades forem incorporadas.

Essa abordagem favorece a reutilização, a independência tecnológica e a evolução incremental da plataforma, permitindo que diferentes aplicações compartilhem a mesma base arquitetural enquanto expandem suas funcionalidades de forma controlada e consistente.
